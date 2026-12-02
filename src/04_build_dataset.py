"""
Module 04: Generate a multi-year (2023-2025) physics-simulated training dataset
for both Residential and Industrial sites across all 11 Indian climate zones.
"""
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.machinery import SourceFileLoader
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CITIES = json.loads((ROOT / "configs" / "cities.json").read_text())
CATALOG = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())
OUT_PATH = ROOT / "artifacts" / "synthetic_grid.parquet"

# Worker-local caches
_WEATHER_CACHE = {}
_PV_1KWP_CACHE = {}
_TWIN = None
_ORIG_PV_FN = None


def _init_worker():
    global _TWIN, _ORIG_PV_FN
    _TWIN = SourceFileLoader("physics_twin", str(ROOT / "src" / "03_physics_twin.py")).load_module()
    _ORIG_PV_FN = _TWIN.compute_hourly_pv_kw

    # Load all city weather files once per worker
    for city_key in CITIES:
        df = pd.read_parquet(ROOT / "data" / "weather" / f"{city_key}_hourly.parquet")
        for yr in (2023, 2024, 2025):
            _WEATHER_CACHE[(city_key, yr)] = df[df["year"] == yr].reset_index(drop=True)

    # Precompute 1 kWp AC output for every (city, year, panel_key) -> ~20x speedup
    for (city_key, yr), wdf in _WEATHER_CACHE.items():
        city_cfg = CITIES[city_key]
        for panel_key in CATALOG["panels"]:
            _PV_1KWP_CACHE[(city_key, yr, panel_key)] = _ORIG_PV_FN(wdf, city_cfg, panel_key, 1.0)

    def _fast_pv_kw(weather_df, city_cfg, panel_key, pv_kwp):
        if pv_kwp <= 0:
            return np.zeros(len(weather_df), dtype=float)
        yr = int(weather_df["year"].iloc[0])
        city_key = next(k for k, v in CITIES.items() if v["name"] == city_cfg["name"])
        return _PV_1KWP_CACHE[(city_key, yr, panel_key)] * float(pv_kwp)

    _TWIN.compute_hourly_pv_kw = _fast_pv_kw


def compute_11yr_net_profit(res: dict) -> tuple[float, float]:
    """Amortized 11-year net profit factoring in thermal battery replacement costs."""
    batt_kwh = float(res["batt_kwh"])
    life_yr = max(1.0, float(res["est_batt_life_yr"]))
    if batt_kwh > 0 and life_yr < 11.0:
        pack_unit = CATALOG["batteries"][res["battery"]]["pack_capex_inr_per_kwh"]
        repl_cost = (11.0 / life_yr - 1.0) * (batt_kwh * pack_unit)
    else:
        repl_cost = 0.0
    net_11yr = 11.0 * float(res["annual_saving_inr"]) - float(res["total_capex_inr"]) - repl_cost
    return round(net_11yr, 0), round(repl_cost, 0)


def _run_chunk(args: tuple[int, int, int]) -> list[dict]:
    chunk_id, n_samples, base_seed = args
    rng = np.random.default_rng(base_seed + chunk_id * 10007)
    city_keys = list(CITIES.keys())
    panel_keys = list(CATALOG["panels"].keys())
    batt_keys = list(CATALOG["batteries"].keys())
    years = [2023, 2024, 2025]

    rows = []
    for _ in range(n_samples):
        city = str(rng.choice(city_keys))
        year = int(rng.choice(years))
        sector = "residential" if rng.random() < 0.55 else "industry"
        panel = str(rng.choice(panel_keys))
        battery = str(rng.choice(batt_keys))
        crit_pct = 0.8

        if sector == "residential":
            archetype = "home_a" if rng.random() < 0.65 else "home_b"
            if archetype == "home_a":
                monthly_kwh = float(rng.uniform(220, 750))
                contract_kva = float(rng.choice([3.0, 5.0, 7.0]))
                pv_kwp = float(rng.choice([2.0, 3.0, 4.0, 5.0]))
                batt_kwh = float(rng.choice([3.5, 5.12, 7.5, 10.0]))
                has_ev = bool(rng.random() < 0.15)
                ev_kwh = float(rng.uniform(5.0, 10.0)) if has_ev else 0.0
            else:
                monthly_kwh = float(rng.uniform(800, 2200))
                contract_kva = float(rng.choice([10.0, 15.0, 20.0]))
                pv_kwp = float(rng.choice([6.0, 8.0, 10.0, 12.0, 15.0]))
                batt_kwh = float(rng.choice([10.0, 15.0, 20.0]))
                has_ev = bool(rng.random() < 0.55)
                ev_kwh = float(rng.uniform(8.0, 18.0)) if has_ev else 0.0

            policy = str(rng.choice(["net_metering", "tod_only", "net_billing"], p=[0.20, 0.35, 0.45]))
            dispatch_hr = int(rng.choice([17, 18]))
            inc_disp = bool(rng.random() < 0.70)
            inc_bkp = bool(rng.random() < 0.50)
            sub_pct = float(rng.choice([0.0, 0.20, 0.33, 0.50]))
        else:
            archetype = str(rng.choice(["ci_cold_storage", "ci_1shift", "ci_2shift", "ci_continuous", "ci_bpcl_ev_hub", "ci_commercial_it"]))
            monthly_kwh = float(rng.uniform(5000, 45000))
            # Realistic load factor -> contract kVA
            lf = float(rng.uniform(0.32, 0.65))
            contract_kva = float(np.clip((monthly_kwh / 720.0) / lf / 0.92, 20.0, 250.0))
            pv_kwp = float(rng.choice([15.0, 25.0, 40.0, 50.0, 75.0, 100.0, 150.0]))
            batt_kwh = float(rng.choice([25.0, 50.0, 75.0, 100.0, 150.0, 200.0]))
            has_ev = False
            ev_kwh = 0.0
            policy = "ci_tod_kva"
            dispatch_hr = 18
            inc_disp = False
            inc_bkp = False
            sub_pct = 0.0

        if rng.random() < 0.12:
            batt_kwh = 0.0   # PV-only designs so the surrogate can recommend 'no battery'
        if sector == "industry":
            crit_pct = float(rng.choice([0.4, 0.55, 0.7, 0.85, 1.0]))
        profile = _TWIN.SiteProfile(
            sector=sector,
            archetype=archetype,
            monthly_kwh=round(monthly_kwh, 1),
            contract_kva=round(contract_kva, 1),
            has_ev=has_ev,
            ev_daily_kwh=round(ev_kwh, 1),
        )
        spec = _TWIN.DesignSpec(
            city=city,
            panel_key=panel,
            pv_kwp=pv_kwp,
            battery_key=battery,
            batt_kwh=batt_kwh,
            policy_regime=policy,
            dispatch_start_hr=dispatch_hr,
            include_dispatch_pay=inc_disp,
            include_backup_credit=inc_bkp,
            subsidy_pct=sub_pct,
            critical_pct=crit_pct,
        )
        res = _TWIN.simulate_year(_WEATHER_CACHE[(city, year)], profile, spec, rng)
        net_11yr, repl_cost = compute_11yr_net_profit(res)
        s_map = {s["season"]: s["net_saving_inr"] for s in res["seasonal"]}

        rows.append({
            # Features
            "city": city,
            "sector": sector,
            "archetype": archetype,
            "panel": panel,
            "battery": battery,
            "policy": policy,
            "year": year,
            "monthly_kwh": profile.monthly_kwh,
            "contract_kva": profile.contract_kva,
            "pv_kwp": pv_kwp,
            "batt_kwh": batt_kwh,
            "has_ev": int(has_ev),
            "ev_daily_kwh": profile.ev_daily_kwh,
            "dispatch_start_hr": dispatch_hr,
            "include_dispatch_pay": int(inc_disp),
            "include_backup_credit": int(inc_bkp),
            "subsidy_pct": sub_pct,
            "critical_pct": crit_pct,
            # Targets
            "total_capex_inr": res["total_capex_inr"],
            "annual_pv_kwh": res["annual_pv_kwh"],
            "annual_shifted_kwh": res["annual_shifted_kwh"],
            "peak_pack_temp_c": res["peak_pack_temp_c"],
            "derate_hours": res["derate_hours"],
            "est_batt_life_yr": res["est_batt_life_yr"],
            "annual_saving_inr": res["annual_saving_inr"],
            "summer_saving_inr": s_map.get("summer", 0.0),
            "monsoon_saving_inr": s_map.get("monsoon", 0.0),
            "winter_saving_inr": s_map.get("winter", 0.0),
            "simple_payback_yr": res["simple_payback_yr"],
            "batt_replacement_11yr_inr": repl_cost,
            "net_profit_11yr_inr": net_11yr,
        })
    return rows


def main(total_samples: int = 3600):
    t0 = time.perf_counter()
    workers = max(1, min(os.cpu_count() or 4, 8))
    chunk_size = total_samples // workers
    tasks = [(i, chunk_size, 202611) for i in range(workers)]
    print(f"[build] Running {chunk_size * workers:,} 8,760-hr scenarios across {workers} CPU workers...")

    all_rows = []
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker) as pool:
        for part in pool.map(_run_chunk, tasks):
            all_rows.extend(part)

    df = pd.DataFrame(all_rows)
    df.to_parquet(OUT_PATH, index=False)
    dt = time.perf_counter() - t0
    print(f"[done] Saved {len(df):,} scenarios to {OUT_PATH} in {dt:.1f}s")
    print(df.groupby(["sector", "city"])[["annual_saving_inr", "net_profit_11yr_inr", "derate_hours"]].mean().round(1))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=int(os.environ.get("GEOSMART_SAMPLES", "5600")))
    main(ap.parse_args().samples)
