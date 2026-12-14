"""Scientific validation of the V4 VPP simulation."""

import importlib
import math
import time
from dataclasses import replace

import numpy as np

from fastapi.testclient import TestClient

from src.vpp_engine import (
    VPPConfig,
    simulate_vpp,
    twin
)

from src.twin_api import load_weather


PASSED = 0


def check(name, condition, detail=""):
    global PASSED

    assert condition, f"{name}: {detail}"

    PASSED += 1

    print(
        f"[PASS {PASSED:02d}] {name}",
        f"| {detail}" if detail else ""
    )


def arr(scenario, key):
    return np.asarray(
        scenario[key],
        dtype=float
    )


start = time.perf_counter()

cfg = VPPConfig()

weather = load_weather(
    cfg.city,
    2025
)

result = simulate_vpp(
    weather,
    cfg
)

scenarios = result["scenarios"]

base = scenarios["baseline"]

batt = twin.CATALOG["batteries"][
    cfg.battery_key
]

eta = math.sqrt(batt["rte"])

capacity = (
    cfg.batt_kwh * cfg.battery_households
)

reserve = capacity * max(
    1 - batt["dod"],
    cfg.reserve_pct / 100
)

pmax = capacity * batt["max_c_rate"]

tol = 1e-5

print("\n========== VPP SCIENTIFIC VALIDATION ==========")

check(
    "Full-year hourly coverage",
    len(result["timestamp"]) == 8760
)

check(
    "Installed fleet capacity",
    abs(result["installed_storage_mwh"] - 51.2) < tol
)

for mode, s in scenarios.items():

    feeder = arr(s, "feeder_kw")
    load = arr(s, "load_kw")
    pv = arr(s, "pv_kw")
    chg = arr(s, "charge_kw")
    dis = arr(s, "discharge_kw")

    residual = feeder - load + pv - chg + dis

    error = float(
        np.max(np.abs(residual))
    )

    check(
        f"{mode}: feeder power conservation",
        error < tol,
        f"Maximum residual = {error:.3e} kW"
    )

    check(
        f"{mode}: finite numerical outputs",
        all(
            np.isfinite(np.asarray(v)).all()
            for v in s.values()
            if isinstance(v, list)
        )
    )

    check(
        f"{mode}: identical demand and PV",
        np.array_equal(load, arr(base, "load_kw"))
        and np.array_equal(pv, arr(base, "pv_kw"))
    )

    if mode == "baseline":
        continue

    energy = arr(s, "stored_kwh")
    soc = arr(s, "soc_pct")

    previous = np.concatenate((
        [s["initial_stored_kwh"]],
        energy[:-1]
    ))

    energy_error = (
        energy - previous
        - eta * chg
        + dis / eta
    )

    error = float(
        np.max(np.abs(energy_error))
    )

    check(
        f"{mode}: battery energy conservation",
        error < tol,
        f"Maximum residual = {error:.3e} kWh"
    )

    check(
        f"{mode}: physical SOC bounds",
        np.min(soc) >= 100 * (1 - batt["dod"]) - tol
        and np.max(soc) <= 100 + tol,
        f"SOC = {soc.min():.3f}% to {soc.max():.3f}%"
    )

    check(
        f"{mode}: backup reserve respected",
        np.min(energy) >= reserve - tol
    )

    check(
        f"{mode}: aggregate C-rate constraint",
        np.max(chg) <= pmax + tol
        and np.max(dis) <= pmax + tol
    )

    check(
        f"{mode}: non-negative battery power",
        np.min(chg) >= -tol
        and np.min(dis) >= -tol
    )

    # Fleet-level charging and discharging may coexist
    # across different cohorts, so do not prohibit that
    # at aggregate level.

    temperature = arr(s, "peak_pack_temp_c")

    active = (chg + dis) > tol

    check(
        f"{mode}: active thermal limit in Jaipur",
        np.all(
            temperature[active]
            <= batt["t_cutoff_c"] + tol
        ),
        f"Peak = {temperature.max():.3f} C"
    )

    cold = (
        weather["temp_air"].to_numpy()
        < batt["t_low_charge_c"]
    )

    check(
        f"{mode}: cold charging lockout",
        np.all(chg[cold] <= tol),
        f"Cold exposure hours = {cold.sum()}"
    )


print("\n========== ZERO ADOPTION TEST ==========")

zero_cfg = replace(
    cfg,
    battery_households=0
)

zero = simulate_vpp(
    weather,
    zero_cfg
)

zero_base = arr(
    zero["scenarios"]["baseline"],
    "feeder_kw"
)

check(
    "Zero adoption: identical feeder profiles",
    all(
        np.array_equal(
            zero_base,
            arr(s, "feeder_kw")
        )
        for s in zero["scenarios"].values()
    )
)

check(
    "Zero adoption: zero battery energy",
    all(
        np.all(arr(s, "charge_kw") == 0)
        and np.all(arr(s, "discharge_kw") == 0)
        for s in zero["scenarios"].values()
    )
)


print("\n========== COLD CLIMATE TEST ==========")

leh_cfg = replace(
    cfg,
    city="leh",
    battery_key="climate_flex_naion"
)

leh_weather = load_weather(
    "leh",
    2025
)

leh = simulate_vpp(
    leh_weather,
    leh_cfg
)

leh_batt = twin.CATALOG["batteries"][
    leh_cfg.battery_key
]

cold = (
    leh_weather["temp_air"].to_numpy()
    < leh_batt["t_low_charge_c"]
)

check(
    "Leh: cold exposure exists",
    np.any(cold),
    f"Exposure hours = {cold.sum()}"
)

for mode in ("independent", "coordinated"):

    s = leh["scenarios"][mode]

    check(
        f"Leh {mode}: cold charging blocked",
        np.all(
            arr(s, "charge_kw")[cold] <= tol
        )
    )

    check(
        f"Leh {mode}: lockout fleet count",
        np.all(
            arr(s, "cold_locked_units")[cold]
            == leh_cfg.battery_households
        )
    )


print("\n========== REPRODUCIBILITY ==========")

repeat = simulate_vpp(
    weather,
    cfg
)

check(
    "Deterministic seeded simulation",
    repeat == result
)


print("\n========== LEAP YEAR ==========")

leap_weather = load_weather(
    cfg.city,
    2024
)

leap = simulate_vpp(
    leap_weather,
    cfg
)

check(
    "Leap year hourly coverage",
    len(leap["timestamp"]) == 8784
)

check(
    "February 29 hourly coverage",
    sum(
        str(t).startswith("2024-02-29")
        for t in leap["timestamp"]
    ) == 24
)


print("\n========== API REGRESSION ==========")

api = importlib.import_module("src.06_api")

client = TestClient(api.app)

r = client.get("/vpp/config")

check(
    "VPP configuration API",
    r.status_code == 200
    and len(r.json()["cities"]) == 11
)

r = client.post(
    "/vpp/simulate",
    json={"include_hourly": True}
)

check(
    "Annual telemetry API",
    r.status_code == 200
)

annual = r.json()

check(
    "Annual API monthly coverage",
    len(annual["monthly"]) == 12
)

r = client.post(
    "/vpp/day",
    json={
        "city": "jaipur",
        "year": 2025,
        "day": "2025-06-17"
    }
)

check(
    "Daily telemetry API",
    r.status_code == 200
    and len(r.json()["hourly"]) == 24
)

daily = r.json()

indices = [
    i for i, t in enumerate(annual["timestamp"])
    if t.startswith("2025-06-17")
]

for mode in (
    "baseline",
    "independent",
    "coordinated"
):

    expected = arr(
        annual["scenarios"][mode],
        "feeder_kw"
    )[indices]

    actual = np.array([
        row[mode]["feeder_kw"]
        for row in daily["hourly"]
    ])

    check(
        f"{mode}: daily/annual telemetry equivalence",
        np.array_equal(expected, actual)
    )

    monthly_import = sum(
        row[mode]["grid_import_mwh"]
        for row in annual["monthly"]
    )

    check(
        f"{mode}: monthly/annual energy consistency",
        abs(
            monthly_import
            - annual["summary"][mode]["grid_import_mwh"]
        ) < tol
    )


invalid = [
    {"city": "unknown"},
    {"households": 100},
    {"battery_households": 20000},
    {"reserve_pct": 110},
    {"batt_kwh": -1},
    {"coordinated_start": 21}
]

for payload in invalid:

    r = client.post(
        "/vpp/simulate",
        json=payload
    )

    check(
        f"Invalid input rejected: {payload}",
        r.status_code == 422
    )


check(
    "Existing health endpoint",
    client.get("/health").status_code == 200
)


print("\n========== FINAL VPP RESULTS ==========")

for mode, summary in result["summary"].items():

    print(
        mode.upper(),
        "| Peak:",
        round(summary["peak_import_mw"], 3),
        "MW | Reduction:",
        round(summary["peak_reduction_pct"], 3),
        "%"
    )


print("\n" + "=" * 60)

print(f"ALL {PASSED} VPP VALIDATION CHECKS PASSED")

print(
    "Total validation runtime:",
    round(time.perf_counter() - start, 2),
    "seconds"
)

print("=" * 60)
