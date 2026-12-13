"""Digital Twin API integration and consistency tests."""

import sys
import importlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

api = importlib.import_module("src.06_api")
client = TestClient(api.app)

payload = {
    "city": "jaipur",
    "year": 2025,
    "day": "2025-06-17",
    "sector": "residential",
    "archetype": "home_a",
    "monthly_kwh": 510,
    "contract_kva": 5,
    "panel_key": "mono_perc",
    "pv_kwp": 3,
    "battery_key": "lfp_tropic_max",
    "batt_kwh": 5.12,
    "policy_regime": "net_billing",
    "seed": 42
}


def post(path, body):

    response = client.post(path, json=body)

    assert response.status_code == 200, (
        path, response.status_code, response.text[:1000]
    )

    return response.json()


print("\n========== DIGITAL TWIN API TESTS ==========")

daily = post("/simulate/day", payload)

assert len(daily["hourly"]) == 24

print("Daily simulation endpoint: PASS")

annual_payload = {
    k: v for k, v in payload.items()
    if k != "day"
}

annual_payload["include_hourly"] = True

annual = post("/simulate/year", annual_payload)

assert len(annual["hourly"]) == 8760

print("Annual simulation endpoint: PASS")

annual_day = [
    row for row in annual["hourly"]
    if row["timestamp"].startswith(payload["day"])
]

assert daily["hourly"] == annual_day

print("Daily/annual telemetry equivalence: PASS")

previous = [
    row for row in annual["hourly"]
    if row["timestamp"].startswith(
        "2025-06-16 23:"
    )
][0]

assert np.isclose(
    previous["soc_pct"],
    daily["summary"]["initial_soc_pct"]
)

print("Continuous SOC history: PASS")

comparison = post(
    "/simulate/compare",
    {
        **payload,
        "batteries": [
            "nmc_generic",
            "lfp_tropic_max",
            "climate_flex_ip65",
            "climate_flex_naion"
        ]
    }
)

assert len(comparison["results"]) == 4

print("Four-battery comparison: PASS")

reference = comparison["results"][0]["hourly"]

for battery in comparison["results"][1:]:

    for key in [
        "timestamp",
        "ambient_c",
        "pv_kw",
        "load_kw",
        "outage"
    ]:

        assert [
            row[key] for row in reference
        ] == [
            row[key] for row in battery["hourly"]
        ], key

print("Identical comparison conditions: PASS")

leap = post(
    "/simulate/day",
    {
        **payload,
        "year": 2024,
        "day": "2024-02-29"
    }
)

assert len(leap["hourly"]) == 24

print("Leap-year simulation: PASS")

for invalid in [
    {"city": "invalid_city"},
    {"day": "2024-06-17"},
    {"batt_kwh": -10},
    {"archetype": "ci_bpcl_ev_hub"}
]:

    response = client.post(
        "/simulate/day",
        json={**payload, **invalid}
    )

    assert response.status_code == 422

print("Invalid configuration rejection: PASS")

bpcl = post(
    "/simulate/day",
    {
        **payload,
        "sector": "industry",
        "archetype": "ci_bpcl_ev_hub",
        "monthly_kwh": 14000,
        "contract_kva": 55,
        "pv_kwp": 40,
        "batt_kwh": 100,
        "critical_load_pct": 60,
        "policy_regime": "ci_tod_kva"
    }
)

assert len(bpcl["hourly"]) == 24

print("BPCL industrial digital twin: PASS")

assert client.get("/health").status_code == 200
assert client.get("/metrics").status_code == 200

print("Existing backend compatibility: PASS")

print("\n========== JAIPUR DAILY SUMMARY ==========")

for key, value in daily["summary"].items():
    print(key, round(value, 4))

print("\n========== BATTERY COMPARISON ==========")

for battery in comparison["results"]:

    s = battery["summary"]
    a = battery["annual_kpis"]

    print(
        battery["battery_key"],
        "| Peak temperature:",
        round(s["peak_pack_temp_c"], 2),
        "| Discharge:",
        round(s["battery_discharge_kwh"], 2),
        "| Estimated life:",
        a["est_batt_life_yr"]
    )

print("\nALL DIGITAL TWIN API TESTS PASSED")
