import numpy as np
import pytest

from src.predictive import Strategy, forecast, optimize, predictive, replay
from src.finance_api import cached_fleet
from src.vpp_engine import twin


def test_prior_day_only():
    x = np.arange(96, dtype=float)
    changed = x.copy()
    changed[48:] *= 12
    def predict(series, seed=25):
        return forecast(series, True, 3., .15, np.random.default_rng(seed))
    np.testing.assert_array_equal(predict(x)[:72], predict(changed)[:72])
    assert not np.array_equal(predict(x), predict(x, 24))
    assert predict(x)[0] != x[-24]
    assert np.array_equal(predict(x), predict(x))


def test_lp_energy_and_contract():
    x = optimize(np.array([100., 70., 90.]), np.zeros(3), np.array([0., 40., 40.]), 50, 30, None)
    assert sum(x) == pytest.approx(50)
    assert max(x) <= 30 and min(x) >= 0 and x[0] == 0
    with pytest.raises(ValueError):
        Strategy(event={"start": 14})


def test_replay():
    req = Strategy(fleet={"cohorts": 3}, terms={"energy_inr_kwh": 1.6})
    f = cached_fleet(req.fleet, False)
    optimized = replay(f, req)
    b = twin.CATALOG["batteries"][req.fleet.battery_key]
    eta = b["rte"]**.5
    r = optimized.runs["coordinated"]
    c = r["cohorts"]
    assert not (c["charge"]*c["discharge"]).any()
    assert c["soc"].min() >= req.fleet.reserve_pct/100*req.fleet.batt_kwh-1e-8
    assert c["temperature"].max() <= b["t_cutoff_c"]+1e-6
    np.testing.assert_allclose(np.diff(c["soc"], axis=0, prepend=r["initial_state"][0][None, :]),
                               c["charge"]*eta-c["discharge"]/eta, atol=1e-9)
    assert np.all(r["discharge_kw"] <= r["available_kw"]+1e-7)
    assert optimized.closure["coordinated"]["residual_kwh"] <= 1e-7
    assert not np.shares_memory(f.runs["coordinated"]["feeder_kw"], r["feeder_kw"])


def test_contract_screen_and_accounts():
    r = predictive(Strategy(terms={"energy_inr_kwh": 1.6}))
    assert r["original"]["service"]["eligible_kwh"] == pytest.approx(2826591.1862983755)
    o = r["optimized"]
    assert o["service"]["performance"] > r["original"]["service"]["performance"]
    assert o["service"]["full_delivery_events"] < 365
    assert o["ratings"][1]["reliable_kw"] <= o["ratings"][0]["reliable_kw"]
    assert o["ratings"][1]["tested"][-1]["fraction"] < .95
    n = o["npv"]
    assert n["households"]+n["aggregator"]+n["utility"] == pytest.approx(n["consolidated"], abs=1e-5)
    assert n["investment"] == pytest.approx(n["independent_investment"]+n["households"])
