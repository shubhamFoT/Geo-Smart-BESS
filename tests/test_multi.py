"""Independent V4.2 checks alongside the unmodified V4.1 suite."""
from copy import copy
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.distribution import Network, snapshot
from src.finance_api import cached_fleet, twin
from src.grid_limits import ac, envelope, loads, Limits, verify
from src.multi_dispatch import Multi, Weights, dispatch_lp, inputs, simulate
from src.multi_studies import (comparison, dominates, reliability, Trials, _contracts)
from src.server import app
from src.vpp_services import Service, Contract, Window

client = TestClient(app)


@pytest.mark.parametrize("gross,p,h", [(40., 35., 18), (5., -20., 12), (50., 50., 21)])
def test_vector_ac_against_existing_scalar(gross, p, h):
    ref = snapshot(Network(), gross*1000, p*1000, h)
    s = loads(np.array([gross]), np.array([p]), np.array([h]))
    ok, v, loading, grid, loss, residual, _ = ac(s)
    assert ok[0] and residual[0] < 1e-7
    assert abs(grid[0]-sum(s[:, 0])-loss[0]) < 1e-7
    np.testing.assert_allclose(v[:, 0], ref["voltage_pu"][1:], atol=1e-9)
    np.testing.assert_allclose(loading[:, 0], [x["loading_pct"] for x in ref["flows"]], atol=1e-7)
    assert grid[0].real == pytest.approx(ref["grid_mw"])
    assert grid[0].imag == pytest.approx(ref["grid_mvar"])


def test_linear_current_and_voltage_bounds():
    gross = np.array([40.])
    hour = np.array([19])
    lo, hi, impossible = envelope(gross, hour, Limits())
    q = 40*np.sqrt(.97**-2-1)
    assert hi[0] == pytest.approx(np.sqrt(47.5**2-q**2))
    assert not impossible[0] and lo[0] < 0
    assert envelope(gross, hour, Limits(low_pu=.99))[1][0] < hi[0]
    assert envelope(gross, hour, Limits(transformer_pct=1))[2][0]
    assert envelope(gross, hour, Limits(export_mw=0))[0][0] == pytest.approx(-4.5)


def test_network_infeasible_and_reverse():
    import pandas as pd
    f = SimpleNamespace(index=pd.date_range("2025-06-17 12:00", periods=3, freq="h"))
    run = dict(load_kw=np.array([5000., 55000., 1e6]), feeder_kw=np.array([-20000., 55000., 1e6]))
    v = verify(f, run, Limits(export_mw=0.))
    assert v["failed_solves"] == 1 and not v["feasible"] and v["losses_mwh"] is None
    assert v["export_limit_hours"] == v["line_hours"] == 1
    assert v["linear_voltage_error_pu"] < .01 and v["linear_loading_error_pp"] < 8


def test_lp_bounds_normalization_and_unreachable_network():
    a, b = Multi(), Multi(weights=dict(service=70, peak=60, customer=40, wear=10, rebound=20))
    np.testing.assert_equal(a.weights.normalized(), b.weights.normalized())
    z = np.zeros(5)
    def plan(r, hi):
        return dispatch_lp(r, z+20, z, z+5, z-10, z+hi, 8., 4.)
    x, relax, _ = plan(a, 60)
    np.testing.assert_allclose(x, plan(b, 60)[0])
    assert relax == 0 and x.min() >= 0 and x.max() <= 4. and x.sum() <= 8.000001
    x, relax, _ = plan(a, 10)
    assert relax == pytest.approx(42.) and x.sum() == pytest.approx(8.)
    with pytest.raises(ValueError):
        Multi(weights={k: 0 for k in Weights.model_fields})


@pytest.mark.parametrize("a,b,expected", [
    ([1, 2], [1, 2], False), ([1, 2], [1, 3], True), ([2, 2], [1, 3], False)])
def test_dominance(a, b, expected):
    assert dominates(a, b) is expected


@pytest.fixture(scope="module")
def matched():
    req = Multi()
    f = cached_fleet(req.fleet, False)
    return f, simulate(f, req), req


def test_chronology(matched):
    f, _, req = matched
    altered = copy(f)
    altered.baseline = {k: v.copy() for k, v in f.baseline.items() if k in ("load_kw", "pv_kw")}
    altered.legacy = {"independent": {k: f.legacy["independent"][k].copy()
                                     for k in ("charge_kw", "discharge_kw")}}
    for x in [*altered.baseline.values(), *altered.legacy["independent"].values()]:
        x[48:] += 500
    for x, y in zip(inputs(f, req), inputs(altered, req)):
        np.testing.assert_array_equal(x[:72], y[:72])
    np.testing.assert_array_equal(inputs(f, req), inputs(f, req))


def test_energy_temperature_and_events(matched):
    f, new, req = matched
    run = new.runs["coordinated"]
    tr = run["cohorts"]
    s = req.fleet
    pack = twin.CATALOG["batteries"][s.battery_key]
    eta = np.sqrt(pack["rte"])
    assert not (tr["charge"]*tr["discharge"]).any()
    assert tr["temperature"].max() <= pack["t_cutoff_c"]+1e-6
    assert tr["soc"].min() >= s.batt_kwh*s.reserve_pct/100-1e-8
    assert tr["soc"].max() <= s.batt_kwh+1e-8
    assert (run["discharge_kw"] <= run["available_kw"]+1e-7).all()
    np.testing.assert_allclose(np.diff(tr["soc"], axis=0, prepend=run["initial_state"][0][None, :]),
                               eta*tr["charge"]-tr["discharge"]/eta, atol=1e-9)
    assert new.closure["coordinated"]["residual_c"] < 1e-6
    delivery = np.clip(f.runs["independent"]["feeder_kw"].clip(min=0)-run["feeder_kw"].clip(min=0),
                       0, 10000).reshape(-1, 24)[:, 20:22]
    event = reliability(Service(new, Contract((Window(20, 22),), 10000)))
    assert event["events"] == 365
    assert event["full"] == int((delivery.sum(axis=1) >= 20000-1e-7).sum())
    assert event["full_fraction"] == pytest.approx(event["full"]/365)
    assert event["energy_fraction"] == pytest.approx(delivery.mean()/10000)
    assert sum(q["full"] for q in event["quarters"]) == event["full"]
    assert event["mean_shortfall_kwh"] == pytest.approx(20000-delivery.sum(axis=1).mean())
    assert reliability(Service(new, Contract((Window(20, 22),), 0)))["full_fraction"] is None
    assert reliability(Service(new, Contract((Window(20, 22),), 1e7)))["full"] == 0


def test_reference_and_accounting():
    out = comparison(Multi())
    for mode, value in zip(("baseline", "independent"), (57.831805, 52.063864)):
        assert out["references"][mode]["peak_mw"] == pytest.approx(value)
    for mode, energy, count, peak in (("original", 2826.591, 0, 43.6602),
                                      ("predictive", 6628.078, 74, 51.95775),
                                      ("multi", 6639.391, 92, 45.8952)):
        row = out["strategies"][mode]
        assert row["service"]["eligible_mwh"] == pytest.approx(energy, abs=.01)
        assert row["service"]["full"] == count
        assert row["peak_mw"] == pytest.approx(peak, abs=.001)
        assert row["ac"]["hours"] == 8760
        n = row["npv"]
        assert n["households"]+n["utility"]+n["aggregator"] == pytest.approx(n["consolidated"], abs=1e-5)
        assert n["investment"] == pytest.approx(n["households"]+n["independent_investment"])
    assert out["strategies"]["multi"]["ac"]["feasible"]
    assert not out["strategies"]["predictive"]["ac"]["feasible"]


def test_year_separation(monkeypatch):
    seen = []
    def score(req, year, kw):
        seen.append((year, kw))
        return {"year":year, "kw":kw, "passes":year != 2023 and kw < 2000}
    monkeypatch.setattr("src.multi_studies.trial", score)
    r = _contracts(Trials())
    assert r["selected_kw"] == 1000 and r["supported_kw"] is None
    assert seen[-1] == (2023, 1000) and len(seen) == 5


def test_no_storage_and_validation():
    req = Multi(fleet={"battery_households":0}, event={"contracted_kw":0.})
    assert comparison(req)["status"] == "no_participants"
    for op, body in [("contracts", {"capacities_kw":[1, 2, 3, 4]}),
                     ("contracts", {"forecast":"perfect"}), ("multi", {"limits":{"line_pct":110}}),
                     ("frontier", {"error_scale":5}), ("multi", {"event":{"start":12}})]:
        assert client.post("/jobs", json=dict(operation=op, inputs=body)).status_code == 422
