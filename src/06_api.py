"""
Module 06 (v3): FastAPI Geo-Smart BESS Pan-India Recommender API
7 Indian climatic zones (real 2023-2025 ERA5), sector-specific LightGBM + Split CQR surrogates,
exact 3-year physics verification, NPV/IRR/EMI-neutrality, and C&I optimization controls.
"""
import json
import time
from importlib.machinery import SourceFileLoader
from pathlib import Path
from typing import Literal, Optional
import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
CITIES = json.loads((ROOT / "configs" / "cities.json").read_text())
CATALOG = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())
TARIFFS = json.loads((ROOT / "configs" / "tariffs_2026_11.json").read_text())
EVAL_REPORT = json.loads((ROOT / "artifacts" / "eval_report.json").read_text())
BUNDLE = joblib.load(ROOT / "artifacts" / "surrogate_bundle.joblib")

TWIN = SourceFileLoader("physics_twin", str(ROOT / "src" / "03_physics_twin.py")).load_module()
FIN = SourceFileLoader("finance_utils", str(ROOT / "src" / "finance_utils.py")).load_module()

WEATHER_3YR = {}
PV_1KWP = {}
ORIG_PV = TWIN.compute_hourly_pv_kw
for c_key, c_cfg in CITIES.items():
    wdf = pd.read_parquet(ROOT / "data" / "weather" / f"{c_key}_hourly.parquet")
    for yr in (2023, 2024, 2025):
        sub = wdf[wdf["year"] == yr].reset_index(drop=True)
        WEATHER_3YR[(c_key, yr)] = sub
        for p_key in CATALOG["panels"]:
            PV_1KWP[(c_key, yr, p_key)] = ORIG_PV(sub, c_cfg, p_key, 1.0)


def _cached_pv(weather_df, city_cfg, panel_key, pv_kwp):
    if pv_kwp <= 0:
        return np.zeros(len(weather_df), dtype=float)
    yr = int(weather_df["year"].iloc[0])
    c_key = next(k for k, v in CITIES.items() if v["name"] == city_cfg["name"])
    return PV_1KWP[(c_key, yr, panel_key)] * float(pv_kwp)


TWIN.compute_hourly_pv_kw = _cached_pv

app = FastAPI(title="Geo-Smart BESS Pan-India ML Recommender API", version="3.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ASSETS_DIR = ROOT / "frontend" / "assets"
if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


class RecommendRequest(BaseModel):
    city: Literal["jaipur", "leh", "kochi", "pune", "delhi", "guwahati", "chennai"] = "jaipur"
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
    ev_daily_kwh: float = 0.0
    dispatch_start_hr: int = Field(18, ge=15, le=19)
    include_dispatch_pay: bool = True
    include_backup_credit: bool = True
    subsidy_pct: float = Field(0.0, ge=0.0, le=0.50)
    objective: Literal["max_npv", "fastest_payback", "max_life"] = "max_npv"
    battery_filter: Literal["auto", "lfp_tropic_max", "climate_flex_ip65", "climate_flex_naion", "nmc_generic"] = "auto"
    dg_cost_inr_kwh: Optional[float] = Field(None, ge=10.0, le=60.0)


def _estimate_capex(req: RecommendRequest, panel_key: str, pv_kwp: float, batt_key: str, batt_kwh: float) -> float:
    panel = CATALOG["panels"][panel_key]
    batt = CATALOG["batteries"][batt_key]
    pv_unit = panel["capex_res_inr_per_kwp"] if req.sector == "residential" else panel["capex_ci_inr_per_kwp"]
    pv_capex = max(0.0, pv_kwp * pv_unit - TWIN.pm_surya_ghar_pv_subsidy(pv_kwp, req.sector))
    pack_raw = batt_kwh * batt["pack_capex_inr_per_kwh"]
    bos = batt["bos_install_inr_fixed_res"] if req.sector == "residential" else batt_kwh * batt["bos_install_inr_per_kwh_ci"]
    batt_capex = pack_raw * (1.0 - req.subsidy_pct) + bos
    if req.include_backup_credit and req.sector == "residential":
        batt_capex = max(0.0, batt_capex - 16000.0)
    return round(pv_capex + batt_capex, 0)


def _encode_df(df: pd.DataFrame) -> pd.DataFrame:
    cat_maps = BUNDLE["category_maps"]
    out = pd.DataFrame(index=df.index)
    for col in BUNDLE["feature_cols"]:
        if col in cat_maps:
            m = {v: i for i, v in enumerate(cat_maps[col])}
            out[col] = df[col].map(m).fillna(-1).astype(int)
        else:
            out[col] = df[col].astype(float)
    return out


def _climate_rationale(city_cfg: dict, batt_key: str, sector: str, peak_temp: float, derate_hrs: int) -> str:
    zone = city_cfg["climate_zone"]
    if zone == "cold_desert" and batt_key == "climate_flex_naion":
        return f"Cold-Desert match ({city_cfg['name']}): Na-Ion charges safely down to −20°C with zero lithium plating while avoiding winter lockout."
    if zone in ("humid_monsoon", "northeast_humid", "warm_humid_coastal") and batt_key == "climate_flex_ip65":
        return f"Humid-Coastal match ({city_cfg['name']}): Sealed IP65 LFP avoids the 1.35× moisture-ingress ageing penalty during monsoon peaks."
    if zone in ("hot_arid", "composite_plains") and batt_key == "lfp_tropic_max":
        return f"Heat-Stress match ({city_cfg['name']}): Forced-air Tropic-Max LFP caps peak temperature at {peak_temp}°C ({derate_hrs}h derating) vs generic NMC thermal throttling."
    if sector == "industry":
        return f"C&I Demand-Charge & ToD match ({city_cfg['name']} · {city_cfg['discom']}): Shaves monthly kVA peaks, offsets evening ToD surcharge, and displaces diesel backup."
    return f"Balanced climate-tariff fit for {city_cfg['name']} ({city_cfg['region_label']}) under {city_cfg['discom']} tariffs."


@app.get("/")
def serve_ui():
    return FileResponse(ROOT / "frontend" / "index.html")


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
def recommend(req: RecommendRequest):
    t0 = time.perf_counter()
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
                for batt_kwh in batt_grid:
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
                        "est_capex_inr": capex,
                    })

    if not candidates:
        return {"error": "No hardware combination fits inside your roof area, backup autonomy, and budget. Try increasing budget or lowering backup hours / critical load %."}

    cand_df = pd.DataFrame(candidates)
    X_cand = _encode_df(cand_df)

    sec_bundle = BUNDLE["sectors"][req.sector]
    models = sec_bundle["models"]
    q_hat = float(sec_bundle["cqr_q_hat"])

    p50 = models["annual_saving_p50"].predict(X_cand)
    p10 = np.minimum(p50, models["annual_saving_p10"].predict(X_cand) - q_hat)
    p90 = np.maximum(p50, models["annual_saving_p90"].predict(X_cand) + q_hat)

    cand_df["saving_p10_inr"] = np.round(p10, 0)
    cand_df["saving_p50_inr"] = np.round(p50, 0)
    cand_df["saving_p90_inr"] = np.round(p90, 0)
    cand_df["net_profit_11yr_inr"] = np.round(models["net_profit_11yr_inr"].predict(X_cand), 0)
    cand_df["est_batt_life_yr"] = np.round(np.clip(models["est_batt_life_yr"].predict(X_cand), 1.0, 15.0), 1)
    cand_df["derate_hours"] = np.round(np.clip(models["derate_hours"].predict(X_cand), 0.0, 8760.0), 0)
    cand_df["peak_pack_temp_c"] = np.round(models["peak_pack_temp_c"].predict(X_cand), 1)
    cand_df["payback_p50_yr"] = np.where(
        cand_df["saving_p50_inr"] > 0,
        np.round(cand_df["est_capex_inr"] / cand_df["saving_p50_inr"], 2),
        99.0,
    )

    surrogate_ms = (time.perf_counter() - t0) * 1000.0

    if req.objective == "fastest_payback":
        ranked = cand_df.sort_values(["payback_p50_yr", "net_profit_11yr_inr"], ascending=[True, False])
    elif req.objective == "max_life":
        ranked = cand_df.sort_values(["est_batt_life_yr", "net_profit_11yr_inr"], ascending=[False, False])
    else:
        ranked = cand_df.sort_values("net_profit_11yr_inr", ascending=False)

    top3 = ranked.drop_duplicates(subset=["panel", "battery"]).head(3)
    best = top3.iloc[0]

    # Exact 3-year (2023-2025) physics verification on #1 design -> real monthly & seasonal P10/P50/P90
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
    )

    monthly_runs = []
    for yr in (2023, 2024, 2025):
        for seed_offset in (0, 1):
            sim = TWIN.simulate_year(WEATHER_3YR[(req.city, yr)], profile, spec, np.random.default_rng(1000 + yr * 10 + seed_offset))
            monthly_runs.extend(sim["monthly"])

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
        fin_m = FIN.evaluate_project_finance(
            net_capex_inr=float(row["est_capex_inr"]),
            annual_saving_p50_inr=float(row["saving_p50_inr"]),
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
            "est_capex_inr": float(row["est_capex_inr"]),
            "annual_saving_p10_inr": float(row["saving_p10_inr"]),
            "annual_saving_p50_inr": float(row["saving_p50_inr"]),
            "annual_saving_p90_inr": float(row["saving_p90_inr"]),
            "net_profit_11yr_inr": float(row["net_profit_11yr_inr"]),
            "payback_p50_yr": float(row["payback_p50_yr"]),
            "payback_p10_yr": round(float(row["est_capex_inr"]) / float(row["saving_p90_inr"]), 2) if float(row["saving_p90_inr"]) > 0 else 99.0,
            "payback_p90_yr": round(float(row["est_capex_inr"]) / float(row["saving_p10_inr"]), 2) if float(row["saving_p10_inr"]) > 0 else 99.0,
            "est_batt_life_yr": float(row["est_batt_life_yr"]),
            "peak_pack_temp_c": float(row["peak_pack_temp_c"]),
            "derate_hours": int(row["derate_hours"]),
            "npv_11yr_inr": fin_m["npv_11yr_inr"],
            "irr_pct": fin_m["irr_pct"],
            "monthly_emi_inr": fin_m["monthly_emi_inr"],
            "monthly_saving_inr": fin_m["monthly_saving_inr"],
            "emi_neutral": fin_m["emi_neutral"],
        }

    city_cfg = CITIES[req.city]
    best_card = _fmt_card(best)

    # Side-by-side Residential Policy Fork (isolates Battery-Only arbitrage vs 11-yr pack life)
    policy_fork = []
    if req.sector == "residential":
        t_res = TARIFFS["residential"][req.city]
        b_cfg = CATALOG["batteries"][str(best["battery"])]
        batt_kwh_b = float(best["batt_kwh"])
        batt_net_capex = batt_kwh_b * b_cfg["pack_capex_inr_per_kwh"] * (1.0 - req.subsidy_pct) + b_cfg["bos_install_inr_fixed_res"]
        if req.include_backup_credit:
            batt_net_capex = max(8000.0, batt_net_capex - 16000.0)
        shifted_yr = max(1.0, sum(m["evening_shifted_kwh_p50"] for m in monthly_summary))
        disp_yr = (
            shifted_yr * t_res["dispatch_payment_inr_kwh"] * t_res["homeowner_dispatch_share"]
            if req.include_dispatch_pay else 0.0
        )
        sub_yr = float(t_res.get("subscription_inr_yr", 600.0))
        base_r = float(t_res["base_import_inr_kwh"])
        tod_spread = base_r * (t_res["tod_peak_surcharge"] + t_res["tod_solar_discount"])
        nb_spread = max(0.0, base_r - float(t_res["export_net_billing_inr_kwh"]))

        for reg_key, reg_lbl, spread_inr, note in [
            ("net_metering", "1:1 Net Metering", 0.0, "Zero bill arbitrage (export = import)"),
            ("tod_only", "ToD Spread Only", tod_spread, "−20% solar / +15% peak ToD spread"),
            ("net_billing", "Net Billing", nb_spread, "Full retail import vs feed-in export gap"),
        ]:
            # Pure bill arbitrage + verified dispatch payout - platform fee
            ann_arb = max(0.0, shifted_yr * spread_inr + (disp_yr if reg_key != "net_metering" else 0.0) - sub_yr)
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
        "why_it_won": _climate_rationale(city_cfg, best_card["battery_key"], req.sector, best_card["peak_pack_temp_c"], best_card["derate_hours"]),
        "candidates_evaluated": int(len(cand_df)),
        "surrogate_scoring_ms": round(surrogate_ms, 2),
        "best_recommendation": best_card,
        "top_3_alternatives": [_fmt_card(r) for _, r in top3.iterrows()],
        "seasonal_returns": seasonal_summary,
        "monthly_returns": monthly_summary,
        "policy_fork": policy_fork,
        "disclaimer": EVAL_REPORT["disclaimer"],
    }
