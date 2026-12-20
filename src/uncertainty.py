"""Deterministic stress envelopes. No probabilistic interpretation."""
from copy import copy
import math

import numpy as np
from pydantic import Field, model_validator

from src.finance_api import Commercial, Terms, cached_fleet, MODEL, WEATHER
from src.predictive import settlement
from src.twin_api import twin, load_weather
from src.vpp_services import _periodic
from src.workload import checkpoint


class Stress(Commercial):
    severity: float = Field(1., gt=0., le=1.)

    @model_validator(mode="after")
    def storage(self):
        if not self.fleet.battery_households:
            raise ValueError("Stress analysis needs battery households")
        return self


def vary(fleet, year, scale):
    """Positive scale is harsher. Freeze demand, PV, nameplate kWh and prices."""
    f = copy(fleet)
    f.runs, f.legacy, f.closure = {}, {}, {}
    s = fleet.cfg
    b = f.battery = twin.CATALOG["batteries"][s.battery_key].copy()
    for name, change in {"rth_k_per_w": .2, "rint_ohm": .2, "calendar_fade_per_yr": .25,
                         "rated_cycles": -.2, "dod": -.06}.items():
        b[name] *= 1+scale*change
    b["rte"] -= .03*scale
    weather = load_weather(s.city, year)
    weather = weather.assign(temp_air=weather.temp_air+scale*2)
    for mode in ("independent", "coordinated"):
        f.legacy[mode], f.runs[mode], f.closure[mode] = _periodic(
            weather, s, fleet.population, mode, battery=b)
    return f


def scenario(fleet, req, scale):
    f = vary(fleet, req.fleet.year, scale) if scale else fleet
    r = settlement(f, req)
    b = getattr(f, "battery", twin.CATALOG["batteries"][f.cfg.battery_key])
    tr = f.runs["coordinated"]["cohorts"]
    module_kw = np.maximum(tr["charge"], tr["discharge"])/(f.cfg.batt_kwh/twin.MODULE_KWH)/math.sqrt(b["rte"])
    heat = (1000*module_kw/b["v_nom"])**2*b["rint_ohm"]
    return dict(scale=scale, battery_ambient_delta_c=2*scale,
                parameters={k: b[k] for k in ("rth_k_per_w", "rint_ohm", "calendar_fade_per_yr",
                                              "rated_cycles", "dod", "rte")},
                max_heat_w_per_module=float(heat.max()), peak_c=float(tr["temperature"].max()),
                life_yr=r["mean_life_yr"], eligible_kwh=r["service"]["eligible_kwh"],
                available_kw_months=r["service"]["available_kw_months"],
                delivered_fraction=r["service"]["performance"], npv=r["npv"], closure=f.closure)


def uncertainty(req):
    Terms(**req.terms.model_dump())
    fleet = cached_fleet(req.fleet, req.fixed_population)
    cases = {}
    for name, scale in [("nominal", 0.), ("milder", -req.severity), ("harsher", req.severity)]:
        checkpoint("Evaluating "+name+" pack assumptions")
        cases[name] = scenario(fleet, req, scale)
    return dict(inputs=req.model_dump(), model=MODEL, weather=WEATHER[req.fleet.city],
                cases=cases, basis="Hypothetical joint stress scenarios with original peak shaving. "
                "Loads and PV held fixed. No fitted distributions, confidence bounds or hardware validation.")
