"""V4.2. Daily constrained discharge LP and causal correction, quantities in MW and MWh."""
from copy import copy
from functools import lru_cache
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator
from scipy.optimize import linprog

from src.finance_api import Commercial, Model, Payments, Terms, twin
from src.grid_limits import Limits, envelope
from src.predictive import forecast
from src.twin_api import load_weather
from src.vpp_services import _periodic

Weight = Annotated[float, Field(ge=0, le=100)]


class Weights(Model):
    service: Weight = 35
    peak: Weight = 30
    customer: Weight = 20
    wear: Weight = 5
    rebound: Weight = 10

    def normalized(self):
        w = np.array(list(self.model_dump().values()), dtype=float)
        if w.sum() < 1e-6:
            raise ValueError("Choose at least one positive priority")
        return w/w.sum()


class Multi(Commercial):
    terms: Payments = Payments(energy_inr_kwh=1.6)
    weights: Weights = Weights()
    limits: Limits = Limits()
    forecast: Literal["perfect", "demand", "solar", "combined"] = "combined"
    forecast_seed: int = Field(23, ge=0, le=2147483647)
    error_scale: float = Field(1., ge=0, le=3)
    reliability: float = Field(.95, ge=.5, le=1)
    inspect_day: int = Field(168, ge=1, le=366)
    max_iterations: int = Field(200, ge=50, le=500)

    @model_validator(mode="after")
    def validate_study(self):
        self.weights.normalized()
        Terms(**self.terms.model_dump())
        s, e = self.fleet, self.event
        if self.inspect_day == 366 and s.year != 2024:
            raise ValueError("Day 366 requires leap year 2024")
        if min(s.monthly_kwh, s.batt_kwh) < .01 or (0 < e.availability < 1e-6):
            raise ValueError("Use at least 0.01 kWh load and capacity and zero or >= 1e-6 availability")
        if not s.coordinated_start <= e.start < e.end <= s.dispatch_end:
            raise ValueError("Place the entire call inside the coordinated window")
        if s.battery_households and s.initial_soc_pct < s.reserve_pct:
            raise ValueError("Initial SOC must cover the household reserve")
        return self


def inputs(fleet, req):
    """Forecast streams use distinct draws and a fixed first-day initialization."""
    s = req.fleet
    demand = req.forecast in ("demand", "combined")
    solar = req.forecast in ("solar", "combined")
    rng = np.random.default_rng(req.forecast_seed)
    load = forecast(fleet.baseline["load_kw"], demand, s.households*s.monthly_kwh/730,
                    .08*req.error_scale, rng)
    pv = forecast(fleet.baseline["pv_kw"], solar, 0, .15*req.error_scale, rng)
    run = fleet.legacy["independent"]
    offset = forecast(run["discharge_kw"]-run["charge_kw"], demand or solar, 0, 0, rng)
    own = np.maximum(0., load*s.battery_households/s.households -
                     pv*s.battery_households/max(1, s.solar_households))
    return tuple(x/1000 for x in (load, load-pv, offset, own))


@lru_cache(maxsize=24)
def matrix(n):
    # Discharge, unmet target, export proxy, rebound, ramp and peak.
    d, u, x, b, r = np.split(np.eye(5*n+1)[:-1], 5)
    peak = np.eye(5*n+1)[-1]
    diff = np.diff(d, axis=0)
    return np.vstack([d.sum(axis=0), -d-u, d-x, -d-b, -d-peak,
                      -diff-r[1:], diff-r[1:]])


def dispatch_lp(req, net, offset, own, lo, hi, energy, power):
    """Prefer network limits to economic objectives. Diagnose unavoidable relaxations."""
    n = len(net)
    s, e = req.fleet, req.event
    hour = np.arange(n)+s.coordinated_start
    call = (hour >= e.start) & (hour < e.end)
    award = min(e.contracted_kw, e.cap_kw if e.cap_kw is not None else e.contracted_kw)
    target = award/1000/e.availability if e.availability >= 1e-6 else 0.
    # No future battery charge is banked. Do not discharge into feeder export.
    upper = np.minimum(power, np.maximum(0., net-np.maximum(lo, 0.)))
    minimum = np.maximum(net-hi, 0.)
    lower = np.minimum(upper, minimum)
    if lower.sum() > energy:
        lower *= energy/lower.sum()
    relaxed = np.maximum(minimum-lower, 0.)+np.maximum(lo-net, 0.)
    due = np.where(call & (target > 0), np.maximum(0., offset+target), 0.)
    rhs = np.r_[energy, -due, own, -offset, -net, -np.diff(net), np.diff(net)]
    bounds = list(zip(lower, upper))+[(0, None)]*(4*n+1)
    tariff = twin.TARIFFS["residential"][s.city]
    base = tariff["base_import_inr_kwh"]
    buy = np.full(n, base, dtype=float)
    sell = tariff["export_net_billing_inr_kwh"]
    if req.policy == "tod_only":
        sell = base*(1-tariff["tod_solar_discount"])
        buy[np.isin(hour, tariff["solar_hours"])] = sell
        buy[np.isin(hour, tariff["peak_hours"])] = base*(1+tariff["tod_peak_surcharge"])
    elif req.policy == "net_metering":
        sell = base
    service, peak, customer, wear, rebound = req.weights.normalized()
    # Fixed scales independent of realized future demand and temperature.
    capacity = s.battery_households*s.batt_kwh/1000
    reference = max(s.monthly_kwh*s.households/730000, .001)
    cost = base*capacity
    incentive = req.terms.share*req.terms.energy_inr_kwh
    short = service/max(target*call.sum(), .001) if target else 0.
    money = (customer*incentive+service*e.penalty_inr_kwh)*e.availability/cost
    objective = np.r_[wear/capacity-customer*buy/cost,
                      call*(short+money), customer*np.maximum(0., buy-sell)/cost,
                      np.full(n, rebound/capacity), np.full(n, rebound/(n*reference)),
                      peak/reference]
    result = linprog(objective, A_ub=matrix(n), b_ub=rhs, bounds=bounds, method="highs",
                     options={"maxiter": req.max_iterations})
    if not result.success:
        raise ArithmeticError(f"Daily LP failed (HiGHS {result.status}). Check limits or iteration budget.")
    plan = result.x[:n]
    if (plan.sum() > energy+1e-6 or np.any(plan < lower-1e-6) or np.any(plan > upper+1e-6)):
        raise ArithmeticError("Unacceptable LP residual")
    return np.maximum(0., plan), float(relaxed.sum()), result.nit


def simulate(fleet, req):
    f = copy(fleet)
    f.legacy, f.runs, f.closure = fleet.legacy.copy(), fleet.runs.copy(), fleet.closure.copy()
    s, e = req.fleet, req.event
    gross, net, offset, own = inputs(fleet, req)
    hour = fleet.index.hour.to_numpy()
    lo, hi, impossible = envelope(gross, hour, req.limits)
    real_lo, real_hi, _ = envelope(fleet.baseline["load_kw"]/1000, hour, req.limits)
    independent = fleet.legacy["independent"]["feeder_kw"]
    award = min(e.contracted_kw, e.cap_kw if e.cap_kw is not None else e.contracted_kw)
    target = award/e.availability if e.availability >= 1e-6 else 0.
    planned = np.zeros(len(hour))
    commanded = planned.copy()
    cache = {}
    diagnostics = {}
    n = s.dispatch_end-s.coordinated_start

    def daily(t, energy, power):
        key = t, energy, power
        if key not in cache:
            batch = [x[t:t+n] for x in (net, offset, own, lo, hi)]
            cache[key] = dispatch_lp(req, *batch, energy/1000, power/1000)
        d, gap, nit = cache[key]
        diagnostics[t] = gap, nit
        planned[t:t+n] = d*1000
        return planned[t:t+n]

    priorities = req.weights.normalized()
    strength = min(1., priorities[0]*3)
    # Protect behind-the-meter value when customer cost is the majority priority.
    local_value = sum(np.maximum(g["load"]-g["pv"], 0.)*g["count"] for g in fleet.groups)

    def correct(t, scheduled, possible, observed, remaining):
        # Only the current autonomous counterfactual and realized network are observed here.
        d = scheduled
        if priorities[1] > .5:
            d = max(0., observed-max(0., net[t]*1000-scheduled))
        if priorities[2] > .5:
            d = min(d, local_value[t])
        if req.weights.service and target and hour[t] < e.end:
            # Reserve energy for later calls using only forecasts. In the event, split
            # a scarce inventory across the remaining called hours before clipping.
            future = slice(t+max(1, e.start-hour[t]), t+e.end-hour[t])
            reserve = np.maximum(0., offset[future]*1000+target).sum()
            if e.start <= hour[t]:
                d += strength*max(0., observed-independent[t]+target-d)
                reserve = min(reserve, remaining*(e.end-hour[t]-1)/(e.end-hour[t]))
            d = min(d, max(0., remaining-strength*reserve))
        high = min(possible, max(0., observed-max(0., real_lo[t]*1000)))
        commanded[t] = min(high, max(0., d, observed-real_hi[t]*1000))
        return commanded[t]

    key = "coordinated"
    f.legacy[key], f.runs[key], f.closure[key] = _periodic(
        load_weather(s.city, s.year), f.cfg, f.population, key, plan=daily, correction=correct)
    run = f.runs[key]
    actual = run["discharge_kw"]
    change = abs(actual-planned)
    active = (hour >= s.coordinated_start) & (hour < s.dispatch_end)
    forecast_delivery = np.clip((planned-1000*offset)*e.availability, 0., award)
    mask = (hour >= e.start) & (hour < e.end)
    f.diagnostics = dict(status="optimal daily LPs", solver="SciPy HiGHS", days=len(diagnostics),
                         solves=len(cache), max_iterations=max(v[1] for v in diagnostics.values()),
                         relaxed_days=sum(v[0] > 1e-6 for v in diagnostics.values()),
                         relaxation_mwh=sum(v[0] for v in diagnostics.values()),
                         empty_envelope_hours=int((impossible & active).sum()),
                         corrected_hours=int((change > 1e-5).sum()),
                         absolute_revision_mwh=float(change.sum()/1000),
                         residual_kw=float(abs(actual-commanded).max()),
                         forecast_delivery_mwh=float(forecast_delivery[mask].sum()/1000),
                         net_mae_kw=float(abs(net*1000-fleet.baseline["feeder_kw"])[active].mean()))
    return f
