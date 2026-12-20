from copy import deepcopy
import math

import pytest

from src.twin_api import twin
from src.uncertainty import Stress, uncertainty


def test_rc_solution():
    for b in twin.CATALOG["batteries"].values():
        th = twin._thermal_params(b)
        for ambient in (-20., 25., 50.):
            equilibrium = ambient+(2000/b["v_nom"])**2*b["rint_ohm"]*b["rth_k_per_w"]
            temp = 30.
            for hour in range(1, 25):
                temp = twin._thermal_step(temp, ambient, 2., th)
                assert min(30., equilibrium)-1e-8 <= temp <= max(30., equilibrium)+1e-8
                expected = equilibrium+(30-equilibrium)*math.exp(-hour*3600/(b["rth_k_per_w"]*b["c_j_per_k"]))
                assert temp == pytest.approx(expected, abs=1e-9)


def test_stress():
    catalog = deepcopy(twin.CATALOG)
    result = uncertainty(Stress(fleet={"cohorts": 2}))
    assert twin.CATALOG == catalog
    low, ref, high = [result["cases"][k] for k in ("milder", "nominal", "harsher")]
    assert low["life_yr"] >= ref["life_yr"] >= high["life_yr"]
    assert high["peak_c"] > low["peak_c"]
    assert high["eligible_kwh"] != low["eligible_kwh"]
    for row in result["cases"].values():
        assert row["max_heat_w_per_module"] > 0
        assert 0 <= row["delivered_fraction"] <= 1
        for v in row["closure"].values():
            assert v["residual_kwh"] <= 1e-7 and v["residual_c"] <= 1e-6
        n = row["npv"]
        assert n["aggregator"]+n["utility"]+n["households"] == pytest.approx(n["consolidated"], abs=1e-5)
