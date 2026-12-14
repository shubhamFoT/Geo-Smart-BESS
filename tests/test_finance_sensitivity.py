"""Controlled comparisons against the matched twin, including repeated-year SOC."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest

from scripts.finance_sensitivity_study import sites
from src import finance_sensitivity as fs
from src.finance_break_even import break_even, TOL
from src.finance_physics import evaluate_matched_finance
from src.twin_api import TwinRequest, twin


@pytest.fixture(scope="module")
def home():
    return fs.Sensitivity(TwinRequest())


@pytest.mark.parametrize("req", list(sites()) + [
    TwinRequest(policy_regime="net_metering"), TwinRequest(policy_regime="tod_only")])
def test_controlled_baseline(req):
    model = fs.Sensitivity(req)
    ref = evaluate_matched_finance(req, cyclic=True)
    r = model.evaluate()
    for key in ("solar_only", "solar_plus_battery", "incremental_battery"):
        assert r[key]["npv_inr"] == pytest.approx(ref[key]["npv_inr"], abs=1e-6)
    inc = r["incremental_battery"]
    assert inc["lcos_inr_kwh"] == pytest.approx(ref["incremental_battery"]["lcos_inr_kwh"])
    assert inc["npv_inr"] == pytest.approx(r["solar_plus_battery"]["npv_inr"]-r["solar_only"]["npv_inr"])
    if req.batt_kwh:
        assert abs(model.boundary[-1]["delta_kwh"]) <= 1e-7
        assert abs(model.boundary[-1]["delta_c"]) <= 1e-6
    else:
        assert inc["npv_inr"] == inc["annual_saving_inr"] == 0
        assert inc["irr_pct"] is inc["lcos_inr_kwh"] is None
        assert all(t["status"] == "no_battery" for t in break_even(model).values())
    for solve in break_even(model).values():
        if solve["status"] == "threshold":
            assert abs(solve["residual_inr"]) <= TOL


def test_legacy_baseline():
    req = TwinRequest(include_backup_credit=True, include_dispatch_pay=True, subsidy_pct=.2)
    ref = evaluate_matched_finance(req)
    model = fs.Sensitivity(req, cyclic=False)
    assert model.evaluate()["incremental_battery"]["npv_inr"] == pytest.approx(
        ref["incremental_battery"]["npv_inr"], abs=1e-6)


def test_oversized_store():
    model = fs.Sensitivity(TwinRequest(batt_kwh=10000, pv_kwp=.1))
    first, last = model.boundary[0], model.boundary[-1]
    assert first["delta_kwh"] < -1000
    assert last["bill_inr"] - first["bill_inr"] > 10000
    assert abs(last["delta_kwh"]) <= 1e-7
    assert last["discharge_kwh"] == 0
    assert model.evaluate()["incremental_battery"]["lcos_inr_kwh"] is None


def test_support(home):
    r = home.evaluate()
    baseline = r["incremental_battery"]["npv_inr"]
    pack = r["capital"]["pack_inr"]
    for fraction in (.25, 1):
        s = home.evaluate(pack_subsidy=fraction, pv_subsidy_inr=78000)
        assert s["incremental_battery"]["npv_inr"] == pytest.approx(baseline+pack*fraction)
        assert s["capital"]["net_battery_inr"] >= s["capital"]["bos_inr"]
        assert s["solar_only"]["npv_inr"] == pytest.approx(r["solar_only"]["npv_inr"]+78000)
    assert home.evaluate(backup_inr=1000)["incremental_battery"]["npv_inr"] == pytest.approx(baseline+1000)


@pytest.mark.parametrize("bad", [
    dict(pack_subsidy=1.01), dict(pack_subsidy=1, backup_inr=10000),
    dict(pv_subsidy_inr=165001), dict(pv_mult=float("nan")), dict(horizon_yr=3.5),
    dict(policy="ci_tod_kva"), dict(dispatch_start_hr=17), dict(eligible_fraction=-.1)])
def test_constraints(home, bad):
    with pytest.raises(ValueError):
        home.evaluate(**bad)


def test_replacements_and_om(home):
    r = home.evaluate(horizon_yr=30)
    cheap = home.evaluate(horizon_yr=30, pack_mult=.5)
    fixed = home.evaluate(horizon_yr=30, pack_mult=.5, replacement_mult=1)
    assert r["incremental_battery"]["replacement_count"] == 3
    for a, b, c in zip(r["cashflows"], cheap["cashflows"], fixed["cashflows"]):
        assert a["replacement_cost_inr"] == c["replacement_cost_inr"] == 2*b["replacement_cost_inr"]
    v = home.evaluate(maintenance_escalation=.1, battery_om_inr_yr=400, pv_om_inr_yr=50,
                      tariff_escalation=.02, pv_degradation=.01, replacement_cost_decline=.03)
    assert v["cashflows"][2]["battery_maintenance_inr"] == pytest.approx(1100)
    assert v["cashflows"][2]["pv_maintenance_inr"] == pytest.approx(55)


def test_billing_once(home):
    r = home.evaluate()
    a = r["annual"]
    y = r["cashflows"][1]
    assert y["charging_opportunity_cost_inr"] > 0
    assert y["battery_cashflow_inr"] == pytest.approx(a["solar_bill"]-a["combined_bill"]-600)
    industrial = fs.Sensitivity(list(sites())[1])
    r = industrial.evaluate()
    removed = industrial.evaluate(diesel_inr_kwh=0, demand_mult=0)
    assert r["annual"]["diesel_saving"] > 0
    assert r["cashflows"][1]["battery_cashflow_inr"] - removed["cashflows"][1]["battery_cashflow_inr"] == pytest.approx(
        r["annual"]["diesel_saving"] + r["annual"]["demand_saving"])
    assert break_even(industrial)["additional_support_inr"]["status"] == "already_viable"


def test_solver(home):
    b = break_even(home)
    assert b["import_mult"]["non_monotonic"]
    for key in ("import_mult", "export_mult", "dispatch_inr_kwh", "pack_subsidy"):
        assert abs(home.evaluate(**{key: b[key]["value"]})["incremental_battery"]["npv_inr"]) <= TOL
    assert break_even(home, eligible_fraction=0)["dispatch_inr_kwh"]["status"] == "no_eligible_energy"
    assert break_even(home, policy="net_metering")["import_mult"]["status"] == "infeasible"
    assert break_even(home, policy="tod_only")["pack_subsidy"]["status"] == "infeasible"
    assert break_even(home, dispatch_inr_kwh=100)["export_mult"]["status"] == "unbounded"
    assert home.evaluate(policy="net_metering")["incremental_battery"]["annual_saving_inr"] < 0


def test_reuse_and_isolation(home, monkeypatch):
    before = deepcopy(twin.TARIFFS)
    monkeypatch.setattr(fs, "run_physics", lambda *a, **k: pytest.fail("Unexpected physics call"))
    scenarios = [dict(import_mult=i/10, export_mult=1.5, policy=p)
                 for i in range(15) for p in home.policies]
    expected = [home.evaluate(**s) for s in scenarios]
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(lambda s: home.evaluate(**s), scenarios)) == expected
    assert len(home.compare_policies()) == 3
    for name in fs.SURFACES:
        d = home.surface(name, [0, .25], [.1, .2])
        assert len(d["points"]) == 4
        for point in d["points"]:
            assert point["npv_inr"] == pytest.approx(point["combined_npv_inr"]-point["solar_npv_inr"])
    assert not home.surface("A", [1], [1], backup_inr=10000)["points"][0]["feasible"]
    with pytest.raises(ValueError):
        home.surface("A", range(65), range(65))
    assert before == twin.TARIFFS


def test_physical_change_rebuilds(home):
    changed = home.with_design(dispatch_start_hr=19)
    assert changed.physics_runs >= 4
    assert changed.evaluate()["annual"] != home.evaluate()["annual"]


def test_no_false_convergence():
    from types import SimpleNamespace
    import pandas as pd
    from src.finance_boundary import periodic_run

    def oscillating(req, *, initial_state, **kwargs):
        t = 1 if initial_state is None else -initial_state[1]
        trace = SimpleNamespace(soc_kwh=pd.Series([req.batt_kwh / 2]),
                                pack_temp_c=pd.Series([t]), discharge_kw=pd.Series([0.]))
        return {"accounting": {"bill_inr": 0}}, trace

    with pytest.raises(ArithmeticError, match="did not converge"):
        periodic_run(TwinRequest(), oscillating)
