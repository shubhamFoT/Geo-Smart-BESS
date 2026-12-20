"""Balanced, constant-PQ radial AC study on a synthetic six-bus network."""
from datetime import date
from math import atan2, degrees, isfinite, sqrt

from pydantic import Field, model_validator

from src.finance_api import FleetSite, MODEL, WEATHER, Model, cached_fleet
from src.workload import checkpoint

BASE = 100.  # MVA. Voltage bases follow the ideal 66/33 kV ratio.
BUSES = ["Grid", "Substation", "Residential A", "Residential B", "Commercial", "Industry + EV"]
# Ordered by child bus. Impedances in pu on BASE, current limits expressed as MVA at 1 pu.
BRANCHES = [(0, complex(.009, .085)*BASE/63, 63.),
            (1, complex(.075, .13)*BASE/33**2, 50.),
            (2, complex(.09, .15)*BASE/33**2, 24.),
            (1, complex(.12, .18)*BASE/33**2, 8.),
            (4, complex(.1, .14)*BASE/33**2, 5.)]


class Network(Model):
    fleet: FleetSite = FleetSite()
    fixed_population: bool = False
    day: str = Field("2025-06-17", pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_hour: int = Field(0, ge=0, le=23)
    hours: int = Field(24, ge=1, le=72)
    low_pu: float = Field(.95, ge=.8, lt=1)
    high_pu: float = Field(1.05, gt=1, le=1.2)
    commercial_kw: float = Field(1500., ge=0, le=5000)
    industry_kw: float = Field(2300., ge=0, le=10000)
    ev_kw: float = Field(700., ge=0, le=5000)

    @model_validator(mode="after")
    def check_window(self):
        day = date.fromisoformat(self.day)
        if day.year != self.fleet.year or self.offset()+self.hours > date(day.year, 12, 31).timetuple().tm_yday*24:
            raise ValueError("Window must lie inside the selected weather year")
        return self

    def offset(self):
        return (date.fromisoformat(self.day).timetuple().tm_yday-1)*24+self.start_hour


def solve(loads, branches=BRANCHES, limit=80):
    """Backward current accumulation, forward voltage update. Positive load consumes MW+jMVAr."""
    if len(loads) != len(branches):
        raise ValueError("One PQ injection per non-slack bus required")
    v = [1+0j]*(len(loads)+1)
    for iteration in range(1, limit+1):
        if min(map(abs, v)) < .2:
            break
        current = [0j]+[(s/BASE/voltage).conjugate() for s, voltage in zip(loads, v[1:])]
        for i in range(len(branches), 0, -1):
            current[branches[i-1][0]] += current[i]
        updated = [1+0j]
        for i, (parent, z, _) in enumerate(branches, 1):
            updated.append(updated[parent]-z*current[i])
        delta = max(abs(a-b) for a, b in zip(v, updated))
        v = updated
        if delta < 1e-11:
            break
    else:
        return {"converged": False, "reason": "Iteration limit"}
    if min(map(abs, v)) < .2 or not isfinite(delta) or delta >= 1e-11:
        return {"converged": False, "reason": "Low voltage or divergence"}
    flows, losses = [], 0j
    for i, (parent, z, rating) in enumerate(branches, 1):
        sending = v[parent]*current[i].conjugate()*BASE
        loss = abs(current[i])**2*z*BASE
        losses += loss
        flows.append(dict(mw=sending.real, mvar=sending.imag, loss_mw=loss.real,
                          loading_pct=100*abs(current[i])*BASE/rating))
    grid = current[0].conjugate()*BASE
    residual = abs(grid-sum(loads)-losses)
    if residual > 1e-6:
        return {"converged": False, "reason": "Complex power mismatch"}
    return dict(converged=True, iterations=iteration, voltage_pu=list(map(abs, v)),
                angle_deg=[degrees(atan2(z.imag, z.real)) for z in v], flows=flows,
                grid_mw=grid.real, grid_mvar=grid.imag, reverse=grid.real < 0,
                loss_mw=losses.real, loss_mvar=losses.imag, residual_mva=residual)


def snapshot(req, load_kw, residential_kw, hour):
    def pq(active, pf):
        return active*complex(1, sqrt(1/pf**2-1))/1000

    res = complex(residential_kw/1000, pq(load_kw, .97).imag)
    commercial = pq(req.commercial_kw*(1 if 8 <= hour < 20 else .25), .95)
    industry = pq(req.industry_kw, .94)
    ev = pq(req.ev_kw if 18 <= hour < 23 else 0., .99)
    loads = [0j, .6*res, .4*res, commercial, industry+ev]
    out = solve(loads)
    out.update(residential_kw=residential_kw, demand_mw=sum(loads).real, demand_mvar=sum(loads).imag)
    if out["converged"]:
        out["voltage_violations"] = [i for i, v in enumerate(out["voltage_pu"])
                                     if not req.low_pu <= v <= req.high_pu]
        out["overloads"] = [i for i, f in enumerate(out["flows"], 1) if f["loading_pct"] > 100]
    return out


def distribution(req):
    cfg = req.fleet
    fleet = cached_fleet(cfg, req.fixed_population)
    checkpoint("Solving balanced AC network")
    base = fleet.baseline
    scenarios = dict(grid=base["load_kw"], solar=base["feeder_kw"],
                     **{k: v["feeder_kw"] for k, v in fleet.runs.items()})
    rows = []
    for i in range(req.offset(), req.offset()+req.hours):
        ts = fleet.index[i]
        rows.append(dict(time=str(ts), scenarios={
            k: snapshot(req, float(base["load_kw"][i]), float(series[i]), ts.hour)
            for k, series in scenarios.items()}))
    return dict(inputs=req.model_dump(), basis="Synthetic balanced 66/33 kV radial • constant PQ • hourly IST",
                boundary=fleet.closure, model=MODEL, weather=WEATHER[cfg.city], buses=BUSES,
                branches=[dict(parent=p, child=i, r_pu=z.real, x_pu=z.imag, rating_mva=rating)
                          for i, (p, z, rating) in enumerate(BRANCHES, 1)], rows=rows)
