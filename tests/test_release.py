"""HTTP and sizing regressions for the Step 28 release."""
from fastapi.testclient import TestClient
import pytest

from src.server import app
from src.http_limits import MAX_BODY

client = TestClient(app)


@pytest.mark.parametrize("path", ["recommend", "customer-policy", "simulate/day", "vpp/day", "finance/evaluate", "jobs"])
def test_invalid_inputs(path):
    for data in ('{"monthly_kwh":NaN}', '{"typo":"private-data"}'):
        response = client.post("/"+path, content=data, headers={"Content-Type": "application/json"})
        assert response.status_code == 422
        assert response.json()["detail"] and "private-data" not in response.text


def test_body_limit_and_job_privacy():
    r = client.post("/jobs", content=iter([b" " * MAX_BODY, b"{}"]), headers={"Content-Type":"application/json"})
    assert r.status_code == 413
    for r in (client.get("/jobs/missing"), client.post("/jobs", json={})):
        assert r.headers["cache-control"] == "no-store"
        assert r.headers["x-content-type-options"] == "nosniff"
    preflight = client.options("/jobs/id", headers={"Origin":"https://shubhamfot.github.io",
                               "Access-Control-Request-Method":"DELETE"})
    assert preflight.status_code == 200


def test_policy_roof_and_empty_city():
    assert client.post("/customer-policy", json={"city_name":"  "}).status_code == 422
    for area in (80, 130, 170):
        response = client.post("/customer-policy", json={"city_name":"Jaipur", "roof_sqft":area}).json()
        assert response["sizing"]["recommended_pv_kw"] * 90 <= area
        if area < 90:
            assert response["financials"]["state_subsidy_inr"] == 0


def test_training_partition_preserves_count_and_seed_streams():
    from importlib import import_module

    builder = import_module("src.04_build_dataset")
    assert builder.sample_tasks(5600) == [(i, 700, 202611) for i in range(8)]
    for count in (1, 7, 13, 5599):
        assert sum(n for _, n, _ in builder.sample_tasks(count)) == count
    with pytest.raises(ValueError):
        builder.sample_tasks(0)
