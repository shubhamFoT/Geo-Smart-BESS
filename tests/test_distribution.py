import math

import pytest

from src.distribution import Network, distribution, solve, snapshot


@pytest.mark.parametrize("p", [0., .3, -.15])
def test_two_bus(p):
    r = .05
    out = solve([complex(100*p)], [(0, complex(r), 20)])
    v = (1+math.sqrt(1-4*r*p))/2
    assert out["voltage_pu"][1] == pytest.approx(v, abs=1e-10)
    assert out["flows"][0]["loading_pct"] == pytest.approx(abs(p/v)*500)
    assert out["loss_mw"] == pytest.approx(100*r*(p/v)**2)
    assert out["reverse"] == (p < 0)


def test_limits_and_collapse():
    assert not solve([1000+0j], [(0, 1+0j, 30)])["converged"]
    r = snapshot(Network(low_pu=.999), 55000, 55000, 19)
    assert r["voltage_violations"] and 2 in r["overloads"]
    assert snapshot(Network(), 5000, -22000, 12)["reverse"]
    with pytest.raises(ValueError):
        Network(day="2025-12-31", hours=25)


def test_balance():
    out = distribution(Network())
    for row in out["rows"]:
        scenarios = row["scenarios"]
        for r in scenarios.values():
            assert r["converged"] and r["residual_mva"] < 1e-6
            assert r["grid_mw"] == pytest.approx(r["demand_mw"]+r["loss_mw"], abs=1e-6)
            assert r["loss_mw"] >= 0
            assert r["grid_mvar"] == pytest.approx(r["demand_mvar"]+r["loss_mvar"], abs=1e-6)
            assert r["demand_mvar"] == scenarios["grid"]["demand_mvar"]
            assert r["demand_mw"]-r["residential_kw"]/1000 == pytest.approx(
                scenarios["grid"]["demand_mw"]-scenarios["grid"]["residential_kw"]/1000)
