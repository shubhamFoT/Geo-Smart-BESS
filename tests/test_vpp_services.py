"""Physical attribution, economic boundaries and transfer reconciliation."""
from copy import copy
from dataclasses import replace

import numpy as np
import pytest

from scripts.vpp_service_study import CALL, PAID, EXAMPLE
from src.finance_sensitivity import Sensitivity, Prices
from src.vpp_engine import VPPConfig, twin
from src.vpp_services import Fleet, Contract, Window, Service
from src.vpp_finance import Terms, settle


@pytest.fixture(scope="module")
def fleet():
    return Fleet(VPPConfig(cohorts=3), fixed=True)


@pytest.fixture(scope="module")
def service(fleet):
    return Service(fleet, CALL)


@pytest.mark.parametrize("mode", ["independent", "coordinated"])
def test_physical_closure(fleet, mode):
    run = fleet.runs[mode]
    cfg = fleet.cfg
    b = twin.CATALOG["batteries"][cfg.battery_key]
    eta = b["rte"]**.5
    for k in ("load_kw", "pv_kw"):
        assert np.array_equal(run[k], fleet.baseline[k])
    np.testing.assert_allclose(run["feeder_kw"], run["load_kw"]-run["pv_kw"]+
                               run["charge_kw"]-run["discharge_kw"], atol=1e-8)
    tr = run["cohorts"]
    soc = tr["soc"]
    np.testing.assert_allclose(np.diff(soc, axis=0, prepend=run["initial_state"][0][None,:]),
                               tr["charge"]*eta-tr["discharge"]/eta, atol=1e-9)
    assert not (tr["charge"]*tr["discharge"]).any()
    assert soc.min() >= cfg.batt_kwh*cfg.reserve_pct/100-1e-8
    assert soc.max() <= cfg.batt_kwh+1e-8
    assert tr["temperature"].max() <= b["t_cutoff_c"]+1e-6
    assert fleet.closure[mode]["residual_kwh"] <= 1e-7
    assert fleet.closure[mode]["residual_c"] <= 1e-6
    assert abs(run["initial_stored_kwh"]-run["stored_kwh"][-1]) < .002


def test_zero_adoption_control(fleet):
    empty = Fleet(replace(fleet.cfg, battery_households=0), fixed=True)
    for key in ("load_kw", "pv_kw"):
        np.testing.assert_allclose(empty.baseline[key], fleet.baseline[key], atol=1e-8)
    report = Service(empty)
    assert report.summary["positive_kwh"] == report.summary["negative_kwh"] == 0
    assert settle(report)["limits"]["status"] == "no_participants"


def test_identical_trajectories(fleet):
    same = copy(fleet)
    same.runs = dict(fleet.runs, coordinated=fleet.runs["independent"])
    s = Service(same, CALL)
    assert s.summary["positive_kwh"] == s.summary["eligible_kwh"] == 0
    assert settle(s, PAID)["npv"]["households"] == 0


def test_rebound(service):
    s = service.summary
    assert s["positive_kwh"] > s["eligible_kwh"] > 0
    assert s["negative_kwh"] < 0
    assert s["signed_kwh"] == pytest.approx(s["positive_kwh"]+s["negative_kwh"])
    assert s["signed_kwh"] == pytest.approx(service.daily.signed_kwh.sum())
    h = service.hourly
    np.testing.assert_allclose(h.service_kw, h.extra_export_kw+h.import_reduction_kw, atol=1e-8)
    np.testing.assert_allclose(h.service_kw, h.extra_discharge_kw+h.reduced_charge_kw, atol=1e-8)
    assert s["outside_extra_import_kwh"] > 0
    assert s["rebound_peak_kw"] > 0
    assert h.eligible_kw[~h.event].sum() == 0


def test_schedule_and_overlap(fleet, service):
    rule = replace(CALL, windows=CALL.windows+(Window(21,22), Window(20,22)))
    assert Service(fleet, rule).summary == service.summary
    dated = Service(fleet, replace(CALL, windows=(Window(20,22,("2025-06-17",)),)))
    assert len(dated.events) == 1 and dated.events[0]["hours"] == 2
    weekly = Service(fleet, replace(CALL, windows=(Window(20,22,weekdays=(0,)),)))
    assert len(weekly.events) == 52


def test_limits_penalty(fleet):
    s = Service(fleet, replace(CALL, cap_kw=100, minimum_performance=.9,
                               availability=.6, penalty_inr_kwh=.1))
    assert s.hourly.delivered_kw.max() <= 100
    assert s.summary["eligible_kwh"] == 0
    r = settle(s, PAID)
    assert r["annual"]["energy_payment"] == 0
    assert r["annual"]["penalty"] == pytest.approx(.1*s.summary["shortfall_kwh"])
    assert r["npv"]["consolidated"] == pytest.approx(sum(r["npv"][k] for k in
                                                           ("households","utility","aggregator")), abs=1e-5)


@pytest.mark.parametrize("change", [dict(availability=1.01), dict(minimum_performance=-.01),
                                    dict(cap_kw=-1), dict(contracted_kw=float("nan"))])
def test_bounds(change):
    with pytest.raises(ValueError):
        Contract(**change)


@pytest.mark.parametrize("change", [dict(share=1.1), dict(network_annual=1),
                                    dict(capacity_inr_kw_year=1, demand_inr_kw_year=1),
                                    dict(event_inr=100, energy_inr_kwh=1)])
def test_commercial_bounds(change):
    with pytest.raises(ValueError):
        Terms(**change)


def test_no_double_counting(service):
    zero = settle(service)
    paid = Sensitivity.coordinated_service(service, PAID)
    assert zero["annual"]["gross_revenue"] == zero["annual"]["participant_payment"] == 0
    assert paid["annual"]["gross_revenue"] == pytest.approx(1.6*service.summary["eligible_kwh"])
    assert paid["npv"]["consolidated"] == pytest.approx(zero["npv"]["consolidated"])
    for row in paid["cashflows"][1:]:
        assert row["households"] == pytest.approx(
            paid["annual"]["coordinated_bill_change"]*1.03**(row["year"]-1)
            + paid["annual"]["participant_payment"]-row["extra_replacement"])
        assert row["households"]+row["aggregator"]+row["utility"] == pytest.approx(row["consolidated"], abs=1e-5)
        assert row["investment"] == pytest.approx(row["independent_investment"]+row["households"])
    assert paid == settle(service, PAID)
    with pytest.raises(ValueError):
        settle(service, PAID, prices=Prices("net_billing", 0, dispatch_inr_kwh=1))
    with pytest.raises(ValueError):
        settle(Service(service.fleet, CALL, diagnostic=True))


def test_availability_and_events(service):
    terms = Terms(event_inr=10, availability_inr_kw_month=2, allow_stacking=True)
    r = settle(service, terms)
    assert r["annual"]["gross_revenue"] == pytest.approx(
        10*service.summary["passed"] + 2*service.summary["available_kw_months"])
    adjusted = settle(service, replace(terms, performance_adjusted=True))
    assert adjusted["annual"]["event_payment"] < r["annual"]["event_payment"]


def test_limits(service):
    terms = replace(EXAMPLE, maintenance_per_home=5000)
    r = settle(service, terms)
    b = r["limits"]
    assert b["status"] == "infeasible" and b["interval"] is None
    def value(payment, role):
        return settle(service, replace(terms, share=0, fixed_per_home=payment/service.fleet.cfg.battery_households))["npv"][role]
    assert abs(value(b["household_minimum"], "households")) < 1e-4
    assert abs(value(b["investment_minimum"], "investment")) < 1e-4
    assert b["minimum_share"] is None
    r = settle(service, EXAMPLE)
    b = r["limits"]
    for key, role in (("aggregator_minimum_revenue","aggregator"), ("utility_maximum_payment","utility")):
        rate = b[key]/service.summary["eligible_kwh"]
        assert abs(settle(service, replace(EXAMPLE, energy_inr_kwh=rate))["npv"][role]) < 1e-4
    assert b["interval"] is not None
    for end in b["interval"]:
        p = settle(service, replace(EXAMPLE, energy_inr_kwh=end/service.summary["eligible_kwh"]))
        assert min(p["npv"][k] for k in ("households","aggregator","utility")) >= -1e-4


def test_export_toggle(fleet):
    rule = Contract((Window(0,24),), contracted_kw=100000)
    domestic = Service(fleet, rule)
    both = Service(fleet, replace(rule, exports=True))
    assert both.summary["eligible_kwh"] == pytest.approx(both.summary["positive_kwh"])
    np.testing.assert_allclose(domestic.hourly.eligible_kw,
                               np.maximum(domestic.hourly.import_reduction_kw, 0.), atol=1e-8)
    disabled = Service(fleet, replace(rule, availability=0))
    assert disabled.summary["eligible_kwh"] == disabled.summary["available_kw_months"] == 0


def test_share_and_cost_boundaries(service):
    terms = replace(EXAMPLE, maintenance_per_home=1500, procurement_inr_kwh=30,
                    energy_inr_kwh=20)
    r = settle(service, terms)
    lim = r["limits"]
    assert 0 < lim["minimum_share"] < 1
    assert abs(settle(service, replace(terms, share=lim["minimum_share"]))["npv"]["households"]) < 1e-4
    op = replace(terms, platform=lim["aggregator_max_operating_cost"], administration=0, communication=0)
    assert abs(settle(service, op)["npv"]["aggregator"]) < 1e-4
    rate = lim["required_gross_avoided_cost"]/(r["annual"]["avoided_procurement"]/terms.procurement_inr_kwh)
    assert abs(settle(service, replace(terms, procurement_inr_kwh=rate))["npv"]["utility"]) < 1e-4


def test_replacement_difference_only(service, monkeypatch):
    # Force a shorter life in just the coordinated rows to exercise replacement timing.
    import src.vpp_finance as finance
    original = finance.cohort_accounts

    def changed(*args):
        rows = original(*args)
        for r in rows:
            r["replacement_costs"] = {5: 1000.} if r["mode"] == "coordinated" else {}
        return rows
    monkeypatch.setattr(finance, "cohort_accounts", changed)
    r = settle(service)
    assert r["cashflows"][5]["extra_replacement"] == 1000*service.fleet.cfg.battery_households
    assert r["npv"]["consolidated"] == pytest.approx(
        -1000*service.fleet.cfg.battery_households/1.08**5)


def test_hot_constraints():
    f = Fleet(VPPConfig(battery_key="nmc_generic", cohorts=2))
    for r in f.runs.values():
        assert r["thermal_limited_units"].sum() > 0
        assert r["cohorts"]["temperature"].max() <= 60+1e-6
