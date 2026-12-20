"""Simulated hourly feeder flexibility relative to autonomous storage dispatch."""
from dataclasses import dataclass, replace
from datetime import date
from time import perf_counter
import math

import numpy as np
import pandas as pd

from src.twin_api import load_weather
from src.vpp_engine import VPPConfig, allocate, build_population, simulate_dispatch, summarize, twin


def fixed_population(weather, cfg):
    """Nested adoption within each persistent load cohort, independent of group sizes."""
    all_solar = replace(cfg, solar_households=cfg.households, battery_households=cfg.households)
    templates = build_population(weather, all_solar)
    solar = allocate(cfg.solar_households, cfg.cohorts)
    batteries = allocate(cfg.battery_households, cfg.cohorts)
    groups = []
    for i, g in enumerate(templates):
        for kind, count in (("battery", batteries[i]), ("solar", solar[i]-batteries[i]),
                            ("plain", g["count"]-solar[i])):
            if count:
                groups.append(dict(kind=kind, count=count, load=g["load"],
                                   pv=g["pv"] if kind != "plain" else np.zeros(len(weather))))
    return groups


def _periodic(weather, cfg, population, mode, **options):
    state = None
    for passes in range(1, 41):
        r = simulate_dispatch(weather, cfg, population, mode, audit=True, initial_state=state, **options)
        if passes == 1:
            first = r
        if not cfg.battery_households:
            return first, r, dict(passes=1, residual_kwh=0., residual_c=0.)
        state = tuple(r["cohorts"][k][-1] for k in ("soc", "temperature"))
        energy, temp = (float(np.max(abs(a-b))) for a, b in zip(state, r["initial_state"]))
        if energy <= 1e-7 and temp <= 1e-6:
            return first, r, dict(passes=passes, residual_kwh=energy, residual_c=temp)
    raise ArithmeticError(f"{mode} failed annual cohort state closure")


class Fleet:
    """One matched archived year. First-pass runs are for boundary diagnostics only."""
    def __init__(self, cfg=None, year=2025, *, fixed=False):
        start = perf_counter()
        self.cfg = cfg = replace(cfg or VPPConfig())
        cfg.validate()
        self.fixed = fixed
        weather = load_weather(cfg.city, year)
        self.index = pd.DatetimeIndex(weather.timestamp)
        pop = (fixed_population if fixed else build_population)(weather, cfg)
        self.population = pop
        self.groups = [g for g in pop if g["kind"] == "battery"]
        self.baseline = simulate_dispatch(weather, cfg, pop, "baseline")
        self.legacy, self.runs, self.closure = {}, {}, {}
        for mode in ("independent", "coordinated"):
            first, run, closure = _periodic(weather, cfg, pop, mode)
            self.legacy[mode], self.runs[mode], self.closure[mode] = first, run, closure
            for key in ("load_kw", "pv_kw"):
                if not np.array_equal(run[key], self.baseline[key]):
                    raise ArithmeticError("Unmatched population")
        self.seconds = perf_counter()-start

    def comparison(self):
        peak = self.baseline["feeder_kw"].max()
        return {k: summarize(v, peak) for k, v in dict(baseline=self.baseline, **self.runs).items()}


@dataclass(frozen=True)
class Window:
    start: int
    end: int
    dates: tuple = ()  # ISO dates, empty means recurring
    weekdays: tuple = tuple(range(7))

    def mask(self, index):
        if not 0 <= self.start < self.end <= 24 or any(d not in range(7) for d in self.weekdays):
            raise ValueError("Use local same-day windows [start,end), Monday=0")
        days = index.day_of_week.isin(self.weekdays)
        if self.dates:
            days &= np.isin(index.date, [date.fromisoformat(d) for d in self.dates])
        return days & (index.hour >= self.start) & (index.hour < self.end)


@dataclass(frozen=True)
class Contract:
    windows: tuple = ()
    contracted_kw: float = 0.
    cap_kw: float | None = None
    availability: float = 1.
    minimum_performance: float = 0.
    exports: bool = False
    penalty_inr_kwh: float = 0.

    def __post_init__(self):
        for v in (self.contracted_kw, self.cap_kw if self.cap_kw is not None else 0.,
                  self.penalty_inr_kwh):
            if not math.isfinite(v) or v < 0:
                raise ValueError("Invalid contract quantity")
        if not 0 <= self.availability <= 1 or not 0 <= self.minimum_performance <= 1:
            raise ValueError("Contract fractions must be in [0,1]")


def _metrics(feeder, mask):
    ramp = np.abs(np.diff(feeder, prepend=feeder[0]))
    return dict(peak_kw=float(np.max(feeder[mask], initial=0.)),
                ramp_kw_h=float(np.max(ramp[mask], initial=0.)))


class Service:
    """Settle a union of event hours. Contiguous hours within a day form one event."""
    def __init__(self, fleet, contract=Contract(), *, diagnostic=False):
        self.fleet, self.contract, self.diagnostic = fleet, contract, diagnostic
        idx = fleet.index
        runs = fleet.legacy if diagnostic else fleet.runs
        i, c = runs["independent"], runs["coordinated"]
        a, b = i["feeder_kw"], c["feeder_kw"]
        signed = a-b
        imports = np.maximum(a, 0)-np.maximum(b, 0)
        exports = np.maximum(-b, 0)-np.maximum(-a, 0)
        discharge = c["discharge_kw"]-i["discharge_kw"]
        charging = i["charge_kw"]-c["charge_kw"]
        if not (np.allclose(signed, imports+exports, atol=1e-7) and
                np.allclose(signed, discharge+charging, atol=1e-7)):
            raise ArithmeticError("Unreconciled service")
        mask = np.zeros(len(idx), dtype=bool)
        for w in contract.windows:
            mask |= w.mask(idx)
        power = contract.contracted_kw
        upper = power if contract.cap_kw is None else min(power, contract.cap_kw)
        delivered = np.maximum(signed if contract.exports else imports, 0.)
        # Instantaneous upper bound with the actual coordinated charging decision held fixed.
        available = np.maximum(signed+c["available_kw"]-c["discharge_kw"], 0.)
        if not contract.exports:
            available = np.minimum(available, np.maximum(a, 0.))
        available *= contract.availability
        offered = np.minimum(delivered*contract.availability, upper)*mask
        eligible = np.zeros(len(idx))
        self.events = []
        hours = np.flatnonzero(mask)
        splits = np.flatnonzero((np.diff(hours) > 1) | (idx.hour[hours[1:]] == 0))+1
        for h in np.split(hours, splits):
            if not len(h):
                continue
            due, actual = power*len(h), float(offered[h].sum())
            performance = actual/due if due else None
            passed = bool(due and actual > 1e-8 and performance+1e-12 >= contract.minimum_performance)
            if passed:
                eligible[h] = offered[h]
            self.events.append(dict(start=str(idx[h[0]]), hours=len(h), contracted_kwh=due,
                                    available_mean_kw=float(available[h].mean()),
                                    gross_kwh=float(np.maximum(signed[h], 0).sum()),
                                    signed_kwh=float(signed[h].sum()), delivered_kwh=actual,
                                    shortfall_kwh=max(0., due-actual), performance=performance,
                                    compliant=passed, eligible_kwh=float(eligible[h].sum())))
        self.hourly = pd.DataFrame(dict(service_kw=signed, import_reduction_kw=imports,
            extra_export_kw=exports, extra_discharge_kw=discharge, reduced_charge_kw=charging,
            event=mask, available_kw=available, delivered_kw=offered, eligible_kw=eligible), index=idx)
        outside = ~mask
        self.daily = self.hourly[["service_kw", "eligible_kw"]].resample("D").sum().rename(
            columns={"service_kw":"signed_kwh", "eligible_kw":"eligible_kwh"})
        self.daily["positive_kwh"] = self.hourly.service_kw.clip(lower=0).resample("D").sum()
        self.daily["negative_kwh"] = self.daily.signed_kwh-self.daily.positive_kwh
        # Monthly availability is the mean capped headroom over called hours, once per month.
        monthly = self.hourly.loc[mask, "available_kw"].clip(upper=upper).groupby(idx.month[mask]).mean()
        self.summary = dict(
            positive_kwh=float(np.maximum(signed, 0).sum()), negative_kwh=float(np.minimum(signed, 0).sum()),
            signed_kwh=float(signed.sum()), event_signed_kwh=float(signed[mask].sum()),
            event_positive_kwh=float(np.maximum(signed[mask], 0).sum()),
            additional_discharge_kwh=float(np.maximum(discharge, 0).sum()),
            reduced_charging_kwh=float(np.maximum(charging, 0).sum()),
            additional_export_kwh=float(np.maximum(exports, 0).sum()),
            outside_extra_export_kwh=float(np.maximum(exports[outside], 0).sum()),
            outside_extra_import_kwh=float(np.maximum(-imports[outside], 0).sum()),
            outside_reduced_import_kwh=float(np.maximum(imports[outside], 0).sum()),
            rebound_peak_kw=float(np.max(-imports[outside], initial=0.)),
            eligible_kwh=float(eligible.sum()), delivered_kwh=float(offered.sum()),
            requested_kwh=float(power*mask.sum()),
            performance=float(offered.sum()/(power*mask.sum())) if power and mask.any() else None,
            full_delivery_events=sum(e["shortfall_kwh"] < 1e-7 and e["contracted_kwh"] > 0 for e in self.events),
            shortfall_kwh=sum(e["shortfall_kwh"] for e in self.events),
            available_kw_months=float(monthly.sum()), event_count=len(self.events),
            passed=sum(e["compliant"] for e in self.events),
            timing={mode: dict(event=_metrics(r["feeder_kw"], mask),
                               outside=_metrics(r["feeder_kw"], outside),
                               reserve_floor_unit_hours=float(r["reserve_limited_units"].sum()),
                               thermal_limit_unit_hours=float(r["thermal_limited_units"].sum()),
                               cold_lock_unit_hours=float(r["cold_locked_units"].sum()))
                    for mode, r in runs.items()})
