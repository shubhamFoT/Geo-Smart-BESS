"""Consistency & 11-zone invariant tests added by geosmart_fixes_11zone.py."""
from importlib.machinery import SourceFileLoader
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
twin = SourceFileLoader("physics_twin_t", str(ROOT / "src" / "03_physics_twin.py")).load_module()
api = SourceFileLoader("api_mod_t", str(ROOT / "src" / "06_api.py")).load_module()

EXPECTED_11_CITIES = {
    "jaipur", "delhi", "patna", "bhopal", "mumbai",
    "pune", "chennai", "kochi", "guwahati", "dehradun", "leh",
}


def test_11_zones_preserved_in_configs_and_twin():
    assert set(twin.CITIES.keys()) == EXPECTED_11_CITIES
    src_txt = (ROOT / "src" / "03_physics_twin.py").read_text(encoding="utf-8")
    assert "west_coast_monsoon" in src_txt and "sub_himalayan_cold" in src_txt


def test_stress_lab_matches_deck_at_45C_and_50C():
    nmc45 = twin.evening_stress("nmc_generic", 45)["pct"]
    tm45 = twin.evening_stress("lfp_tropic_max", 45)["pct"]
    nmc50 = twin.evening_stress("nmc_generic", 50)["pct"]
    tm50 = twin.evening_stress("lfp_tropic_max", 50)["pct"]
    assert 62 <= nmc45 <= 85, nmc45          # deck: generic NMC ~73% of rated evening energy at 45 C
    assert tm45 >= 97, tm45                  # deck: Tropic-Max ~100%
    assert 35 <= nmc50 <= 70, nmc50          # deck / twin: ~54%
    assert 75 <= tm50 <= 95, tm50            # deck / twin: ~85%
    print("  [check] 45C NMC/TM =", nmc45, tm45, "| 50C NMC/TM =", nmc50, tm50)


def test_nmc_not_throttled_in_mild_weather():
    r = twin.evening_stress("nmc_generic", 30)
    assert r["pct"] >= 97 and r["peak_t"] < 50, r


def test_na_ion_cold_charging_and_li_ion_lockout():
    assert twin.evening_stress("nmc_generic", -10)["blocked"] is True
    assert twin.evening_stress("climate_flex_naion", -10)["blocked"] is False


def test_unverified_supports_default_off():
    req = api.RecommendRequest(city="patna")
    assert req.include_dispatch_pay is False and req.include_backup_credit is False


def test_tod_peak_surcharge_is_10_percent_across_all_11_cities():
    assert set(twin.TARIFFS["residential"].keys()) == EXPECTED_11_CITIES
    for city, cfg in twin.TARIFFS["residential"].items():
        assert abs(float(cfg["tod_peak_surcharge"]) - 0.10) < 1e-9, city


def test_critical_load_changes_physics():
    wx = api.WEATHER_3YR[("jaipur", 2024)]
    prof = twin.SiteProfile("industry", "ci_2shift", 20000.0, 80.0)
    def run_case(c):
        spec = twin.DesignSpec("jaipur", "topcon_bifacial", 40.0, "lfp_tropic_max", 40.0, "ci_tod_kva", 18, False, False, 0.0, None, c)
        return twin.simulate_year(wx, prof, spec, np.random.default_rng(3))
    lo, hi = run_case(0.4), run_case(1.0)
    assert lo["critical_pct"] == 0.4 and hi["critical_pct"] == 1.0
    assert lo["dg_kwh_yr"] <= hi["dg_kwh_yr"] + 1e-6


def test_pv_only_can_win_when_no_backup_required():
    out = api.recommend(api.RecommendRequest(city="jaipur", min_backup_hrs=0.0, policy_regime="net_metering"))
    assert out["best_recommendation"]["batt_kwh"] == 0.0, out["best_recommendation"]["batt_kwh"]


def test_patna_and_new_zones_api_422_and_version():
    from fastapi.testclient import TestClient
    c = TestClient(api.app)
    v = c.get("/version")
    assert v.status_code == 200
    vj = v.json()
    assert vj["validation_scope"] == "in_domain_11_zones_l0_twin"
    assert len(vj["cities"]) == 11
    for new_city in ("patna", "bhopal", "mumbai", "dehradun"):
        r_ok = c.post("/recommend", json=dict(city=new_city, sector="residential", archetype="home_a", monthly_kwh=510, budget_inr=300000))
        assert r_ok.status_code == 200 and "best_recommendation" in r_ok.json(), (new_city, r_ok.status_code)
    r_imp = c.post("/recommend", json=dict(city="jaipur", budget_inr=60000, min_backup_hrs=6.0))
    assert r_imp.status_code in (200, 422)
    if r_imp.status_code == 422:
        assert ("error" in r_imp.json() or "detail" in r_imp.json())
    assert c.post("/recommend", json=dict(city="jaipur", ev_daily_kwh=-5)).status_code == 422


def test_percentile_basis_declared():
    out = api.recommend(api.RecommendRequest(city="kochi"))
    assert "6 load/outage seeds" in out["percentile_basis"]


if __name__ == "__main__":
    ok = 0
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            ok += 1
            print("PASS ", n)
    print(f"\nAll {ok} v3.2 (11-zone) consistency tests passed.")
