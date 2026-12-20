"""Daily service-aware LP with physical replay. No future observations in persistence mode."""
from copy import copy
from functools import lru_cache
from math import ceil
from typing import Literal

import numpy as np
from pydantic import Field, model_validator
from scipy.optimize import linprog

from src.distribution import Network, snapshot
from src.finance_api import (Commercial, MODEL, WEATHER, Cache, cached_fleet, Terms, Prices,
                             FinanceAssumptions, settle, Contract, Window, Service)
from src.twin_api import load_weather
from src.vpp_services import _periodic
from src.workload import checkpoint


class Strategy(Commercial):
    forecast: Literal["perfect", "demand", "solar", "combined"] = "combined"
    forecast_seed: int = Field(23, ge=0, le=2147483647)
    reliability: float = Field(.95, ge=.5, le=1)
    import_limit_kw: float | None = Field(None, gt=0, le=1e7)

    @model_validator(mode="after")
    def window(self):
        s, e = self.fleet, self.event
        if not (s.coordinated_start <= e.start < e.end <= s.dispatch_end):
            raise ValueError("Place the service call inside the coordinated dispatch window")
        if not s.battery_households or not e.contracted_kw:
            raise ValueError("Optimization requires participating storage and a positive call")
        return self


def forecast(series, imperfect, initial, sigma, rng):
    if not imperfect:
        return series.copy()
    # Previous local day, with no wrap-around or look-ahead normalization.
    lag = np.empty_like(series, dtype=float)
    lag[:24] = initial
    lag[24:] = series[:-24]
    return lag*np.clip(1+rng.normal(0, sigma, len(lag)), 0, 2)


def predictions(fleet, req, error_scale=1.):
    s = req.fleet
    demand = req.forecast in ("combined", "demand")
    solar = req.forecast in ("combined", "solar")
    rng = np.random.default_rng(req.forecast_seed)
    average = s.households*s.monthly_kwh/730
    load = forecast(fleet.baseline["load_kw"], demand, average, .08*error_scale, rng)
    pv = forecast(fleet.baseline["pv_kw"], solar, 0, .15*error_scale, rng)
    # Autonomous offset is a separate forecast. Use yesterday's realized
    # autonomous trace from a causal, fixed-initial-state replay.
    ind = fleet.legacy["independent"]
    effect = forecast(ind["discharge_kw"]-ind["charge_kw"], demand or solar, 0., 0., rng)
    return load-pv, effect


@lru_cache(maxsize=24)
def constraints(n):
    # Variables (MW) = discharge, shortfall, rebound, ramp, peak, import excess.
    discharge, short, rebound, ramp = np.split(np.eye(4*n+2)[:4*n], 4)
    peak, excess = np.eye(4*n+2)[-2:]
    diff = discharge[1:]-discharge[:-1]
    return np.vstack([discharge.sum(axis=0), -discharge-short, -discharge-rebound,
                      -discharge-peak, -discharge-excess,
                      -diff-ramp[1:], diff-ramp[1:]])


def optimize(net, offset, call, energy, power, limit):
    """Forecast-only LP. MW for scaling. A one-hour step makes sums MWh."""
    n = len(net)
    net, offset, call = net/1000, offset/1000, call/1000
    # Additional service needs autonomous discharge plus contracted relief.
    due = np.where(call > 0, np.maximum(0., offset+call), 0.)
    upper = np.minimum(np.maximum(0., net), power/1000)
    bounds = [(0., float(x)) for x in upper]+[(0., None)]*(3*n+2)
    rhs = np.r_[energy/1000, -due, -offset, -net, (limit or 1e10)/1000-net,
                -np.diff(net), np.diff(net)]
    # 0.08 wear minus 0.04 avoided energy per discharged kWh; service dominates.
    c = np.r_[np.full(n, .04), np.full(n, 100.), np.full(n, .4),
              np.full(n, .15), 1., 2.]
    solution = linprog(c, A_ub=constraints(n), b_ub=rhs, bounds=bounds, method="highs")
    if not solution.success:
        raise ArithmeticError("Service LP failed to converge")
    schedule = solution.x[:n]*1000
    if min(schedule) < -1e-5 or sum(schedule) > energy+1e-4 or max(schedule) > power+1e-4:
        raise ArithmeticError("Invalid aggregate schedule")
    return np.maximum(schedule, 0).tolist()


def replay(fleet, req, battery=None, *, error_scale=1.):
    f = copy(fleet)
    f.legacy, f.runs, f.closure = fleet.legacy.copy(), fleet.runs.copy(), fleet.closure.copy()
    cfg, event = f.cfg, req.event
    weather = load_weather(cfg.city, req.fleet.year)
    net, offset = predictions(fleet, req, error_scale)
    n = cfg.dispatch_end-cfg.coordinated_start
    hours = np.arange(cfg.coordinated_start, cfg.dispatch_end)
    contract = event.contracted_kw
    target = min(contract, event.cap_kw if event.cap_kw is not None else contract)
    call = np.where((hours >= event.start) & (hours < event.end),
                    target/event.availability if event.availability else 0., 0.)
    cache = {}
    starting = {}

    def plan(t, energy, power):
        starting[t] = energy
        key = (t, energy, power)
        if key not in cache:
            cache[key] = optimize(net[t:t+n], offset[t:t+n], call, energy, power, getattr(req, "import_limit_kw", None))
        return cache[key]

    mode = "coordinated"
    f.legacy[mode], f.runs[mode], f.closure[mode] = _periodic(
        weather, cfg, f.population, mode, plan=plan, battery=battery)
    f.opening = list(starting.values())
    f.forecast_mae_kw = float(np.mean(abs(net-f.baseline["feeder_kw"])[
        (f.index.hour >= cfg.coordinated_start) & (f.index.hour < cfg.dispatch_end)]))
    return f


def sizing(service, req):
    """Rate a fixed replay at different durations. Reliability requires every called hour."""
    e = req.event
    raw = service.hourly["service_kw" if e.exports else "import_reduction_kw"]
    capacity = np.maximum(0., raw.to_numpy()).reshape(-1, 24)*e.availability
    if e.cap_kw is not None:
        capacity = np.minimum(capacity, e.cap_kw)
    rows = []
    for hours in range(1, e.end-e.start+1):
        minima = capacity[:, e.start:e.start+hours].min(axis=1)
        kw = float(np.sort(minima)[len(minima)-ceil(req.reliability*len(minima))])
        rows.append(dict(hours=hours, reliable_kw=kw if kw > 1e-6 else None,
                         nonfirm_mean_kw=float(minima.mean()),
                         tested=[dict(kw=e.contracted_kw*f, fraction=float(
                             np.mean(minima+1e-7 >= e.contracted_kw*f))) for f in (.25, .5, .75, 1.)]))
    return rows


def settlement(fleet, req, *, details=False):
    e = req.event
    rule = Contract((Window(e.start, e.end),), **e.model_dump(exclude={"start", "end"}))
    s = Service(fleet, rule)
    a = FinanceAssumptions(**req.model_dump(include={"discount_rate", "horizon_yr", "tariff_escalation",
                                                   "maintenance_escalation", "replacement_cost_decline"}))
    prices = Prices(req.policy, 0., pack_mult=req.pack_mult, pack_subsidy=req.pack_subsidy,
                    battery_om_inr_yr=req.battery_om_inr_yr)
    ledger = settle(s, Terms(**req.terms.model_dump()), prices=prices, assumptions=a)
    causal = Service(fleet, rule, diagnostic=True)
    life = sum(row["life_yr"]*row["homes"] for row in ledger["cohorts"]
               if row["mode"] == "coordinated")/fleet.cfg.battery_households
    if details:
        return s, causal, ledger
    return dict(mean_life_yr=life, service=s.summary, comparison=fleet.comparison(), closure=fleet.closure,
                annual=ledger["annual"], npv=ledger["npv"], limits=ledger["limits"],
                initial_state_replay=causal.summary, ratings=sizing(causal, req) if isinstance(req, Strategy) else None)


plans = Cache(1)


def predictive(req):
    Terms(**req.terms.model_dump())
    s = req.fleet
    fleet = cached_fleet(s, req.fixed_population)
    key = (MODEL, WEATHER[s.city], s.model_dump_json(), req.fixed_population, req.forecast, req.forecast_seed,
           req.import_limit_kw, req.event.model_dump_json(exclude={"penalty_inr_kwh", "minimum_performance"}))
    checkpoint("Planning daily service")
    optimized = plans.get(key, lambda: replay(fleet, req))
    checkpoint("Validating peak snapshots and settling transfers")
    network = Network(fleet=s, day=f"{s.year}-01-01")
    checks = {}
    for name, f in [("original", fleet), ("optimized", optimized)]:
        feeder = f.runs["coordinated"]["feeder_kw"]
        # Compare the critical hour for each trajectory with coincident synthetic loads.
        i = int(np.argmax(feeder))
        checks[name] = dict(timestamp=str(f.index[i]), result=snapshot(
            network, float(f.baseline["load_kw"][i]), float(feeder[i]), f.index[i].hour))
    return dict(inputs=req.model_dump(), original=settlement(fleet, req), optimized=settlement(optimized, req),
                model=MODEL, weather=WEATHER[s.city], peak_screen=checks,
                opening_mean_kwh=float(np.mean(optimized.opening)), forecast_mae_kw=optimized.forecast_mae_kw,
                limitations="Daily aggregate forecast LP, thermal replay. Ratings use first-pass history only. "
                            "Cyclic accounts repeat one year. Network screening is post-dispatch, not a constraint.")
