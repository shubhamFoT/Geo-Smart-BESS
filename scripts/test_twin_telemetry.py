"""Validate optional telemetry against the original KPI pathway."""

import sys
import importlib
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

twin = importlib.import_module("src.03_physics_twin")

weather = pd.read_parquet(
    ROOT / "data/weather/jaipur_hourly.parquet"
)

weather = weather[
    weather["year"] == 2025
].reset_index(drop=True)

profile = twin.SiteProfile(
    sector="residential",
    archetype="home_a",
    monthly_kwh=510,
    contract_kva=5
)

spec = twin.DesignSpec(
    city="jaipur",
    panel_key="mono_perc",
    pv_kwp=3.0,
    battery_key="lfp_tropic_max",
    batt_kwh=5.12,
    subsidy_pct=0.0
)

baseline = twin.simulate_year(
    weather, profile, spec,
    np.random.default_rng(42)
)

extended = twin.simulate_year(
    weather, profile, spec,
    np.random.default_rng(42),
    return_telemetry=True
)

telemetry = extended.pop("telemetry")

assert baseline == extended, (
    "Telemetry changed original simulation outputs"
)

print("Original simulation KPI equivalence: PASS")

df = pd.DataFrame(telemetry)

assert len(df) == 8760
assert not df.isna().any().any()

print("Hourly telemetry completeness: PASS")

batt = twin.CATALOG["batteries"][spec.battery_key]
soc_min = spec.batt_kwh * (1 - batt["dod"])

assert df.soc_kwh.min() >= soc_min - 1e-6
assert df.soc_kwh.max() <= spec.batt_kwh + 1e-6

print("Battery SOC operating bounds: PASS")

assert not (
    (df.charge_kw > 1e-8) &
    (df.discharge_kw > 1e-8)
).any()

print("No simultaneous charging/discharging: PASS")

eta = np.sqrt(batt["rte"])

soc_start = np.r_[
    spec.batt_kwh * 0.5,
    df.soc_kwh.to_numpy()[:-1]
]

soc_expected = (
    soc_start
    + df.charge_kw.to_numpy() * eta
    - df.discharge_kw.to_numpy() / eta
)

soc_error = np.max(
    np.abs(df.soc_kwh.to_numpy() - soc_expected)
)

assert soc_error < 1e-6

print("Battery energy conservation: PASS")

supply = (
    df.pv_kw
    + df.discharge_kw
    + df.grid_import_kw
    + df.dg_kw
    + df.unserved_kw
)

demand = (
    df.load_kw
    - df.shed_noncritical_kw
    + df.charge_kw
    + df.grid_export_kw
    + df.curtailed_pv_kw
)

balance_error = float(np.max(np.abs(supply - demand)))

assert balance_error < 1e-6

print("Site energy conservation: PASS")

assert (
    df.loc[df.cold_charge_lockout, "charge_kw"] <= 1e-8
).all()

print("Cold charging lockout consistency: PASS")

print("\n========== TELEMETRY SUMMARY ==========")
print("Hours:", len(df))
print("Telemetry fields:", len(df.columns))
print("Peak ambient temperature:", df.ambient_c.max())
print("Peak pack temperature:", df.pack_temp_c.max())
print("Minimum SOC:", df.soc_pct.min())
print("Maximum SOC:", df.soc_pct.max())
print("Annual PV generation (kWh):", df.pv_kw.sum())
print("Annual consumption (kWh):", df.load_kw.sum())
print("Battery charged (kWh):", df.charge_kw.sum())
print("Battery discharged (kWh):", df.discharge_kw.sum())
print("Grid import (kWh):", df.grid_import_kw.sum())
print("Grid export (kWh):", df.grid_export_kw.sum())
print("Grid outage hours:", df.outage.sum())
print("Thermal derate hours:", (df.thermal_derate < 1).sum())
print("Thermal guard hours:", (df.thermal_guard_scale < 1).sum())
print("Maximum SOC balance error:", soc_error)
print("Maximum site balance error:", balance_error)

print("\n========== SAMPLE HOURLY TELEMETRY ==========")

print(df.iloc[4000:4024][[
    "timestamp",
    "ambient_c",
    "pack_temp_c",
    "pv_kw",
    "load_kw",
    "soc_pct",
    "charge_kw",
    "discharge_kw",
    "grid_import_kw"
]].round(3).to_string(index=False))

print("\nALL TELEMETRY TESTS PASSED")
