"""Full-year matched finance integration checks against archived weather."""
import pytest

from src import finance_physics as adapter
from src.twin_api import TwinRequest, run_physics, twin

CI = TwinRequest(city="mumbai", year=2024, sector="industry", archetype="ci_bpcl_ev_hub",
                 policy_regime="ci_tod_kva", monthly_kwh=25000, contract_kva=120,
                 pv_kwp=100, batt_kwh=102.4, panel_key="topcon_bifacial", seed=77)


@pytest.mark.parametrize("req", [
    TwinRequest(), CI,
    TwinRequest(city="leh", year=2023, policy_regime="tod_only", has_ev=True,
                ev_daily_kwh=4, critical_load_pct=45, battery_key="climate_flex_naion"),
    TwinRequest(city="kochi", policy_regime="net_metering", pv_kwp=6),
])
def test_matched_valuation(req):
    result = adapter.evaluate_matched_finance(req)
    grid, solar, both = result["scenarios"].values()
    inc = result["incremental_battery"]
    annual, trace = run_physics(req)
    assert "accounting" not in annual
    assert len(trace) == (8784 if req.year == 2024 else 8760)
    assert grid["pv_kwh"] == grid["discharge_kwh"] == solar["discharge_kwh"] == 0
    assert solar["pv_kwh"] == both["pv_kwh"] > 0
    assert both["discharge_kwh"] == pytest.approx(trace.discharge_kw.sum())
    assert both["discharge_kwh"] > 0
    assert both["annual_saving_inr"] == pytest.approx(annual["annual_saving_inr"], abs=6.01)
    assert both["pv_subsidy_inr"] == both["dispatch_inr"] == 0
    assert both["gross_capex_inr"] == both["net_capex_inr"]
    assert inc["initial_investment_inr"] == pytest.approx(both["net_capex_inr"] - solar["net_capex_inr"])
    assert inc["annual_saving_inr"] == pytest.approx(both["annual_saving_inr"] - solar["annual_saving_inr"])
    assert inc["npv_inr"] == pytest.approx(result["solar_plus_battery"]["npv_inr"] - result["solar_only"]["npv_inr"])
    row = result["cashflows"][1]
    assert row["battery_cashflow_inr"] == pytest.approx(inc["annual_saving_inr"])
    assert row["battery_discharge_kwh"] == both["discharge_kwh"]
    if req.sector == "industry":
        tariff = twin.TARIFFS["industry"][req.city]
        assert both["diesel_inr"] == pytest.approx(trace.dg_kw.sum() * tariff["dg_cost_inr_kwh"])
        assert grid["diesel_inr"] >= solar["diesel_inr"] >= both["diesel_inr"]
        assert both["demand_inr"] > 0
        assert both["subscription_inr"] == 0
    else:
        assert both["subscription_inr"] == 600
        assert both["diesel_inr"] == 0
    if req.city == "jaipur":
        assert inc["npv_inr"] < 0
        lost = sum(max(0, s["import_kwh"] * 7.5 - c["export_kwh"] * 2.8) - s["bill_inr"]
                   for s, c in zip(solar["monthly"], both["monthly"]))
        assert row["charging_opportunity_cost_inr"] == pytest.approx(lost)
        assert lost > 0
    print(req.city, [(k, [round(c[k], 2) for c in (grid, solar, both)])
                     for k in ("bill_inr", "annual_saving_inr", "gross_capex_inr",
                               "diesel_inr", "discharge_kwh")],
          [round(result[k]["npv_inr"], 2) for k in (*result["scenarios"], "incremental_battery")],
          both["battery_life_yr"], inc["lcos_inr_kwh"], inc["replacement_count"])


@pytest.mark.parametrize("pv", [0, 3])
def test_zero_storage(pv):
    r = adapter.evaluate_matched_finance(TwinRequest(pv_kwp=pv, batt_kwh=0))
    assert r["solar_only"] == r["solar_plus_battery"]
    assert r["incremental_battery"]["npv_inr"] == 0
    assert r["incremental_battery"]["lcos_inr_kwh"] is None
    assert r["incremental_battery"]["replacement_count"] == 0
    if not pv:
        assert r["grid_only"] == r["solar_only"]


def test_no_recharge():
    with pytest.raises(ValueError, match="replenished"):
        adapter.evaluate_matched_finance(TwinRequest(pv_kwp=0))


def test_optional_support_and_maintenance():
    req = TwinRequest(subsidy_pct=0.2, include_backup_credit=True, include_dispatch_pay=True)
    r = adapter.evaluate_matched_finance(req, assume_standard_pv_subsidy=True,
                                        pv_om_inr_yr=200, battery_om_inr_yr=100)
    _, s, c = r["scenarios"].values()
    assert s["pv_subsidy_inr"] == c["pv_subsidy_inr"] == 78000
    assert c["net_capex_inr"] == pytest.approx(c["gross_capex_inr"] - 78000 - 16000 - .2 * c["pack_inr"])
    assert c["dispatch_inr"] > 0
    assert r["cashflows"][1]["combined_cashflow_inr"] == pytest.approx(
        s["reference_bill_inr"] - c["bill_inr"] + c["dispatch_inr"] - 600 - 300)


@pytest.mark.parametrize("field", ["load_kw", "outage", "pv_kw"])
def test_mismatch_rejected(monkeypatch, field):
    def mismatch(req, **kwargs):
        annual, trace = run_physics(req, **kwargs)
        if req.batt_kwh:
            trace.loc[0, field] = not trace.loc[0, field] if field == "outage" else 42.0
        return annual, trace
    monkeypatch.setattr(adapter, "run_physics", mismatch)
    with pytest.raises(ValueError, match="Unmatched"):
        adapter.evaluate_matched_finance(TwinRequest())
