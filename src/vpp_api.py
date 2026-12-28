"""Geo-Smart BESS V4: Virtual Power Plant API."""

from datetime import date
from dataclasses import asdict
from typing import Literal

import numpy as np
import pandas as pd

from src.simulation_cache import replay
from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from src.vpp_engine import (
    VPPConfig,
    simulate_vpp,
    twin
)

from src.twin_api import load_weather
from src.workload import capacity

router = APIRouter(tags=["Grid Intelligence & VPP"])


class VPPRequest(BaseModel, extra="forbid", allow_inf_nan=False):

    city: str = "jaipur"

    year: Literal[2023, 2024, 2025] = 2025

    households: int = Field(
        default=30000, ge=1, le=1000000
    )

    solar_households: int = Field(
        default=10000, ge=0, le=1000000
    )

    battery_households: int = Field(
        default=10000, ge=0, le=1000000
    )

    monthly_kwh: float = Field(
        default=510, gt=0, le=5000
    )

    pv_kwp: float = Field(
        default=3, ge=0, le=30
    )

    batt_kwh: float = Field(
        default=5.12, gt=0, le=100
    )

    battery_key: Literal[
        "nmc_generic",
        "lfp_tropic_max",
        "climate_flex_ip65",
        "climate_flex_naion"
    ] = "lfp_tropic_max"

    panel_key: Literal[
        "mono_perc",
        "topcon_bifacial"
    ] = "mono_perc"

    reserve_pct: float = Field(
        default=20, ge=0, le=100
    )

    initial_soc_pct: float = Field(
        default=50, ge=0, le=100
    )

    independent_start: int = Field(
        default=18, ge=0, le=23
    )

    coordinated_start: int = Field(
        default=17, ge=0, le=23
    )

    dispatch_end: int = Field(
        default=22, ge=1, le=24
    )

    cohorts: int = Field(
        default=12, ge=1, le=24
    )

    seed: int = Field(
        default=42, ge=0, le=2147483647
    )

    include_hourly: bool = False

    @model_validator(mode="after")
    def validate_config(self):

        self.engine_config().validate()

        return self

    def engine_config(self):

        return VPPConfig(
            **self.model_dump(
                exclude={
                    "year",
                    "include_hourly",
                    "day"
                }
            )
        )


class VPPDayRequest(VPPRequest):

    day: date = date(2025, 6, 17)

    @model_validator(mode="after")
    def validate_date(self):

        if self.day.year != self.year:
            raise ValueError(
                "Selected date must match simulation year"
            )

        return self


def execute(req):

    weather = load_weather(
        req.city,
        req.year
    )

    with capacity():
        result = simulate_vpp(weather, req.engine_config())

    result["metadata"]["year"] = req.year

    result["metadata"]["validation"] = (
        "Numerical simulation; "
        "hardware and feeder field validation pending"
    )

    result["metadata"]["dispatch"] = (
        "Historical perfect-forecast heuristic; "
        "not a real-time optimal controller"
    )

    # Temperature and SOC are not applicable
    # to scenarios without installed batteries.
    for mode, summary in result["summary"].items():

        if mode == "baseline" or req.battery_households == 0:

            summary["peak_pack_temp_c"] = None
            summary["final_soc_pct"] = None

    return result


def monthly_summary(result):

    timestamps = pd.to_datetime(
        result["timestamp"]
    )

    rows = []

    for month in range(1, 13):

        mask = timestamps.month == month

        if not np.any(mask):
            continue

        row = {"month": month}

        base = np.asarray(
            result["scenarios"]["baseline"]["feeder_kw"]
        )[mask]

        base_peak = max(0.0, float(base.max()))

        for mode, scenario in result["scenarios"].items():

            feeder = np.asarray(
                scenario["feeder_kw"]
            )[mask]

            discharge = np.asarray(
                scenario["discharge_kw"]
            )[mask]

            charge = np.asarray(
                scenario["charge_kw"]
            )[mask]

            peak = max(
                0.0, float(feeder.max())
            )

            row[mode] = {
                "peak_import_mw": peak / 1000,

                "peak_reduction_pct": (
                    100 * (base_peak - peak) / base_peak
                    if base_peak > 0 else 0.0
                ),

                "grid_import_mwh": float(
                    np.maximum(feeder, 0).sum() / 1000
                ),

                "grid_export_mwh": float(
                    np.maximum(-feeder, 0).sum() / 1000
                ),

                "battery_charge_mwh": float(
                    charge.sum() / 1000
                ),

                "battery_discharge_mwh": float(
                    discharge.sum() / 1000
                )
            }

        rows.append(row)

    return rows


@router.get("/vpp/config")
def vpp_config():

    return {
        "defaults": {
            **asdict(VPPConfig()),
            "year": 2025
        },

        "years": [2023, 2024, 2025],

        "cities": [
            {
                "key": key,
                "name": value.get("name", key.title())
            }
            for key, value in twin.CITIES.items()
        ],

        "batteries": [
            {
                "key": key,
                "label": value["label"],
                "rte": value["rte"],
                "dod": value["dod"],
                "max_c_rate": value["max_c_rate"]
            }
            for key, value
            in twin.CATALOG["batteries"].items()
        ],

        "panels": [
            {
                "key": key,
                "label": value["label"]
            }
            for key, value
            in twin.CATALOG["panels"].items()
        ],

        "model_status": "Research prototype",

        "battery_export_assumed": True
    }


def vpp_simulate(req: VPPRequest):

    result = execute(req)

    result["monthly"] = monthly_summary(result)

    if not req.include_hourly:

        result.pop("timestamp")
        result.pop("scenarios")

    return result


def vpp_day(req: VPPDayRequest):

    result = execute(req)

    timestamps = pd.to_datetime(
        result["timestamp"]
    )

    mask = timestamps.date == req.day

    indices = np.flatnonzero(mask)

    if len(indices) != 24:
        raise RuntimeError(
            "Expected 24 hourly records"
        )

    first = int(indices[0])

    hourly = []

    for i in indices:

        row = {
            "timestamp": result["timestamp"][i]
        }

        for mode, scenario in result["scenarios"].items():

            row[mode] = {
                key: values[i]
                for key, values in scenario.items()
                if isinstance(values, list)
            }

            if mode == "baseline" or req.battery_households == 0:

                row[mode]["soc_pct"] = None
                row[mode]["peak_pack_temp_c"] = None

        hourly.append(row)

    base = np.array([
        row["baseline"]["feeder_kw"]
        for row in hourly
    ])

    base_peak = max(0.0, float(base.max()))

    daily_summary = {}

    for mode, scenario in result["scenarios"].items():

        feeder = np.array([
            row[mode]["feeder_kw"]
            for row in hourly
        ])

        charge = np.array([
            row[mode]["charge_kw"]
            for row in hourly
        ])

        discharge = np.array([
            row[mode]["discharge_kw"]
            for row in hourly
        ])

        peak = max(
            0.0, float(feeder.max())
        )

        initial_energy = (
            scenario["stored_kwh"][first - 1]
            if first > 0
            else scenario["initial_stored_kwh"]
        )

        daily_summary[mode] = {

            "peak_import_mw": peak / 1000,

            "peak_reduction_pct": (
                100 * (base_peak - peak) / base_peak
                if base_peak > 0 else 0.0
            ),

            "maximum_ramp_mw_per_hour": float(
                np.abs(np.diff(feeder)).max() / 1000
            ),

            "grid_import_mwh": float(
                np.maximum(feeder, 0).sum() / 1000
            ),

            "grid_export_mwh": float(
                np.maximum(-feeder, 0).sum() / 1000
            ),

            "battery_charge_mwh": float(
                charge.sum() / 1000
            ),

            "battery_discharge_mwh": float(
                discharge.sum() / 1000
            ),

            "initial_stored_mwh": initial_energy / 1000,

            "final_stored_mwh": (
                scenario["stored_kwh"][indices[-1]]
                / 1000
            ),

            "peak_pack_temp_c": (
                max(
                    scenario["peak_pack_temp_c"][i]
                    for i in indices
                )
                if mode != "baseline"
                and req.battery_households > 0
                else None
            )
        }

    return {
        "configuration": result["configuration"],
        "metadata": result["metadata"],
        "date": str(req.day),
        "installed_storage_mwh": (
            result["installed_storage_mwh"]
        ),
        "summary": daily_summary,
        "annual_summary": result["summary"],
        "hourly": hourly
    }

router.post("/vpp/simulate")(replay(vpp_simulate))

router.post("/vpp/day")(replay(vpp_day))
