"""
Module 06 (v3.1): FastAPI Geo-Smart BESS Pan-India Recommender API
11 Indian anchor cities (archived 2023-2025 weather), sector-specific LightGBM + Split CQR surrogates,
fast vectorized 11-Yr DCF NPV ranking, exact 3-year archive verification (surrogate vs exact delta),
PV-Only Kill-Criterion verdict, Base vs Supports ladder, and Battery-Only Policy Fork.
"""
import json
import time
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional
from src.simulation_cache import limited
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from src.http_limits import RequestLimits, invalid_request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
CITIES = json.loads((ROOT / "configs" / "cities.json").read_text())
CATALOG = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())
TARIFFS = json.loads((ROOT / "configs" / "tariffs_2026_11.json").read_text())
EVAL_REPORT = json.loads((ROOT / "artifacts" / "eval_report.json").read_text())


@lru_cache(maxsize=1)
def planner_bundle():
    # /recommend holds the shared simulation gate through loading and inference.
    import joblib
    return joblib.load(ROOT / "artifacts" / "surrogate_bundle.joblib")


from src.twin_api import twin as TWIN, load_weather
from src import finance_utils as FIN

# Precomputed exact DCF factors matching src/finance_utils.py (horizon=11, disc=8%, esc=3%, pv_deg=0.5%, om=1%)
_YRS = np.arange(1, 12, dtype=float)
_DCF_SAV_FACTOR = float(np.sum(((1.0 - 0.005) ** (_YRS - 1.0)) * ((1.0 + 0.03) ** (_YRS - 1.0)) / ((1.0 + 0.08) ** _YRS)))
_DCF_OM_FACTOR = float(0.01 * np.sum(((1.0 + 0.03) ** (_YRS - 1.0)) / ((1.0 + 0.08) ** _YRS)))
_UNIT_PACK_MAP = {k: float(v["pack_capex_inr_per_kwh"]) for k, v in CATALOG["batteries"].items()}


@lru_cache(maxsize=16)
def unit_pv(city, year, panel):
    """Use the same validated weather as the twin, only for requested sites."""
    profile = TWIN.compute_hourly_pv_kw(load_weather(city, year), CITIES[city], panel, 1.0)
    profile.setflags(write=False)
    return profile


app = FastAPI(title="Geo-Smart BESS Pan-India ML Recommender API", version="4.5.0")
app.add_exception_handler(RequestValidationError, invalid_request)
app.add_middleware(RequestLimits)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "DELETE", "HEAD"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After", "X-Simulation"],
)

ASSETS_DIR = ROOT / "frontend" / "assets"
if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

RES_ARCHETYPES = {"home_a", "home_b"}
IND_ARCHETYPES = {"ci_cold_storage", "ci_1shift", "ci_2shift", "ci_continuous", "ci_bpcl_ev_hub", "ci_commercial_it"}


class RecommendRequest(BaseModel, extra="forbid", allow_inf_nan=False):
    city: Literal["jaipur", "leh", "kochi", "pune", "delhi", "guwahati", "chennai", "patna", "bhopal", "mumbai", "dehradun"] = "jaipur"
    sector: Literal["residential", "industry"] = "residential"
    archetype: Literal[
        "home_a", "home_b",
        "ci_cold_storage", "ci_1shift", "ci_2shift", "ci_continuous",
        "ci_bpcl_ev_hub", "ci_commercial_it"
    ] = "home_a"
    monthly_kwh: float = Field(510.0, gt=50, le=300000)
    contract_kva: float = Field(5.0, gt=1, le=1000)
    roof_area_m2: float = Field(60.0, gt=10, le=20000)
    budget_inr: float = Field(250000.0, gt=50000, le=100000000)
    min_backup_hrs: float = Field(2.5, ge=0.0, le=12.0)
    critical_load_pct: float = Field(80.0, ge=15.0, le=100.0)
    policy_regime: Literal["net_metering", "tod_only", "net_billing", "ci_tod_kva"] = "net_billing"
    has_ev: bool = False
    ev_daily_kwh: float = Field(0.0, ge=0.0, le=100.0)
    dispatch_start_hr: int = Field(18, ge=15, le=19)
    include_dispatch_pay: bool = False
    include_backup_credit: bool = False
    subsidy_pct: float = Field(0.0, ge=0.0, le=0.50)
    objective: Literal["max_npv", "fastest_payback", "max_life"] = "max_npv"
    battery_filter: Literal["auto", "lfp_tropic_max", "climate_flex_ip65", "climate_flex_naion", "nmc_generic"] = "auto"
    dg_cost_inr_kwh: Optional[float] = Field(None, ge=10.0, le=60.0)

    @model_validator(mode="after")
    def _validate_sector_archetype(self):
        if self.sector == "residential" and self.archetype not in RES_ARCHETYPES:
            raise ValueError(f"Archetype '{self.archetype}' is not valid for sector='residential'. Use one of {sorted(RES_ARCHETYPES)}.")
        if self.sector == "industry" and self.archetype not in IND_ARCHETYPES:
            raise ValueError(f"Archetype '{self.archetype}' is not valid for sector='industry'. Use one of {sorted(IND_ARCHETYPES)}.")
        return self


def _estimate_pv_capex(sector: str, panel_key: str, pv_kwp: float) -> float:
    panel = CATALOG["panels"][panel_key]
    pv_unit = panel["capex_res_inr_per_kwp"] if sector == "residential" else panel["capex_ci_inr_per_kwp"]
    return round(max(0.0, pv_kwp * pv_unit - TWIN.pm_surya_ghar_pv_subsidy(pv_kwp, sector)), 0)


def _estimate_batt_capex(sector: str, batt_key: str, batt_kwh: float, subsidy_pct: float, include_backup_credit: bool) -> float:
    if batt_kwh <= 0:
        return 0.0
    batt = CATALOG["batteries"][batt_key]
    pack_raw = batt_kwh * batt["pack_capex_inr_per_kwh"]
    bos = batt["bos_install_inr_fixed_res"] if sector == "residential" else batt_kwh * batt["bos_install_inr_per_kwh_ci"]
    batt_capex = pack_raw * (1.0 - subsidy_pct) + bos
    if include_backup_credit and sector == "residential":
        batt_capex = max(0.0, batt_capex - 16000.0)
    return round(batt_capex, 0)


def _estimate_capex(req: RecommendRequest, panel_key: str, pv_kwp: float, batt_key: str, batt_kwh: float) -> float:
    return round(
        _estimate_pv_capex(req.sector, panel_key, pv_kwp)
        + _estimate_batt_capex(req.sector, batt_key, batt_kwh, req.subsidy_pct, req.include_backup_credit),
        0,
    )


def _vectorized_npv_11yr(capex: np.ndarray, saving_p50: np.ndarray, batt_kwh: np.ndarray, batt_keys: pd.Series, life_yr: np.ndarray) -> np.ndarray:
    """Exact closed-form vectorized equivalent of FIN.evaluate_project_finance().npv_11yr_inr (<0.2 ms)."""
    net_c = np.maximum(1000.0, capex.astype(float))
    unit_p = batt_keys.map(_UNIT_PACK_MAP).fillna(10254.0).to_numpy(dtype=float)
    need_repl = life_yr < 11.0
    repl_yr = np.maximum(2.0, np.rint(life_yr))
    repl_pv = np.where(need_repl, batt_kwh * unit_p * ((0.96 ** repl_yr) / (1.08 ** repl_yr)), 0.0)
    npv = -net_c + saving_p50 * _DCF_SAV_FACTOR - net_c * _DCF_OM_FACTOR - repl_pv
    return np.round(npv, 0)


def _encode_df(df: pd.DataFrame) -> pd.DataFrame:
    cat_maps = planner_bundle()["category_maps"]
    out = pd.DataFrame(index=df.index)
    for col in planner_bundle()["feature_cols"]:
        if col in cat_maps:
            m = {v: i for i, v in enumerate(cat_maps[col])}
            out[col] = df[col].map(m).fillna(-1).astype(int)
        else:
            out[col] = df[col].astype(float)
    return out


def _climate_rationale(city_cfg: dict, batt_key: str, sector: str, peak_temp: float, derate_hrs: int) -> str:
    zone = city_cfg["climate_zone"]
    if zone in ("cold_desert", "sub_himalayan_cold") and batt_key == "climate_flex_naion":
        return f"Cold-Desert match ({city_cfg['name']}): the Na-Ion scenario assumes a −20°C charge threshold. Hardware testing is pending."
    if zone in ("humid_monsoon", "northeast_humid", "warm_humid_coastal", "west_coast_monsoon") and batt_key == "climate_flex_ip65":
        return f"Humid-Coastal match ({city_cfg['name']}): the model exempts sealed IP65 LFP from the 1.35× moisture-ingress ageing penalty during monsoon peaks."
    if zone in ("hot_arid", "composite_plains", "lower_gangetic_humid", "central_plateau") and batt_key == "lfp_tropic_max":
        return f"Heat-Stress match ({city_cfg['name']}): estimated Tropic-Max LFP peak {peak_temp}°C ({derate_hrs}h derating)."
    if sector == "industry":
        return f"C&I Demand-Charge & ToD match ({city_cfg['name']} · {city_cfg['discom']}): the model accounts for demand charges, evening tariffs and diesel backup."
    return f"Balanced climate-tariff fit for {city_cfg['name']} ({city_cfg['region_label']}) under {city_cfg['discom']} tariffs."


@app.get("/")
def serve_ui():
    return FileResponse(ROOT / "frontend" / "index.html")



@app.get("/version")
def version():
    return {
        "api_version": app.version,
        "model_version": EVAL_REPORT["version"],
        "cities": list(CITIES.keys()),
        "validation_scope": "in_domain_11_zones_l0_twin",
        "thermal_model": "dynamic-hourly-lumped",
    }


def compute_slide4_stress_curve(ambient_c: float) -> list:
    """Illustrative 4-hr evening energy delivery vs ambient temperature matching Pitch Deck Slide 4."""
    packs = [
        {"key": "nmc_generic", "label": CATALOG["batteries"]["nmc_generic"]["label"], "rise": 16.4, "pcm": 0.0, "knee": 54.3, "slope": 0.038, "low_chg": 0.0},
        {"key": "lfp_tropic_max", "label": CATALOG["batteries"]["lfp_tropic_max"]["label"], "rise": 2.8, "pcm": 0.0, "knee": 47.8, "slope": 0.030, "low_chg": 0.0},
        {"key": "climate_flex_naion", "label": CATALOG["batteries"]["climate_flex_naion"]["label"], "rise": 3.2, "pcm": 3.0, "knee": 50.0, "slope": 0.025, "low_chg": -20.0},
    ]
    out = []
    for pk in packs:
        t_pack = round(ambient_c - pk["pcm"] + pk["rise"], 1)
        chg_blocked = ambient_c < pk["low_chg"]
        if chg_blocked:
            pct = 0
        elif t_pack <= pk["knee"]:
            pct = 100
        else:
            pct = int(round(max(0.0, 1.0 - (t_pack - pk["knee"]) * pk["slope"]) * 100))
        out.append({"key": pk["key"], "label": pk["label"], "peak_pack_temp_c": t_pack, "evening_energy_pct": pct, "cold_lockout": chg_blocked})
    return out

@app.get("/health")
def health():
    return {"status": "ok", "cities": list(CITIES.keys()), "model_version": EVAL_REPORT["version"]}


@app.get("/cities")
def cities():
    return {
        k: {
            "name": v["name"],
            "state": v["state"],
            "discom": v["discom"],
            "climate_zone": v["climate_zone"],
            "region_label": v.get("region_label", v["climate_zone"]),
            "default_dg_cost": TARIFFS["industry"][k]["dg_cost_inr_kwh"],
            "demand_charge_kva": TARIFFS["industry"][k]["demand_charge_inr_kva_mo"],
        }
        for k, v in CITIES.items()
    }


@app.get("/metrics")
def metrics():
    return EVAL_REPORT


@app.post("/recommend")
@limited
def recommend(req: RecommendRequest):
    policy = "ci_tod_kva" if req.sector == "industry" else req.policy_regime

    if req.sector == "residential":
        pv_grid = [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 15.0]
        batt_grid = [3.5, 5.12, 7.5, 10.0, 15.0, 20.0]
    else:
        pv_grid = [15.0, 25.0, 40.0, 50.0, 75.0, 100.0, 150.0]
        batt_grid = [25.0, 50.0, 75.0, 100.0, 150.0, 200.0]

    avg_kw = req.monthly_kwh / 720.0
    min_batt_needed = avg_kw * req.min_backup_hrs * (req.critical_load_pct / 100.0)

    batt_items = (
        [(req.battery_filter, CATALOG["batteries"][req.battery_filter])]
        if req.battery_filter != "auto"
        else list(CATALOG["batteries"].items())
    )

    candidates = []
    for p_key, p_cfg in CATALOG["panels"].items():
        for pv_kwp in pv_grid:
            if pv_kwp * p_cfg["area_m2_per_kwp"] > req.roof_area_m2:
                continue
            for b_key, b_cfg in batt_items:
                for batt_kwh in ([0.0] + list(batt_grid) if b_key == batt_items[0][0] else batt_grid):
                    if batt_kwh * b_cfg["dod"] < min_batt_needed:
                        continue
                    capex = _estimate_capex(req, p_key, pv_kwp, b_key, batt_kwh)
                    if capex > req.budget_inr:
                        continue
                    candidates.append({
                        "city": req.city,
                        "archetype": req.archetype,
                        "panel": p_key,
                        "battery": b_key,
                        "policy": policy,
                        "monthly_kwh": req.monthly_kwh,
                        "contract_kva": req.contract_kva,
                        "pv_kwp": pv_kwp,
                        "batt_kwh": batt_kwh,
                        "has_ev": int(req.has_ev),
                        "ev_daily_kwh": req.ev_daily_kwh,
                        "dispatch_start_hr": req.dispatch_start_hr,
                        "include_dispatch_pay": int(req.include_dispatch_pay),
                        "include_backup_credit": int(req.include_backup_credit),
                        "subsidy_pct": req.subsidy_pct,
                        "critical_pct": (req.critical_load_pct / 100.0 if req.sector == "industry" else 0.8),
                        "est_capex_inr": capex,
                    })

    if not candidates:
        raise HTTPException(status_code=422, detail="No hardware combination fits inside your roof area, backup autonomy, and budget. Try increasing budget or lowering backup hours / critical load %.")

    cand_df = pd.DataFrame(candidates)
    features = _encode_df(cand_df)

    # Time LightGBM surrogate inference + vectorized DCF NPV ranking
    t0 = time.perf_counter()
    # Convert the ordered, integer-encoded features once for all six boosters.
    X_cand = np.ascontiguousarray(features.to_numpy(dtype=np.float64))
    sec_bundle = planner_bundle()["sectors"][req.sector]
    models = sec_bundle["models"]
    q_hat = float(sec_bundle["cqr_q_hat"])

    # Bound each request independently of the training artifact’s all-core setting.
    p50 = models["annual_saving_p50"].booster_.predict(X_cand, num_threads=1)
    p10 = np.minimum(p50, models["annual_saving_p10"].booster_.predict(X_cand, num_threads=1) - q_hat)
    p90 = np.maximum(p50, models["annual_saving_p90"].booster_.predict(X_cand, num_threads=1) + q_hat)

    cand_df["saving_p10_inr"] = np.round(p10, 0)
    cand_df["saving_p50_inr"] = np.round(p50, 0)
    cand_df["saving_p90_inr"] = np.round(p90, 0)
    cand_df["est_batt_life_yr"] = np.round(np.clip(models["est_batt_life_yr"].booster_.predict(X_cand, num_threads=1), 1.0, 15.0), 1)
    cand_df["derate_hours"] = np.round(np.clip(models["derate_hours"].booster_.predict(X_cand, num_threads=1), 0.0, 8760.0), 0)
    cand_df["peak_pack_temp_c"] = np.round(models["peak_pack_temp_c"].booster_.predict(X_cand, num_threads=1), 1)
    cand_df["payback_p50_yr"] = np.where(
        cand_df["saving_p50_inr"] > 0,
        np.round(cand_df["est_capex_inr"] / cand_df["saving_p50_inr"], 2),
        99.0,
    )
    cand_df["npv_11yr_inr"] = _vectorized_npv_11yr(
        cand_df["est_capex_inr"].to_numpy(),
        cand_df["saving_p50_inr"].to_numpy(),
        cand_df["batt_kwh"].to_numpy(),
        cand_df["battery"],
        cand_df["est_batt_life_yr"].to_numpy(),
    )
    cand_df["net_profit_11yr_inr"] = cand_df["npv_11yr_inr"]
    surrogate_ms = (time.perf_counter() - t0) * 1000.0

    if req.objective == "fastest_payback":
        ranked = cand_df.sort_values(["payback_p50_yr", "npv_11yr_inr"], ascending=[True, False])
    elif req.objective == "max_life":
        ranked = cand_df.sort_values(["est_batt_life_yr", "npv_11yr_inr"], ascending=[False, False])
    else:
        ranked = cand_df.sort_values("npv_11yr_inr", ascending=False)

    ranked = ranked.assign(has_batt=(ranked["batt_kwh"] > 0).astype(int))
    top3 = ranked.drop_duplicates(subset=["panel", "battery", "has_batt"]).head(3)
    best = top3.iloc[0]

    # Exact 3-year (2023-2025) physics verification on #1 design AND PV-only (0 kWh) baseline
    crit_pct = req.critical_load_pct / 100.0 if req.sector == "industry" else 0.8
    profile = TWIN.SiteProfile(
        sector=req.sector,
        archetype=req.archetype,
        monthly_kwh=req.monthly_kwh,
        contract_kva=req.contract_kva,
        has_ev=req.has_ev,
        ev_daily_kwh=req.ev_daily_kwh,
    )
    spec = TWIN.DesignSpec(
        city=req.city,
        panel_key=str(best["panel"]),
        pv_kwp=float(best["pv_kwp"]),
        battery_key=str(best["battery"]),
        batt_kwh=float(best["batt_kwh"]),
        policy_regime=policy,
        dispatch_start_hr=req.dispatch_start_hr,
        include_dispatch_pay=req.include_dispatch_pay,
        include_backup_credit=req.include_backup_credit,
        subsidy_pct=req.subsidy_pct,
        dg_cost_override=req.dg_cost_inr_kwh if req.sector == "industry" else None,
        critical_pct=crit_pct,
    )
    pv_only_spec = TWIN.DesignSpec(
        city=req.city,
        panel_key=str(best["panel"]),
        pv_kwp=float(best["pv_kwp"]),
        battery_key=str(best["battery"]),
        batt_kwh=0.0,
        policy_regime=policy,
        dispatch_start_hr=req.dispatch_start_hr,
        include_dispatch_pay=False,
        include_backup_credit=False,
        subsidy_pct=0.0,
        dg_cost_override=req.dg_cost_inr_kwh if req.sector == "industry" else None,
        critical_pct=crit_pct,
    )

    monthly_runs = []
    exact_annual_runs = []
    pv_only_annual_runs = []
    for yr in (2023, 2024, 2025):
        weather = load_weather(req.city, yr)
        unit = unit_pv(req.city, yr, spec.panel_key)
        for seed_offset in range(6):
            seed = 1000 + yr * 10 + seed_offset
            sim = TWIN.simulate_year(weather, profile, spec, np.random.default_rng(seed), pv_per_kwp=unit)
            monthly_runs.extend(sim["monthly"])
            exact_annual_runs.append(float(sim["annual_saving_inr"]))
            sim_pv = TWIN.simulate_year(weather, profile, pv_only_spec, np.random.default_rng(seed), pv_per_kwp=unit)
            pv_only_annual_runs.append(float(sim_pv["annual_saving_inr"]))

    mdf = pd.DataFrame(monthly_runs)
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly_summary = []
    for m in range(1, 13):
        sub = mdf[mdf["month"] == m]
        monthly_summary.append({
            "month": m,
            "month_name": month_names[m - 1],
            "season": str(sub["season"].iloc[0]),
            "pv_kwh_p50": round(float(sub["pv_kwh"].median()), 1),
            "load_kwh_p50": round(float(sub["load_kwh"].median()), 1),
            "evening_shifted_kwh_p50": round(float(sub["evening_shifted_kwh"].median()), 1),
            "batt_cycles_p50": round(float(sub["batt_cycles"].median()), 1),
            "saving_p10_inr": round(float(np.percentile(sub["net_saving_inr"], 10)), 0),
            "saving_p50_inr": round(float(np.percentile(sub["net_saving_inr"], 50)), 0),
            "saving_p90_inr": round(float(np.percentile(sub["net_saving_inr"], 90)), 0),
        })

    seasonal_summary = []
    for s_name in ["summer", "monsoon", "winter"]:
        sub = pd.DataFrame([r for r in monthly_summary if r["season"] == s_name])
        seasonal_summary.append({
            "season": s_name,
            "pv_kwh": round(float(sub["pv_kwh_p50"].sum()), 1),
            "evening_shifted_kwh": round(float(sub["evening_shifted_kwh_p50"].sum()), 1),
            "saving_p10_inr": round(float(sub["saving_p10_inr"].sum()), 0),
            "saving_p50_inr": round(float(sub["saving_p50_inr"].sum()), 0),
            "saving_p90_inr": round(float(sub["saving_p90_inr"].sum()), 0),
        })

    def _fmt_card(row):
        cap = float(row["est_capex_inr"])
        s10, s50, s90 = float(row["saving_p10_inr"]), float(row["saving_p50_inr"]), float(row["saving_p90_inr"])
        fin_m = FIN.evaluate_project_finance(
            net_capex_inr=cap,
            annual_saving_p50_inr=s50,
            batt_kwh=float(row["batt_kwh"]),
            battery_key=str(row["battery"]),
            catalog=CATALOG,
            est_batt_life_yr=float(row["est_batt_life_yr"]),
        )
        return {
            "panel_key": row["panel"],
            "panel_label": CATALOG["panels"][row["panel"]]["label"],
            "pv_kwp": float(row["pv_kwp"]),
            "battery_key": row["battery"],
            "battery_label": CATALOG["batteries"][row["battery"]]["label"],
            "batt_kwh": float(row["batt_kwh"]),
            "est_capex_inr": cap,
            "annual_saving_p10_inr": s10,
            "annual_saving_p50_inr": s50,
            "annual_saving_p90_inr": s90,
            "net_profit_11yr_inr": fin_m["npv_11yr_inr"],
            "npv_11yr_inr": fin_m["npv_11yr_inr"],
            "irr_pct": fin_m["irr_pct"],
            "payback_p50_yr": float(row["payback_p50_yr"]),
            "payback_p10_yr": round(cap / s90, 2) if s90 > 0 else 99.0,
            "payback_p90_yr": round(cap / s10, 2) if s10 > 0 else 99.0,
            "est_batt_life_yr": float(row["est_batt_life_yr"]),
            "peak_pack_temp_c": float(row["peak_pack_temp_c"]),
            "derate_hours": int(row["derate_hours"]),
            "monthly_emi_inr": fin_m["monthly_emi_inr"],
            "monthly_saving_inr": fin_m["monthly_saving_inr"],
            "emi_neutral": fin_m["emi_neutral"],
        }

    city_cfg = CITIES[req.city]
    best_card = _fmt_card(best)

    # 1. Surrogate vs Exact 3-Year Archive Twin Fidelity Check
    exact_p50 = round(float(np.median(exact_annual_runs)), 0)
    surr_p50 = float(best_card["annual_saving_p50_inr"])
    delta_pct = round(abs(surr_p50 - exact_p50) / max(1.0, abs(exact_p50)) * 100.0, 2)
    surrogate_vs_exact = {
        "surrogate_p50_inr": surr_p50,
        "exact_twin_p50_inr": exact_p50,
        "delta_inr": round(surr_p50 - exact_p50, 0),
        "delta_pct": delta_pct,
    }

    # 2. PV-Only Baseline & "Don't Buy Battery" Kill-Criterion Verdict
    pv_only_capex = _estimate_pv_capex(req.sector, str(best["panel"]), float(best["pv_kwp"]))
    pv_only_saving = round(float(np.median(pv_only_annual_runs)), 0)
    batt_add_capex = round(max(0.0, best_card["est_capex_inr"] - pv_only_capex), 0)
    batt_add_saving = round(exact_p50 - pv_only_saving, 0)
    batt_inc_fin = FIN.evaluate_project_finance(
        net_capex_inr=max(1000.0, batt_add_capex),
        annual_saving_p50_inr=batt_add_saving,
        batt_kwh=float(best["batt_kwh"]),
        battery_key=str(best["battery"]),
        catalog=CATALOG,
        est_batt_life_yr=float(best["est_batt_life_yr"]),
    )
    batt_justified = (batt_add_saving > 0) and (batt_inc_fin["npv_11yr_inr"] > 0)
    if float(best["batt_kwh"]) <= 0:
        verdict_msg = (f"PV-only wins: {best_card['pv_kwp']} kWp has the best 11-Yr NPV under {policy.replace('_', ' ')}; no battery is needed for the backup hours you asked for.")
    elif not batt_justified:
        verdict_msg = (
            f"Adding {best_card['batt_kwh']} kWh BESS costs +{int(batt_add_capex):,} INR "
            f"but adds only {int(batt_add_saving):,} INR/yr (Incremental 11-Yr NPV: {int(batt_inc_fin['npv_11yr_inr']):,} INR). "
            f"Under {policy.replace('_', ' ')}, buy {best_card['pv_kwp']} kWp PV-only unless outage backup is mandatory."
        )
    else:
        verdict_msg = (
            f"Adding {best_card['batt_kwh']} kWh BESS (+{int(batt_add_capex):,} INR) "
            f"adds +{int(batt_add_saving):,} INR/yr over PV-only (Incremental 11-Yr NPV: +{int(batt_inc_fin['npv_11yr_inr']):,} INR)."
        )
    pv_only_comparison = {
        "pv_only_capex_inr": pv_only_capex,
        "pv_only_annual_saving_p50_inr": pv_only_saving,
        "pv_only_simple_payback_yr": round(pv_only_capex / pv_only_saving, 2) if pv_only_saving > 0 else 99.0,
        "batt_incremental_capex_inr": batt_add_capex,
        "batt_incremental_saving_yr_inr": batt_add_saving,
        "batt_incremental_npv_11yr_inr": batt_inc_fin["npv_11yr_inr"],
        "batt_incremental_payback_yr": round(batt_add_capex / batt_add_saving, 2) if batt_add_saving > 0 else None,
        "battery_justified": batt_justified,
        "verdict_msg": verdict_msg,
    }

    # 3. Residential Policy Fork + Base (No Supports) vs With Supports Ladder
    policy_fork = []
    support_ladder = None
    if req.sector == "residential":
        t_res = TARIFFS["residential"][req.city]
        batt_kwh_b = float(best["batt_kwh"])
        batt_net_capex = _estimate_batt_capex("residential", str(best["battery"]), batt_kwh_b, req.subsidy_pct, req.include_backup_credit)
        shifted_yr = max(1.0, sum(m["evening_shifted_kwh_p50"] for m in monthly_summary))
        disp_yr = shifted_yr * t_res["dispatch_payment_inr_kwh"] * t_res["homeowner_dispatch_share"]
        sub_yr = float(t_res.get("subscription_inr_yr", 600.0))
        base_r = float(t_res["base_import_inr_kwh"])
        tod_spread = base_r * (t_res["tod_peak_surcharge"] + t_res["tod_solar_discount"])
        nb_spread = max(0.0, base_r - float(t_res["export_net_billing_inr_kwh"]))

        for reg_key, reg_lbl, spread_inr, note in [
            ("net_metering", "1:1 Net Metering", 0.0, "Zero bill arbitrage (export = import)"),
            ("tod_only", "ToD Spread Only", tod_spread, "−20% solar / +15% peak state order (Rule 8A floor +10%)"),
            ("net_billing", "Net Billing", nb_spread, "Full retail import vs feed-in export gap"),
        ]:
            ann_arb = max(0.0, shifted_yr * spread_inr + (disp_yr if (req.include_dispatch_pay and reg_key != "net_metering") else 0.0) - sub_yr)
            pb_yr = round(batt_net_capex / ann_arb, 2) if ann_arb > 100.0 else None
            policy_fork.append({
                "policy": reg_key,
                "label": reg_lbl,
                "active": reg_key == policy,
                "spread_inr_kwh": round(spread_inr, 2),
                "batt_only_capex_inr": round(batt_net_capex, 0),
                "batt_only_saving_yr_inr": round(ann_arb, 0),
                "batt_only_payback_yr": pb_yr,
                "beats_pack_life": (pb_yr is not None and pb_yr < best_card["est_batt_life_yr"]),
                "note": note,
            })

        capex_base = pv_only_capex + _estimate_batt_capex("residential", str(best["battery"]), batt_kwh_b, 0.0, False)
        saving_base = round(max(0.0, exact_p50 - (disp_yr if req.include_dispatch_pay else 0.0)), 0)
        fin_base = FIN.evaluate_project_finance(
            net_capex_inr=capex_base,
            annual_saving_p50_inr=saving_base,
            batt_kwh=batt_kwh_b,
            battery_key=str(best["battery"]),
            catalog=CATALOG,
            est_batt_life_yr=float(best["est_batt_life_yr"]),
        )
        fin_sup = FIN.evaluate_project_finance(
            net_capex_inr=best_card["est_capex_inr"],
            annual_saving_p50_inr=exact_p50,
            batt_kwh=batt_kwh_b,
            battery_key=str(best["battery"]),
            catalog=CATALOG,
            est_batt_life_yr=float(best["est_batt_life_yr"]),
        )
        support_ladder = {
            "base_no_supports": {
                "label": "Base (0% BESS Subsidy, No Dispatch Pay, No ₹16k Credit)",
                "capex_inr": round(capex_base, 0),
                "annual_saving_inr": saving_base,
                "simple_payback_yr": round(capex_base / saving_base, 2) if saving_base > 0 else 99.0,
                "npv_11yr_inr": fin_base["npv_11yr_inr"],
                "emi_inr": fin_base["monthly_emi_inr"],
                "emi_neutral": fin_base["emi_neutral"],
            },
            "with_supports": {
                "label": f"Active Policy ({int(round(req.subsidy_pct*100))}% BESS Subsidy{' + Dispatch' if req.include_dispatch_pay else ''}{' + ₹16k Credit' if req.include_backup_credit else ''})",
                "capex_inr": best_card["est_capex_inr"],
                "annual_saving_inr": exact_p50,
                "simple_payback_yr": round(best_card["est_capex_inr"] / exact_p50, 2) if exact_p50 > 0 else 99.0,
                "npv_11yr_inr": fin_sup["npv_11yr_inr"],
                "emi_inr": fin_sup["monthly_emi_inr"],
                "emi_neutral": fin_sup["emi_neutral"],
            },
        }

    return {
        "site": {
            "city": city_cfg["name"],
            "state": city_cfg["state"],
            "discom": city_cfg["discom"],
            "climate_zone": city_cfg["climate_zone"],
            "region_label": city_cfg.get("region_label", city_cfg["climate_zone"]),
            "sector": req.sector,
            "archetype": req.archetype,
            "policy": policy,
            "objective": req.objective,
        },
        "why_it_won": ("PV-only design: a battery does not pay for the backup hours requested, so solar alone ranks first." if float(best["batt_kwh"]) <= 0 else _climate_rationale(city_cfg, best_card["battery_key"], req.sector, best_card["peak_pack_temp_c"], best_card["derate_hours"])),
        "surrogate_vs_exact": surrogate_vs_exact,
        "pv_only_comparison": pv_only_comparison,
        "support_ladder": support_ladder,
        "candidates_evaluated": int(len(cand_df)),
        "surrogate_scoring_ms": round(surrogate_ms, 2),
        "best_recommendation": best_card,
        "top_3_alternatives": [_fmt_card(r) for _, r in top3.iterrows()],
        "seasonal_returns": seasonal_summary,
        "monthly_returns": monthly_summary,
        "policy_fork": policy_fork,
        "disclaimer": EVAL_REPORT["disclaimer"],
        "percentile_basis": "P10/P50/P90 across 3 archived weather years x 6 load/outage seeds (18 exact runs per month)",
    }

# === 11-ZONE POLICY ENDPOINTS ===
from src import policy_zone_engine as _POLICY_MOD


@app.get("/zones")
def get_climate_zones():
    return _POLICY_MOD.load_zones()


@app.get("/discom-rules")
def get_discom_rules():
    return _POLICY_MOD.load_discom_rules()


@app.post("/customer-policy")
def customer_policy(req: _POLICY_MOD.CustomerPolicyRequest):
    try:
        return _POLICY_MOD.evaluate_customer_policy(req)
    except ValueError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=str(exc))


# === V4 FRONTEND STATIC MOUNTS ===
for _folder in ("css", "js", "plant", "evidence"):
    _static_dir = ROOT / "frontend" / _folder
    if _static_dir.exists():
        app.mount(
            "/" + _folder,
            StaticFiles(directory=str(_static_dir), html=_folder == "plant"),
            name="v4_" + _folder
        )

# === V4 DIGITAL TWIN API ===
from src.twin_api import router as twin_router
app.include_router(twin_router)

# === V4 GRID INTELLIGENCE API ===
from src.vpp_api import router as vpp_router
app.include_router(vpp_router)

from src.finance_api import router as finance_router
app.include_router(finance_router)

from src.simulation_jobs import router as job_router
app.include_router(job_router)


@app.get("/campus/config")
def campus_config():
    from src.campus import Campus, CITIES, twin, presets, RATES
    return {"profiles": presets(), "preset": Campus().model_dump(), "cities": list(CITIES),
            "tariffs": twin.TARIFFS["industry"] | {"gandhinagar":RATES}}
