"""Replay must match the engine, including the public, fixed demonstrations."""
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from src.server import app
from src import simulation_cache as cache

client = TestClient(app)


@pytest.mark.parametrize("endpoint,name,change", [
    ("simulate/day", "twin", {"seed": 16}),
    ("vpp/day", "fleet", {"coordinated_start": 16}),
])
def test_replay(endpoint, name, change, monkeypatch):
    monkeypatch.setattr(cache, "MAX_ITEMS", 1)
    monkeypatch.setattr(cache, "_cache", cache.OrderedDict())

    def run(inputs, source):
        result = client.post("/"+endpoint, json=inputs)
        assert result.status_code == 200, result.text[:200]
        assert result.headers["x-simulation"] == source
        assert result.headers["cache-control"] == "no-store"
        return result.json()

    demo = json.loads(Path(f"frontend/plant/{name}.json").read_text())
    fresh = run({}, "fresh")
    assert fresh == run({}, "cached")
    assert fresh["configuration"] == demo["configuration"]
    for a, b in zip(fresh["hourly"], demo["hourly"], strict=True):
        assert a["timestamp"] == b["timestamp"]
        for mode in (["independent", "coordinated", "baseline"] if name == "fleet" else [None]):
            x, y = (a[mode], b[mode]) if mode else (a, b)
            assert x.keys() == y.keys()
            for key, expected in y.items():
                if type(expected) in (float, int):
                    assert x[key] == pytest.approx(expected, rel=1e-9, abs=1e-7)
                else:
                    assert x[key] == expected
    assert run(change, "fresh") != fresh
    assert len(cache._cache) == 1
    monkeypatch.setattr(cache, "MAX_BYTES", 1)
    run({}, "fresh")
    assert not cache._cache


def test_booster_equivalence(monkeypatch):
    """Check raw predictions before rounding or conformal correction."""
    from importlib import import_module
    import numpy as np
    import pandas as pd

    planner = import_module("src.06_api")
    encode = planner._encode_df
    samples = []

    def observe(frame):
        result = encode(frame)
        samples.append(result)
        return result

    monkeypatch.setattr(planner, "_encode_df", observe)
    planner.recommend(planner.RecommendRequest())
    planner.recommend(planner.RecommendRequest(sector="industry", archetype="ci_bpcl_ev_hub",
                      contract_kva=55, monthly_kwh=14000, roof_area_m2=320, budget_inr=3800000,
                      policy_regime="ci_tod_kva"))
    grid_path = Path("artifacts/synthetic_grid.parquet")
    if grid_path.exists():
        samples.append(encode(pd.read_parquet(grid_path)))
    for frame in samples:
        matrix = np.ascontiguousarray(frame.to_numpy(dtype=np.float64))
        for group in planner.planner_bundle()["sectors"].values():
            for model in group["models"].values():
                np.testing.assert_array_equal(model.booster_.predict(matrix, num_threads=1),
                                              model.predict(frame, num_threads=2))


def test_meter_jobs_are_private(monkeypatch):
    import base64
    from src import simulation_jobs as jobs

    keys = []
    monkeypatch.setattr(jobs.queue, "submit", lambda key, compute: keys.append(key))
    meter = base64.b64encode(bytes(8760*4)).decode()
    request = jobs.Submit(operation="campus", inputs={"meter": meter})
    jobs.submit(request)
    jobs.submit(request)
    assert keys[0] != keys[1]
    assert all(meter not in str(key) for key in keys)
