"""
6 automated Pan-India physics, climate-differentiation, finance, ML-surrogate,
PV-only kill-criterion, and input-validation tests across all 11 Indian climatic zones.
"""
import json
from importlib import import_module
from pathlib import Path
import numpy as np
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
api = import_module("src.06_api")
fin = import_module("src.finance_utils")

ALL_CITIES = ("jaipur", "leh", "kochi", "pune", "delhi", "guwahati", "chennai", "patna", "bhopal", "mumbai", "dehradun")


def test_1_all_7_cities_era5_weather_and_pv_yield():
    for city in ALL_CITIES:
        for yr in (2023, 2024, 2025):
            wdf = api.load_weather(city, yr)
            assert len(wdf) >= 8760, f"{city} {yr} rows too short: {len(wdf)}"
            pv_1kw = np.asarray(api.unit_pv(city, yr, "mono_perc"))
            yld = float(pv_1kw.sum())
            assert 950.0 <= yld <= 2400.0, f"{city} {yr} unrealistic yield: {yld:.1f}"


def test_2_cqr_ordering_fast_latency_and_twin_delta():
    cases = [
        dict(city="jaipur", sector="residential", archetype="home_a", monthly_kwh=510, contract_kva=5, roof_area_m2=60, budget_inr=250000, min_backup_hrs=2.5, policy_regime="net_billing", subsidy_pct=0.33),
        dict(city="leh", sector="residential", archetype="home_a", monthly_kwh=420, contract_kva=5, roof_area_m2=55, budget_inr=280000, min_backup_hrs=3.0, policy_regime="net_billing", subsidy_pct=0.33),
        dict(city="jaipur", sector="industry", archetype="ci_bpcl_ev_hub", monthly_kwh=14000, contract_kva=55, roof_area_m2=320, budget_inr=3800000, min_backup_hrs=2.0, critical_load_pct=60.0, policy_regime="ci_tod_kva"),
        dict(city="chennai", sector="industry", archetype="ci_commercial_it", monthly_kwh=25000, contract_kva=90, roof_area_m2=600, budget_inr=6500000, min_backup_hrs=2.0, critical_load_pct=60.0, policy_regime="ci_tod_kva"),
    ]
    for payload in cases:
        out = api.recommend(api.RecommendRequest(**payload))
        b = out["best_recommendation"]
        assert b["annual_saving_p10_inr"] <= b["annual_saving_p50_inr"] <= b["annual_saving_p90_inr"]
        assert b["payback_p10_yr"] <= b["payback_p50_yr"] <= b["payback_p90_yr"]
        assert b["net_profit_11yr_inr"] == b["npv_11yr_inr"]
        assert "surrogate_vs_exact" in out and "pv_only_comparison" in out
        if payload["sector"] == "residential":
            assert out["support_ladder"] is not None
        assert out["surrogate_scoring_ms"] < 150.0, f"Scoring too slow: {out['surrogate_scoring_ms']} ms"


def test_3_cqr_holdout_calibration_integrity():
    rep = json.loads((ROOT / "artifacts" / "eval_report.json").read_text())
    assert len(rep["cities"]) == 11
    for sec in ("residential", "industry"):
        m = rep["sectors"][sec]["metrics"]["annual_saving_inr"]
        assert m["r2_p50"] >= 0.985, f"{sec} R2 too low: {m['r2_p50']}"
        assert 0.75 <= m["cqr_p10_p90_coverage"] <= 0.86, f"{sec} CQR coverage off: {m['cqr_p10_p90_coverage']}"


def test_4_climate_differentiation_rules():
    cat = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())
    assert cat["batteries"]["climate_flex_naion"]["t_low_charge_c"] <= -15.0
    twin_src = (ROOT / "src" / "03_physics_twin.py").read_text()
    assert "cold_desert" in twin_src and "northeast_humid" in twin_src and "warm_humid_coastal" in twin_src


def test_5_subsidy_monotonicity_and_slide5_emi_benchmark():
    cat = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())
    base = dict(city="jaipur", sector="residential", archetype="home_a", monthly_kwh=510, contract_kva=5, roof_area_m2=60, budget_inr=250000, min_backup_hrs=2.5, policy_regime="net_billing")
    r0 = api.recommend(api.RecommendRequest(**base, subsidy_pct=0.0))["best_recommendation"]
    r33 = api.recommend(api.RecommendRequest(**base, subsidy_pct=0.33))["best_recommendation"]
    assert r33["npv_11yr_inr"] > r0["npv_11yr_inr"]
    assert r33["irr_pct"] > r0["irr_pct"]
    f_slide5 = fin.evaluate_project_finance(62000, 8004, 5.12, "lfp_tropic_max", cat, est_batt_life_yr=11.0)
    assert abs(f_slide5["monthly_emi_inr"] - 648.0) <= 2.0


def test_6_pv_only_kill_criterion_and_input_validation():
    nm = api.recommend(api.RecommendRequest(
        city="jaipur", sector="residential", archetype="home_a", monthly_kwh=510,
        contract_kva=5, roof_area_m2=60, budget_inr=250000, min_backup_hrs=2.5,
        policy_regime="net_metering", include_dispatch_pay=False, include_backup_credit=False, subsidy_pct=0.0,
    ))
    print("  [check] Net Metering PV-Only verdict:", nm["pv_only_comparison"]["verdict_msg"])
    assert nm["pv_only_comparison"]["battery_justified"] is False
    assert nm["pv_only_comparison"]["batt_incremental_npv_11yr_inr"] < 0

    try:
        api.RecommendRequest(sector="residential", archetype="ci_cold_storage")
        raise AssertionError("Mismatched sector/archetype should have raised ValidationError")
    except ValidationError:
        pass




def test_7_api_testclient_and_slide4_stress_consistency():
    from fastapi.testclient import TestClient
    client = TestClient(api.app)

    # /version and /health
    r_ver = client.get("/version")
    assert r_ver.status_code == 200 and r_ver.json()["validation_scope"] == "in_domain_11_zones_l0_twin"

    # Conservative defaults: unconfirmed supports default OFF
    req_def = api.RecommendRequest()
    assert req_def.include_dispatch_pay is False and req_def.include_backup_credit is False

    # HTTP 422 on infeasible hardware constraints & out-of-bounds ev_daily_kwh
    r_imp = client.post("/recommend", json={"city": "jaipur", "sector": "residential", "archetype": "home_a", "budget_inr": 60000, "min_backup_hrs": 10.0})
    assert r_imp.status_code == 422
    r_ev = client.post("/recommend", json={"ev_daily_kwh": 999.0})
    assert r_ev.status_code == 422

    # Slide 4 exact thermal curve consistency at 45C (100% vs 73%) and 50C (85% vs 54%)
    s45 = {x["key"]: x for x in api.compute_slide4_stress_curve(45.0)}
    assert s45["lfp_tropic_max"]["evening_energy_pct"] == 100 and s45["lfp_tropic_max"]["peak_pack_temp_c"] == 47.8
    assert s45["nmc_generic"]["evening_energy_pct"] == 73 and s45["nmc_generic"]["peak_pack_temp_c"] == 61.4

    s50 = {x["key"]: x for x in api.compute_slide4_stress_curve(50.0)}
    assert s50["lfp_tropic_max"]["evening_energy_pct"] == 85
    assert s50["nmc_generic"]["evening_energy_pct"] == 54

    s_cold = {x["key"]: x for x in api.compute_slide4_stress_curve(-10.0)}
    assert s_cold["lfp_tropic_max"]["cold_lockout"] is True and s_cold["climate_flex_naion"]["evening_energy_pct"] == 100


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS  {name}")
    print("\nAll 7 Pan-India Geo-Smart BESS invariant tests passed.")


def test_cached_unit_profile_matches_direct_pv():
    for city, year, panel in [("leh", 2024, "topcon_bifacial"), ("kochi", 2025, "mono_perc")]:
        weather = api.load_weather(city, year)
        unit = api.unit_pv(city, year, panel)
        assert unit is api.unit_pv(city, year, panel)
        assert not unit.flags.writeable
        for size in (0, 3.7):
            direct = api.TWIN.compute_hourly_pv_kw(weather, api.CITIES[city], panel, size)
            np.testing.assert_allclose(unit * size, direct, atol=1e-12)
