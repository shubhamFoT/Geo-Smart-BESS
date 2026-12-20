"""Full traces, including discontinuous guards and audit-only channels."""
import numpy as np
import pytest

from src.vpp_engine import VPPConfig, build_population, reference_dispatch, simulate_dispatch
from src.twin_api import load_weather


@pytest.mark.parametrize("city,key,year", [
    ("jaipur", "lfp_tropic_max", 2025), ("leh", "climate_flex_naion", 2024),
    ("jaipur", "nmc_generic", 2023), ("kochi", "climate_flex_ip65", 2025)])
def test_dispatch_equivalence(city, key, year):
    cfg = VPPConfig(city=city, battery_key=key)
    weather = load_weather(city, year)
    population = build_population(weather, cfg)
    for mode in ("independent", "coordinated"):
        old, new = [f(weather, cfg, population, mode, audit=True) for f in
                    (reference_dispatch, simulate_dispatch)]
        for field in old:
            if field != "cohorts":
                np.testing.assert_allclose(old[field], new[field], rtol=1e-11, atol=1e-7, err_msg=field)
        for k in old["cohorts"]:
            np.testing.assert_allclose(old["cohorts"][k], new["cohorts"][k], rtol=0, atol=1e-9, err_msg=k)
