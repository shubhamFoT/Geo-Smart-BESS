"""Independent accounting identities and archived studies at the public API boundary."""
import json
import math
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from scripts.finance_sensitivity_study import sites
from src import finance_sensitivity
from src.finance_boundary import periodic_run
from src.server import app
from src.twin_api import TwinRequest

ROOT = Path(__file__).resolve().parents[1]/"reports"
client = TestClient(app)


def api(route="evaluate", **body):
    r = client.post("/finance/"+route, json=body)
    assert r.status_code == 200, r.text[:500]
    return r.json()


def close(x, y, tol=1e-6):
    assert math.isclose(x, y, abs_tol=tol, rel_tol=1e-12), (x, y)


@pytest.mark.parametrize("req,expected", list(zip(sites(), [
    -20374.78, 677823.32, -84302.58, -110841.24, 0
]))+[(TwinRequest(policy_regime="net_metering"), -96234.46),
     (TwinRequest(policy_regime="tod_only"), -60912.59),
     (TwinRequest(city="delhi", battery_key="nmc_generic"), None)])
def test_portfolio(req, expected):
    r = api(site=req.model_dump())
    b, pv, both = (r[k] for k in ("incremental_battery", "solar_only", "solar_plus_battery"))
    print(req.city, req.policy_regime, req.batt_kwh, b["npv_inr"], both["npv_inr"], b["annual_saving_inr"])
    if expected is not None:
        close(b["npv_inr"], expected, .005)
    for k in ("initial_investment_inr", "npv_inr"):
        close(both[k], b[k]+pv[k])
    a = r["annual"]
    close(b["annual_saving_inr"], (a["grid_bill"]-a["combined_bill"]-a["subscription"])
          - (a["grid_bill"]-a["solar_bill"]))
    if req.batt_kwh:
        last = r["metadata"]["boundary"][-1]
        close(last["start_kwh"], last["end_kwh"], 1e-7)
        close(last["delta_c"], 0)
    else:
        assert b["replacement_years"] == []


@pytest.mark.parametrize("kind", list("ABCD"))
def test_archived_grid(kind):
    data = json.loads((ROOT/f"finance_27_5/jaipur_{kind}.json").read_text())
    x, y = [sorted({p["parameters"][k] for p in data["points"]}) for k in data["axes"]]
    response = api("surface", kind=kind, x=x, y=y)
    assert len(response["points"]) == 121
    for old, new in zip(data["points"], response["points"], strict=True):
        assert new["coordinates"] == [old["parameters"][k] for k in data["axes"]]
        for k in ("npv_inr", "combined_npv_inr"):
            close(new[k], old[k])


@pytest.mark.parametrize("rate,price", [(0., 0.), (.07, .8)])
def test_years(rate, price):
    interval = math.ceil(api()["metadata"]["battery_life_yr"])
    r = api(economics=dict(horizon_yr=interval*3, loan_rate=rate, replacement_mult=price,
                           battery_benefit_degradation=.02, dispatch_inr_kwh=4., battery_om_inr_yr=100))
    b, rows = r["incremental_battery"], r["cashflows"]
    events = [interval, 2*interval]
    assert b["replacement_years"] == events and b["replacement_count"] == 2
    capex = b["initial_investment_inr"]
    balance = .9*capex
    cost, delivered = capex, 0.
    for y, row in enumerate(rows):
        close(row["combined_cashflow_inr"], row["pv_cashflow_inr"]+row["battery_cashflow_inr"])
        if not y:
            close(row["battery_customer_inr"], balance-capex)
            continue
        if y <= 10:
            for _ in range(12):
                balance = balance*(1+rate/12)-b["monthly_emi_inr"]
        close(row["battery_customer_inr"], row["battery_cashflow_inr"]-
              (12*b["monthly_emi_inr"] if y <= 10 else 0))
        factor = .98**((y-1) % interval)
        repl = r["capital"]["pack_inr"]*price*.96**y if y in events else 0
        close(repl, row["replacement_cost_inr"])
        om = (100+r["annual"]["subscription"])*1.03**(y-1)
        savings = (r["annual"]["solar_bill"]-r["annual"]["combined_bill"])*1.03**(y-1)
        close(row["battery_cashflow_inr"], (savings+4*b["eligible_kwh"])*factor-om-repl)
        cost += (om+repl+row["charging_opportunity_cost_inr"])/1.08**y
        delivered += b["discharge_kwh"]*factor/1.08**y
    close(balance, 0)
    close(cost/delivered, b["lcos_inr_kwh"])
    for prefix, summary in [("battery", b), ("combined", r["solar_plus_battery"]), ("pv", r["solar_only"])]:
        for d, key in [(1, "payback_yr"), (1.08, "discounted_payback_yr")]:
            flows = [row[prefix+"_cashflow_inr"]/d**i for i, row in enumerate(rows)]
            cumulative = [math.fsum(flows[:i+1]) for i in range(len(rows))]
            if d > 1:
                close(cumulative[-1], summary["npv_inr"])
                for value, row in zip(cumulative, rows):
                    close(value, row[prefix+"_cumulative_discounted_inr"])
            first = next((i for i in range(1, len(rows)) if min(cumulative[i:]) >= 0), None)
            if first:
                close(summary[key], first-cumulative[first]/flows[first])
            else:
                assert summary[key] is None


def test_thresholds():
    limits = api("break-even")["thresholds"]
    print(limits)
    for axis in ["pack_subsidy", "dispatch_inr_kwh"]:
        x = limits[axis]["value"]
        close(api(economics={axis: x})["incremental_battery"]["npv_inr"], 0, 1e-4)
        assert api(economics={axis: x-.001})["incremental_battery"]["npv_inr"] < 0
    body = dict(site={"batt_kwh": 10000, "pv_kwp": .1})
    b = api(**body)["incremental_battery"]
    assert b["discharge_kwh"] == 0 and b["lcos_inr_kwh"] is None
    impossible = api("break-even", **body)["thresholds"]
    assert impossible["dispatch_inr_kwh"]["status"] == "no_eligible_energy"
    assert impossible["additional_support_inr"]["value"] is None


def test_no_convergence(monkeypatch):
    def drift(*args, **kwargs):
        start = kwargs["initial_state"]
        temp = start[1] if start else 25
        trace = pd.DataFrame(dict(soc_kwh=[2.56], pack_temp_c=[temp+1], discharge_kw=[0]))
        return {"accounting": {"bill_inr": 1}}, trace

    monkeypatch.setattr(finance_sensitivity, "periodic_run", lambda req, _: periodic_run(req, drift))
    r = client.post("/finance/evaluate", json={"site": {"seed": 733}})
    assert r.status_code == 422 and "40 passes" in r.text


def test_fleet_transfers():
    ref = json.loads((ROOT/"finance_27_6/annual.json").read_text())["cases"]["jaipur"]
    r = api("vpp/economics", fleet=ref["configuration"])
    peaks = r["comparison"]
    for k in peaks:
        close(peaks[k]["peak_import_mw"], ref["comparison"][k]["peak_import_mw"])
    s = r["service"]
    for k in ("positive_kwh", "negative_kwh", "signed_kwh", "eligible_kwh", "requested_kwh",
              "full_delivery_events", "performance"):
        close(s[k], ref["service"][k])
    print({k: v for k, v in s.items() if k != "timing"})
    net = {k: 1000*(v["grid_import_mwh"]-v["grid_export_mwh"]) for k, v in peaks.items()}
    close(net["independent"]-net["coordinated"], s["signed_kwh"])
    close(s["negative_kwh"]+s["positive_kwh"], s["signed_kwh"])
    assert r["annual"]["gross_revenue"] == 0
    paid = api("vpp/economics", terms={"energy_inr_kwh": 1.6}, event={"penalty_inr_kwh": .1})
    print(paid["npv"], paid["limits"])
    close(paid["annual"]["penalty"], (s["requested_kwh"]-s["delivered_kwh"])*.1)
    for old, row in zip(r["cashflows"], paid["cashflows"], strict=True):
        close(row["households"]+row["aggregator"]+row["utility"], old["consolidated"])
        close(row["investment"], row["independent_investment"]+row["households"])
    close(paid["npv"]["consolidated"], r["npv"]["consolidated"])
