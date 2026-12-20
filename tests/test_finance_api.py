import json

import pytest
from fastapi.testclient import TestClient

from src import finance_api as api
from src.server import app

client = TestClient(app)


def post(path="evaluate", **body):
    response = client.post("/finance/"+path, json=body)
    assert response.status_code == 200, response.text[:500]
    return response.json()


def test_documentation():
    config = client.get("/finance/config").json()
    assert len(config["cities"]) == 11
    assert len([k for k in app.openapi()["paths"] if k.startswith("/finance/")]) == 9
    assert post(**config["site"]) == post()


def test_repricing(monkeypatch):
    r = post()
    inc = r["incremental_battery"]
    assert inc["npv_inr"] < 0
    assert r["cashflows"][-1]["battery_cumulative_discounted_inr"] == pytest.approx(inc["npv_inr"], abs=1e-6)
    assert r["metadata"]["weather_sha256"]
    monkeypatch.setattr(api, "Sensitivity", lambda *_: pytest.fail("reran dispatch"))
    policies = post("compare")["policies"]
    assert policies["net_metering"] == post(site={"policy_regime": "net_metering"})["incremental_battery"]
    assert post("break-even")["thresholds"]["additional_support_inr"]["value"] == -inc["npv_inr"]
    sweep = post("sensitivity", parameter="pack_subsidy", values=[0, .5, 1])
    surface = post("surface", kind="A", x=[0, 1], y=[1, 2])
    assert surface["points"][2]["npv_inr"] == sweep["points"][-1]["npv_inr"]
    assert sweep["points"][0]["npv_inr"] == inc["npv_inr"]
    grant = post(economics={"assume_standard_pv_subsidy": True})
    assert grant["incremental_battery"] == inc
    assert grant["solar_only"]["npv_inr"] == pytest.approx(r["solar_only"]["npv_inr"]+78000)


def test_zeros_and_reserve():
    r = post(site={"batt_kwh": 0})["incremental_battery"]
    assert r["npv_inr"] == 0
    for key in ("irr_pct", "lcos_inr_kwh", "payback_yr", "discounted_payback_yr"):
        assert r[key] is None and r["undefined"][key]
    limited = post(site={"reserve_pct": 100})
    assert limited["incremental_battery"]["eligible_kwh"] == 0
    assert post()["incremental_battery"]["eligible_kwh"] > 0


def test_fleet():
    empty = dict(fleet={"battery_households": 0}, event={"contracted_kw": 0})
    delivery = post("vpp/services", **empty)
    assert delivery["service"]["performance"] is None
    economic = post("vpp/economics", **empty)
    assert economic["limits"]["status"] == "no_participants"
    assert economic["limits"] == post("vpp/feasibility", **empty)["limits"]
    assert "hourly" not in json.dumps(delivery["service"])


@pytest.mark.parametrize("path,body", [
    ("evaluate", {"site": {"year": 2020}}),
    ("evaluate", {"site": {"city": "unknown"}}),
    ("evaluate", {"site": {"pv_kwp": 0}}),
    ("evaluate", {"site": {"monthly_kwh": True}}),
    ("evaluate", {"site": {"subsidy_pct": .2}}),
    ("evaluate", {"site": {"has_ev": True}}),
    ("evaluate", {"site": {"sector": "industry"}}),
    ("evaluate", {"economics": {"discount_rate": 8}}),
    ("evaluate", {"economics": {"unknown": 1}}),
    ("sensitivity", {"parameter": "seed", "values": [0, 1]}),
    ("sensitivity", {"parameter": "loan_yr", "values": [1, 1.5]}),
    ("sensitivity", {"parameter": "pack_subsidy", "values": [0, 2]}),
    ("surface", {"kind": "C", "x": [0, .2], "y": [0, 0]}),
    ("surface", {"kind": "C", "x": list(range(12)), "y": [0, 1]}),
    ("vpp/services", {"event": {"end": 19}}),
    ("vpp/economics", {"terms": {"energy_inr_kwh": 3, "event_inr": 4}}),
    ("vpp/feasibility", {"fleet": {"battery_households": 10001}}),
])
def test_bad_inputs(path, body):
    r = client.post("/finance/"+path, json=body)
    assert r.status_code == 422 and r.json()["detail"]


def test_nan():
    r = client.post("/finance/evaluate", content='{"site":{"monthly_kwh":NaN}}',
                    headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["detail"]


def test_cache_expiry_and_capacity(monkeypatch):
    c = api.Cache(1, 3)
    monkeypatch.setattr(api, "monotonic", lambda: 1)
    a = c.get("a", object)
    assert c.get("a", object) is a
    monkeypatch.setattr(api, "monotonic", lambda: 4)
    assert c.get("a", object) is not a
    c.get("b", object)
    assert list(c.entries) == ["b"]
    with api.GATE:
        assert client.post("/finance/evaluate", json={}).status_code == 503
