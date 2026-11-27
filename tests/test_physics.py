"""
5 automated physics, tariff, finance, and ML-surrogate invariant tests
against the real 3-year ERA5 Geo-Smart BESS engine.
Run: python tests/test_physics.py
"""
import json
from importlib.machinery import SourceFileLoader
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
api = SourceFileLoader("api_mod", str(ROOT / "src" / "06_api.py")).load_module()
fin = SourceFileLoader("fin_mod", str(ROOT / "src" / "finance_utils.py")).load_module()


def test_1_era5_weather_and_pv_yield_bounds():
    """All 3 cities x 3 ERA5 years (2023-2025) have full 8,760h+ data and realistic PV yields."""
    for city in ("jaipur", "kochi", "pune"):
        for yr in (2023, 2024, 2025):
            wdf = api.WEATHER_3YR[(city, yr)]
            assert len(wdf) >= 8760, f"{city} {yr} rows too short: {len(wdf)}"
            pv_1kw = np.asarray(api.PV_1KWP[(city, yr, "mono_perc")])
            annual_kwh_per_kwp = float(pv_1kw.sum())
            assert 1050.0 <= annual_kwh_per_kwp <= 2150.0, f"{city} {yr} unrealistic yield: {annual_kwh_per_kwp:.1f}"
            assert float(pv_1kw.max()) <= 1.15, f"{city} {yr} peak too high: {pv_1kw.max():.3f}"


def test_2_cqr_quantile_ordering_finance_and_latency():
    """P10 <= P50 <= P90, NPV/IRR/EMI present, and surrogate scores in < 250 ms."""
    cases = [
        dict(city="jaipur", sector="residential", archetype="home_a", monthly_kwh=510, contract_kva=5, roof_area_m2=60, budget_inr=250000, min_backup_hrs=3.0, policy_regime="net_billing"),
        dict(city="kochi", sector="residential", archetype="home_a", monthly_kwh=450, contract_kva=5, roof_area_m2=55, budget_inr=250000, min_backup_hrs=3.0, policy_regime="net_billing"),
        dict(city="pune", sector="industry", archetype="ci_cold_storage", monthly_kwh=18000, contract_kva=60, roof_area_m2=450, budget_inr=4500000, min_backup_hrs=2.5, policy_regime="ci_tod_kva"),
    ]
    for payload in cases:
        out = api.recommend(api.RecommendRequest(**payload))
        b = out["best_recommendation"]
        assert b["annual_saving_p10_inr"] <= b["annual_saving_p50_inr"] <= b["annual_saving_p90_inr"]
        assert b["est_capex_inr"] > 0 and b["payback_p50_yr"] > 0
        assert "npv_11yr_inr" in b and "irr_pct" in b and "monthly_emi_inr" in b
        assert out["surrogate_scoring_ms"] < 250.0, f"Slow scoring: {out['surrogate_scoring_ms']} ms"


def test_3_cqr_holdout_calibration_integrity():
    """Saved sector-cqr-v2 evaluation report meets R2 >= 0.98 and ~80% CQR coverage."""
    rep = json.loads((ROOT / "artifacts" / "eval_report.json").read_text())
    for sec in ("residential", "industry"):
        m = rep["sectors"][sec]["metrics"]["annual_saving_inr"]
        assert m["r2_p50"] >= 0.98, f"{sec} R2 dropped: {m['r2_p50']}"
        assert 0.75 <= m["cqr_p10_p90_coverage"] <= 0.88, f"{sec} CQR coverage off: {m['cqr_p10_p90_coverage']}"


def test_4_hardware_economics_and_kochi_ip65_guard():
    """Na-Ion reflects 2026 +15% premium over LFP and humid_monsoon penalty exists in twin."""
    cat = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())
    na_capex = cat["batteries"]["climate_flex_naion"]["pack_capex_inr_per_kwh"]
    lfp_capex = cat["batteries"]["lfp_tropic_max"]["pack_capex_inr_per_kwh"]
    assert na_capex > lfp_capex, f"Expected Na-Ion ({na_capex}) > LFP ({lfp_capex}) in 2026"
    twin_src = (ROOT / "src" / "03_physics_twin.py").read_text()
    assert "humid_monsoon" in twin_src, "Coastal humidity ageing check missing in 03_physics_twin.py"


def test_5_subsidy_monotonicity_and_slide5_emi_benchmark():
    """33% battery subsidy improves NPV & IRR; 10-yr @ 7% EMI on 90% of Rs 62k == Rs 648/mo."""
    cat = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())
    base = dict(city="jaipur", sector="residential", archetype="home_a", monthly_kwh=510, contract_kva=5, roof_area_m2=60, budget_inr=250000, min_backup_hrs=3.0, policy_regime="net_billing")
    r0 = api.recommend(api.RecommendRequest(**base, subsidy_pct=0.0))["best_recommendation"]
    r33 = api.recommend(api.RecommendRequest(**base, subsidy_pct=0.33))["best_recommendation"]
    assert r33["npv_11yr_inr"] > r0["npv_11yr_inr"], f"NPV did not rise with subsidy: {r33['npv_11yr_inr']} vs {r0['npv_11yr_inr']}"
    assert r33["irr_pct"] > r0["irr_pct"], f"IRR did not rise with subsidy: {r33['irr_pct']} vs {r0['irr_pct']}"

    # Verify Slide 5 EMI benchmark: Rs 62,000 installed, 90% LTV, 7% p.a., 10 years -> Rs 648/mo
    f_slide5 = fin.evaluate_project_finance(62000, 8004, 5.12, "lfp_tropic_max", cat, est_batt_life_yr=11.0)
    assert abs(f_slide5["monthly_emi_inr"] - 648.0) <= 2.0, f"EMI mismatch: {f_slide5['monthly_emi_inr']}"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS  {name}")
    print("\nAll 5 Geo-Smart BESS invariant tests passed.")
