"""
Geo-Smart BESS V4 Digital Twin API.

Uses the original electro-thermal physics engine.
No separate or simplified simulation model.
"""

import importlib
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

from src.simulation_cache import replay
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

router = APIRouter(tags=["Digital Twin"])

ROOT = Path(__file__).resolve().parents[1]
twin = importlib.import_module("src.03_physics_twin")

CITIES = twin.CITIES
CATALOG = twin.CATALOG

BatteryKey = Literal[
    "nmc_generic",
    "lfp_tropic_max",
    "climate_flex_ip65",
    "climate_flex_naion"
]

RES_ARCHETYPES = {
    "home_a",
    "home_b"
}

CI_ARCHETYPES = {
    "ci_cold_storage",
    "ci_1shift",
    "ci_2shift",
    "ci_continuous",
    "ci_bpcl_ev_hub",
    "ci_commercial_it"
}


class TwinRequest(BaseModel, extra="forbid", allow_inf_nan=False):

    city: str = "jaipur"
    year: Literal[2023, 2024, 2025] = 2025

    sector: Literal[
        "residential", "industry"
    ] = "residential"

    archetype: str = "home_a"

    monthly_kwh: float = Field(
        default=510, gt=50, le=300000
    )

    contract_kva: float = Field(
        default=5, gt=1, le=1000
    )

    panel_key: Literal[
        "mono_perc", "topcon_bifacial"
    ] = "mono_perc"

    pv_kwp: float = Field(
        default=3.0, ge=0, le=5000
    )

    battery_key: BatteryKey = "lfp_tropic_max"

    batt_kwh: float = Field(
        default=5.12, ge=0, le=20000
    )

    policy_regime: Literal[
        "net_metering",
        "net_billing",
        "tod_only",
        "ci_tod_kva"
    ] = "net_billing"

    dispatch_start_hr: int = Field(
        default=18, ge=15, le=19
    )

    critical_load_pct: float = Field(
        default=80, ge=15, le=100
    )

    include_dispatch_pay: bool = False
    include_backup_credit: bool = False

    subsidy_pct: float = Field(
        default=0.0, ge=0, le=0.5
    )

    has_ev: bool = False

    ev_daily_kwh: float = Field(
        default=0, ge=0, le=100
    )

    seed: int = Field(
        default=42, ge=0, le=2147483647
    )

    @model_validator(mode="after")
    def validate_configuration(self):

        if self.city not in CITIES:
            raise ValueError("Unsupported climate anchor")

        allowed = (
            RES_ARCHETYPES
            if self.sector == "residential"
            else CI_ARCHETYPES
        )

        if self.archetype not in allowed:
            raise ValueError(
                "Archetype does not match selected sector"
            )

        if self.sector == "industry":
            if self.policy_regime != "ci_tod_kva":
                raise ValueError(
                    "Industry requires ci_tod_kva policy"
                )
        elif self.policy_regime == "ci_tod_kva":
            raise ValueError(
                "Residential sector requires residential policy"
            )

        return self


class DayRequest(TwinRequest):

    day: date = date(2025, 6, 17)

    @model_validator(mode="after")
    def validate_day(self):

        if self.day.year != self.year:
            raise ValueError(
                "Selected date must match simulation year"
            )

        return self


class YearRequest(TwinRequest):

    include_hourly: bool = False


class CompareRequest(DayRequest):

    batteries: list[BatteryKey] = Field(
        default_factory=lambda: [
            "nmc_generic",
            "lfp_tropic_max",
            "climate_flex_ip65",
            "climate_flex_naion"
        ],
        min_length=2,
        max_length=4
    )

    @model_validator(mode="after")
    def validate_batteries(self):

        if len(set(self.batteries)) != len(self.batteries):
            raise ValueError(
                "Battery comparison requires distinct technologies"
            )

        if self.batt_kwh <= 0:
            raise ValueError(
                "Battery comparison requires positive capacity"
            )

        return self


def load_weather(city, year):

    path = ROOT / "data" / "weather" / f"{city}_hourly.parquet"

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Historical weather unavailable"
        )

    return _weather_year(path, year, path.stat().st_mtime_ns)


@lru_cache(maxsize=16)
def _weather_year(path, year, revision):
    weather = pd.read_parquet(path, filters=[("year", "=", year)], use_threads=False)

    weather = weather.loc[
        weather["year"] == year
    ].sort_values("timestamp").reset_index(drop=True)

    expected = 8784 if year == 2024 else 8760

    if len(weather) != expected:
        raise HTTPException(
            status_code=500,
            detail="Incomplete historical weather year"
        )

    timestamps = pd.to_datetime(weather["timestamp"])

    if not timestamps.diff().iloc[1:].eq(
        pd.Timedelta(hours=1)
    ).all():
        raise HTTPException(
            status_code=500,
            detail="Weather timestamps are not hourly-contiguous"
        )

    return weather


def run_physics(req, *, return_accounting=False, initial_state=None):

    weather = load_weather(req.city, req.year)

    profile = twin.SiteProfile(
        sector=req.sector,
        archetype=req.archetype,
        monthly_kwh=req.monthly_kwh,
        contract_kva=req.contract_kva,
        has_ev=req.has_ev,
        ev_daily_kwh=req.ev_daily_kwh
    )

    spec = twin.DesignSpec(
        city=req.city,
        panel_key=req.panel_key,
        pv_kwp=req.pv_kwp,
        battery_key=req.battery_key,
        batt_kwh=req.batt_kwh,
        policy_regime=req.policy_regime,
        dispatch_start_hr=req.dispatch_start_hr,
        include_dispatch_pay=req.include_dispatch_pay,
        include_backup_credit=req.include_backup_credit,
        subsidy_pct=req.subsidy_pct,
        reserve_pct=getattr(req, "reserve_pct", 0.0),
        critical_pct=req.critical_load_pct / 100.0
    )

    result = twin.simulate_year(
        weather,
        profile,
        spec,
        np.random.default_rng(req.seed),
        return_telemetry=True,
        initial_state=initial_state,
        return_accounting=return_accounting
    )

    telemetry = pd.DataFrame(result.pop("telemetry"))

    return result, telemetry


def metadata(req):

    return {
        "engine": "Geo-Smart BESS electro-thermal physics twin",
        "weather_source": "Repository historical weather archive",
        "year": req.year,
        "timezone": "Asia/Kolkata",
        "time_step_hours": 1,
        "soc_timestamp": "end_of_hour",
        "seed": req.seed,
        "load_source": "Synthetic consumption archetype",
        "outage_source": "Seeded stochastic outage model",
        "validation": "Software simulation; hardware bench validation pending",
        "subsidy_assumption": req.subsidy_pct,
        "thermal_model": "Lumped thermal ODE with configured PCM offset"
    }


def summarize(df):

    return {
        "hours": int(len(df)),
        "pv_kwh": float(df.pv_kw.sum()),
        "load_kwh": float(df.load_kw.sum()),
        "battery_charge_kwh": float(df.charge_kw.sum()),
        "battery_discharge_kwh": float(df.discharge_kw.sum()),
        "grid_import_kwh": float(df.grid_import_kw.sum()),
        "grid_export_kwh": float(df.grid_export_kw.sum()),
        "diesel_kwh": float(df.dg_kw.sum()),
        "unserved_critical_kwh": float(df.unserved_kw.sum()),
        "shed_noncritical_kwh": float(df.shed_noncritical_kw.sum()),
        "curtailed_pv_kwh": float(df.curtailed_pv_kw.sum()),
        "peak_pack_temp_c": float(df.pack_temp_c.max()),
        "peak_ambient_c": float(df.ambient_c.max()),
        "min_soc_pct": float(df.soc_pct.min()),
        "max_soc_pct": float(df.soc_pct.max()),
        "final_soc_pct": float(df.soc_pct.iloc[-1]),
        "outage_hours": int(df.outage.sum()),
        "thermal_derate_hours": int(
            (df.thermal_derate < 1).sum()
        ),
        "thermal_guard_hours": int(
            (df.thermal_guard_scale < 1).sum()
        ),
        "cold_lockout_hours": int(
            df.cold_charge_lockout.sum()
        )
    }


def extract_day(req, annual, telemetry):

    timestamps = pd.to_datetime(telemetry.timestamp)

    mask = timestamps.dt.date == req.day

    indices = np.flatnonzero(mask.to_numpy())

    if len(indices) != 24:
        raise HTTPException(
            status_code=404,
            detail="Requested day is incomplete or unavailable"
        )

    first = int(indices[0])

    daily = telemetry.loc[mask].reset_index(drop=True)

    summary = summarize(daily)

    summary["initial_soc_pct"] = (
        float(telemetry.soc_pct.iloc[first - 1])
        if first > 0
        else (50.0 if req.batt_kwh > 0 else 0.0)
    )

    return {
        "metadata": metadata(req),
        "configuration": req.model_dump(mode="json"),
        "date": req.day.isoformat(),
        "summary": summary,
        "annual_kpis": annual,
        "hourly": daily.to_dict(orient="records")
    }


def simulate_day(req: DayRequest):

    annual, telemetry = run_physics(req)

    return extract_day(req, annual, telemetry)


def simulate_year_endpoint(req: YearRequest):

    annual, telemetry = run_physics(req)

    response = {
        "metadata": metadata(req),
        "configuration": req.model_dump(mode="json"),
        "summary": summarize(telemetry),
        "annual_kpis": annual
    }

    if req.include_hourly:
        response["hourly"] = telemetry.to_dict(
            orient="records"
        )

    return response


def simulate_compare(req: CompareRequest):

    results = []

    for battery in req.batteries:

        config = DayRequest.model_validate({
            **req.model_dump(exclude={"batteries"}),
            "battery_key": battery
        })

        annual, telemetry = run_physics(config)

        result = extract_day(config, annual, telemetry)

        results.append({
            "battery_key": battery,
            "summary": result["summary"],
            "annual_kpis": result["annual_kpis"],
            "hourly": result["hourly"]
        })

    return {
        "metadata": metadata(req),
        "configuration": req.model_dump(mode="json"),
        "date": req.day.isoformat(),
        "comparison_basis": (
            "Identical weather, PV, battery capacity, "
            "load, policy and random seed"
        ),
        "results": results
    }

router.post("/simulate/day")(replay(simulate_day))

router.post("/simulate/year")(replay(simulate_year_endpoint))

router.post("/simulate/compare")(replay(simulate_compare))
