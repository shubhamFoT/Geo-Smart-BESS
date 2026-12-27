"""Grid-connected, hourly campus screening. All presets are synthetic."""

import base64
from datetime import date
from typing import Annotated, Literal
import numpy as np
from pydantic import Field, model_validator
from src.finance_api import Model, Rate, Hour, UnitPrice
from src.finance_utils import evaluate_project_finance
from src.twin_api import twin, CITIES, CATALOG, load_weather
from src.workload import checkpoint

PACK = "lfp_tropic_max"
PANEL = "mono_perc"
Power = Annotated[float, Field(ge=0, le=10000)]
# count, occupied fraction, opening, closing, then connected kW by circuit per building
PRESET = {
    "Academic": (3, 0.8, 8, 18, 12, 62, 8, 18, 0, 2),
    "Laboratories": (2, 0.7, 9, 19, 8, 45, 4, 12, 32, 12),
    "Library and administration": (1, 0.75, 8, 21, 13, 50, 6, 16, 0, 5),
    "Hostels": (2, 0.9, 0, 24, 12, 30, 16, 30, 0, 6),
    "Cafeteria and common facilities": (1, 0.8, 6, 22, 6, 14, 5, 42, 0, 4),
}


class Building(Model):
    count: int = Field(ge=0, le=100)
    occupancy: Rate
    start: Hour
    end: int = Field(ge=1, le=24)
    lighting: Power
    hvac: Power
    fans: Power
    plugs: Power
    lab: Power
    critical: Power

    @model_validator(mode="after")
    def hours(self):
        if self.end <= self.start:
            raise ValueError("Closing must follow opening")
        return self


def buildings():
    return {
        k: Building(**dict(zip(Building.model_fields, v, strict=True)))
        for k, v in PRESET.items()
    }


class Campus(Model):
    city: str = "delhi"
    year: Literal[2023, 2024, 2025] = 2025
    day: int = Field(168, ge=1, le=366)
    buildings: dict[str, Building] = Field(default_factory=buildings)
    vacation: list[Annotated[int, Field(ge=1, le=12)]] = Field(
        default_factory=lambda: [6, 7]
    )
    holidays: list[str] = Field(
        default_factory=lambda: ["01-26", "08-15", "10-02"], max_length=366
    )
    pv_kwp: Power = 600
    battery_kwh: Power = 300
    inverter_kw: Power = 120
    energy_rate: UnitPrice | None = None
    demand_rate: UnitPrice | None = None
    control_cost: float = Field(450000, ge=1000, le=1e9)
    recovery: Rate = 0.6
    flexible: float = Field(0.2, ge=0, le=0.2)
    meter: str | None = Field(None, max_length=46848)

    @model_validator(mode="after")
    def valid(self):
        if self.city not in CITIES or self.day > 365 + (self.year == 2024):
            raise ValueError("Unknown city or day")
        if self.buildings.keys() != PRESET.keys():
            raise ValueError("Expected all five building categories")
        for h in self.holidays:
            date.fromisoformat(f"{self.year}-{h}")
        if bool(self.battery_kwh) != bool(self.inverter_kw):
            raise ValueError("Set both battery capacities or zero both")
        if self.meter is not None:
            self.readings()
        return self

    def readings(self):
        raw = base64.b64decode(self.meter, validate=True)
        if len(raw) != 96 * (365 + (self.year == 2024)):
            raise ValueError("Incomplete hourly record")
        values = np.frombuffer(raw, dtype="<u4") / 1000
        if values.max() > 100000:
            raise ValueError("Meter exceeds 100 MW")
        return values


def profiles(c, w, pv):
    if c.meter is not None:
        # Without an end-use audit no circuit can be assumed flexible.
        a = c.readings()
        return a, a, a, {}, 0.0, 0.0, []
    h = w.hour.to_numpy()
    t = w.temp_air.to_numpy()
    stamp = w.timestamp.dt
    term = ~(
        w.month.isin(c.vacation) | stamp.strftime("%m-%d").isin(c.holidays)
    ).to_numpy()
    weekday = stamp.day_of_week.to_numpy() < 5
    thermal = np.clip((t - 24) / 14, 0, 1) + 0.4 * np.clip((16 - t) / 16, 0, 1)
    baseline = np.zeros(len(w))
    saved = baseline.copy()
    protected = baseline.copy()
    parts = {}
    tasks = []
    for name in PRESET:
        b = c.buildings[name]
        opened = (h >= b.start) & (h < b.end)
        activity = np.where(term, np.where(weekday, 1.0, 0.18), 0.12)
        if name == "Hostels":
            activity = np.where(term, 1.0, 0.35) * np.where(
                weekday & (h >= 9) & (h < 17), 0.45, 1.0
            )
        elif name.startswith("Cafeteria"):
            activity = np.where(term, np.where(weekday, 1.0, 0.6), 0.28)
        occ = b.occupancy * opened * activity
        essential = b.count * (b.critical + b.lab * occ)
        room = b.count * (
            b.lighting + b.hvac * thermal + b.fans * np.clip((t - 18) / 10, 0, 1)
        )
        idle = room * 0.10 * (~opened)
        fixed = essential + room * occ + idle + b.count * b.plugs * 0.8 * occ
        task = b.count * b.plugs * c.flexible * occ.reshape(-1, 24)[:, b.end - 1]
        fixed[b.end - 1 :: 24] += b.count * b.plugs * 0.2 * occ[b.end - 1 :: 24]
        baseline += fixed
        protected += essential
        saved += idle * c.recovery
        parts[name] = dict(
            load_kwh=float(fixed.sum()),
            saved_kwh=float(idle.sum() * c.recovery),
            installed_kw=b.count
            * (b.lighting + b.hvac + b.fans + b.plugs + b.lab + b.critical),
        )
        tasks.append((name, b, task))
    managed = (baseline - saved).reshape(-1, 24)
    rows = np.arange(len(managed))
    moved = 0.0
    audit = []
    # Greedy, one intact plug task per category/day. Compare marginal net loads.
    for name, b, task in tasks:
        origin = b.end - 1
        managed[:, origin] -= task
        net = managed - pv.reshape(-1, 24)
        dest = b.start + net[:, b.start : b.end].argmin(axis=1)
        dest = np.where(net[rows, dest] < net[:, origin] - 1e-9, dest, origin)
        managed[rows, dest] += task
        moved += float(task[dest != origin].sum())
        i = c.day - 1
        audit.append(
            dict(
                group=name, origin=origin, destination=int(dest[i]), kwh=float(task[i])
            )
        )
    return baseline, managed.ravel(), protected, parts, float(saved.sum()), moved, audit


def study(c, full=False):
    checkpoint("Matching campus schedules")
    w = load_weather(c.city, c.year)
    tariff = twin.TARIFFS["industry"][c.city]
    pv = twin.compute_hourly_pv_kw(w, CITIES[c.city], PANEL, 1.0)
    solar = pv * c.pv_kwp
    a, b, essential, parts, saved, moved, tasks = profiles(c, w, solar)
    if np.any(b + 1e-8 < essential) or not np.isclose(
        (a - b).sum(), saved, rtol=1e-10, atol=1e-6
    ):
        raise ArithmeticError("Campus service or task balance failed")
    checkpoint("Thermal dispatch")
    spec = twin.DesignSpec(c.city, PANEL, c.pv_kwp, PACK, c.battery_kwh, "ci_tod_kva")
    profile = twin.SiteProfile(
        "industry",
        "ci_commercial_it",
        b.sum() / 12,
        max(1.0, b.max() / tariff["power_factor"]),
    )
    floor = c.battery_kwh * (1 - CATALOG["batteries"][PACK]["dod"])
    result = twin.simulate_year(
        w,
        profile,
        spec,
        np.random.default_rng(0),
        True,
        return_accounting=True,
        initial_state=(floor, float(w.temp_air.iloc[0])),
        pv_per_kwp=pv,
        campus_load=b,
        inverter_kw=c.inverter_kw,
    )
    cost = result["accounting"]
    tr = result["telemetry"]
    charge, discharge, soc, grid, temp = [
        np.array(tr[k])
        for k in (
            "charge_kw",
            "discharge_kw",
            "soc_kwh",
            "grid_import_kw",
            "pack_temp_c",
        )
    ]
    rate = c.energy_rate
    if rate is None:
        rate = np.select(
            [w.hour.isin(tariff[k + "_hours"]) for k in ("peak", "solar")],
            [tariff["tod_peak_inr_kwh"], tariff["tod_solar_inr_kwh"]],
            tariff["base_import_inr_kwh"],
        )
    demand = (
        tariff["demand_charge_inr_kva_mo"] if c.demand_rate is None else c.demand_rate
    )
    zero = np.zeros_like(a)
    cases = {}
    for name, load, gen, imports in [
        ("A", a, zero, a),
        ("B", b, zero, b),
        ("C", b, solar, np.maximum(b - solar, 0)),
        ("D", b, solar, grid),
    ]:
        storage = name == "D"
        peaks = [float(imports[w.month == m].max()) for m in range(1, 13)]
        bill = float(
            (imports * rate).sum() + sum(peaks) * demand / tariff["power_factor"]
        )
        capex = (
            (c.control_cost if name != "A" else 0)
            + (cost["pv_gross_inr"] if name in "CD" else 0)
            + (cost["battery_net_inr"] if storage else 0)
        )
        saving = cases["A"]["bill_inr"] - bill if cases else 0.0
        net = saving - 0.01 * capex
        npv = (
            evaluate_project_finance(
                capex,
                saving,
                c.battery_kwh if storage else 0,
                PACK,
                CATALOG,
                cost["battery_life_yr"] or 11,
                pv_deg=0,
                tariff_esc=0,
            )["npv_11yr_inr"]
            if capex
            else 0.0
        )
        ch = float(charge.sum()) if storage else 0.0
        dis = float(discharge.sum()) if storage else 0.0
        stored = float(soc[-1] - floor) if storage else 0.0
        direct = float(np.minimum(load, gen).sum())
        cases[name] = dict(
            load_kwh=float(load.sum()),
            grid_kwh=float(imports.sum()),
            pv_kwh=float(gen.sum()),
            direct_kwh=direct,
            self_kwh=direct + ch,
            export_kwh=float(gen.sum() - direct - ch),
            peak_kw=max(peaks),
            saved_kwh=saved if name != "A" else 0.0,
            shifted_kwh=moved if name != "A" else 0.0,
            avoided_kwh=float((a - imports).sum()),
            charge_kwh=ch,
            discharge_kwh=dis,
            loss_kwh=ch - dis - stored,
            inventory_kwh=stored,
            unserved_kwh=float(np.maximum(essential - load, 0).sum()),
            bill_inr=bill,
            capex_inr=capex,
            net_saving_inr=net,
            npv_inr=npv,
            payback_yr=capex / net if net > 0 else None,
            co2_t=float(imports.sum() * 0.000727),
        )
    start = (c.day - 1) * 24
    series = dict(
        baseline=a,
        managed=b,
        essential=essential,
        pv=solar,
        grid=grid,
        charge=charge,
        discharge=discharge,
        soc=soc,
        pack_c=temp,
    )
    return dict(
        source=(
            "Imported gross load • all protected" if c.meter else "Synthetic schedules"
        ),
        cases=cases,
        groups=parts,
        tasks=tasks,
        tariff=tariff,
        life=cost["battery_life_yr"],
        hourly={
            k: (v if full else v[start : start + 24]).tolist()
            for k, v in series.items()
        },
    )
