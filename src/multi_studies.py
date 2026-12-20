"""Matched full-year comparisons, sampled frontier and retrospective contract trials."""
from typing import Annotated

import numpy as np
from pydantic import Field, model_validator

from src.finance_api import Cache, MODEL, WEATHER, cached_fleet
from src.grid_limits import verify
from src.multi_dispatch import Multi, Weights, simulate
from src.predictive import plans, replay, settlement
from src.vpp_services import Contract, Service, Window
from src.workload import checkpoint

PRESETS = {
    "balanced": Weights(),
    "delivery": Weights(service=90, peak=4, customer=3, wear=1, rebound=2),
    "peak": Weights(service=4, peak=88, customer=3, wear=2, rebound=3),
    "customer": Weights(service=3, peak=4, customer=85, wear=3, rebound=5),
    "longevity": Weights(service=5, peak=3, customer=5, wear=85, rebound=2),
}
summaries = Cache(18, 300)
screens = Cache(2, 300)


class Trials(Multi):
    capacities_kw: list[Annotated[float, Field(gt=0, le=1e6)]] = Field(
        default_factory=lambda: [1000., 3000.], min_length=2, max_length=3)

    @model_validator(mode="after")
    def candidates(self):
        if not self.fleet.battery_households or self.forecast != "combined":
            raise ValueError("Sizing requires storage and combined lagged forecasts")
        if len(set(self.capacities_kw)) != len(self.capacities_kw):
            raise ValueError("Use different positive candidate capacities")
        return self


def metadata(req):
    return dict(inputs=req.model_dump(), model=MODEL, weather=WEATHER[req.fleet.city],
                basis="Hourly Open-Meteo archive in IST, synthetic residential cohorts. "
                      "Daily forecast LP, local PV charging and corrected thermal replay. "
                      "Linear network bounds then annual balanced synthetic AC checks. "
                      "No field calibration, firm capacity guarantee or approved payments.")


def reliability(service):
    s = service.summary
    amounts = np.array([e["delivered_kwh"] for e in service.events])
    loss = np.array([e["shortfall_kwh"] for e in service.events])
    power = service.contract.contracted_kw
    full = (loss < 1e-7) & (power > 0)
    hourly = service.hourly
    months = hourly.index[hourly.event].normalize().unique().month.to_numpy()
    quarters = []
    for i in range(4):
        mask = (months-1)//3 == i
        quarters.append(dict(events=int(mask.sum()), full=int(full[mask].sum()),
                             fraction=float(full[mask].mean()) if mask.any() and power else None))
    return dict(requested_mwh=s["requested_kwh"]/1000, eligible_mwh=s["eligible_kwh"]/1000,
                delivered_mwh=s["delivered_kwh"]/1000, energy_fraction=s["performance"],
                events=len(full), full=int(full.sum()), full_fraction=float(full.mean()) if power else None,
                minimum_hour_kw=float(hourly.delivered_kw[hourly.event].min()),
                minimum_event_kwh=float(amounts.min()), shortfall_mwh=float(loss.sum()/1000),
                mean_shortfall_kwh=float(loss.mean()), p95_shortfall_kwh=float(np.percentile(loss, 95)),
                worst_shortfall_kwh=float(loss.max()), quarters=quarters)


def operational(f, mode, req):
    r = f.baseline if mode == "baseline" else f.runs[mode]
    idx = slice(24*(req.inspect_day-1), 24*req.inspect_day)
    storage = mode != "baseline" and f.cfg.battery_households > 0
    return dict(peak_mw=float(max(0., r["feeder_kw"].max())/1000),
                ramp_mw_h=float(abs(np.diff(r["feeder_kw"])).max()/1000),
                throughput_mwh=float((r["charge_kw"]+r["discharge_kw"]).sum()/1000),
                peak_c=float(r["peak_pack_temp_c"].max()) if storage else None,
                day=str(f.index[idx.start].date()), feeder_mw=(r["feeder_kw"][idx]/1000).tolist(),
                soc_pct=r["soc_pct"][idx].tolist() if storage else None,
                pack_c=r["peak_pack_temp_c"][idx].tolist() if storage else None,
                ac=verify(f, r, req.limits))


def evaluate(f, req, kind):
    checkpoint("Comparing "+kind)
    s = req.fleet
    identity = MODEL, WEATHER[s.city], s.model_dump_json(), req.fixed_population
    key = (identity, req.forecast, req.forecast_seed, req.error_scale,
           req.event.model_dump_json(exclude={"minimum_performance"}))
    if kind == "predictive":
        f = plans.get(("v42_reference", key), lambda: replay(f, req, error_scale=req.error_scale))
    elif kind == "multi":
        terms = req.terms
        physical = ("multi", key, req.limits.model_dump_json(), req.weights.model_dump_json(),
                    req.max_iterations, req.policy, terms.share, terms.energy_inr_kwh)
        f = plans.get(physical, lambda: simulate(f, req))

    service, first, book = settlement(f, req, details=True)
    out = operational(f, "coordinated", req)
    for mode in ("coordinated", "independent"):
        rows = [c for c in book["cohorts"] if c["mode"] == mode]
        out[mode] = {field: sum(c[field]*c["homes"] for c in rows)/s.battery_households
                     for field in ("life_yr", "usable_cycles", "bill_inr")}
    out.update(service=reliability(service), initialized=reliability(first),
               initialized_ac=verify(f, f.legacy["coordinated"], req.limits),
               annual=book["annual"], npv=book["npv"], limits=book["limits"], closure=f.closure,
               agreement_at_terms=all(book["npv"][k] >= -1e-5 for k in ("households","aggregator","utility")),
               rebound_mwh=service.summary["negative_kwh"]/-1000,
               thermal_unit_hours=service.summary["timing"]["coordinated"]["thermal_limit_unit_hours"],
               solver=getattr(f, "diagnostics", None))
    return out


def cached(req, kind="multi"):
    key = MODEL, WEATHER[req.fleet.city], kind, req.model_dump_json()
    return summaries.get(key, lambda: evaluate(cached_fleet(req.fleet, req.fixed_population), req, kind))


def comparison(req):
    f = cached_fleet(req.fleet, req.fixed_population)
    refs = {name: operational(f, name, req) for name in ("baseline", "independent")}
    if not req.fleet.battery_households:
        return dict(**metadata(req), references=refs, strategies={}, status="no_participants")
    rows = {k: cached(req, k) for k in ("original", "predictive", "multi")}
    return dict(**metadata(req), references=refs, strategies=rows, status="evaluated")


def dominates(a, b):
    """Minimization, weak improvement in every objective and strict in at least one."""
    return all(x <= y for x, y in zip(a, b, strict=True)) and any(x < y for x, y in zip(a, b))


def objectives(row):
    return [-row["service"]["eligible_mwh"], row["service"]["shortfall_mwh"],
            row["peak_mw"], -row["npv"]["households"], row["throughput_mwh"],
            row["rebound_mwh"], row["ramp_mw_h"], row["ac"]["losses_mwh"]]


def frontier(req):
    if not req.fleet.battery_households:
        return dict(**metadata(req), points={}, nondominated=[], status="no_participants")
    points = {}
    for name, w in dict(PRESETS, selected=req.weights).items():
        checkpoint("Sampled priorities · "+name)
        r = cached(req.model_copy(update={"weights": w}))
        points[name] = dict(r, weights=w.model_dump())
    valid = {k: objectives(v) for k, v in points.items() if v["ac"]["feasible"]}
    keep = [k for k, v in valid.items() if not any(dominates(a, v) for a in valid.values())]
    return dict(**metadata(req), points=points, nondominated=keep,
                status="sampled" if keep else "no_ac_feasible_sample")


def trial(req, year, kw):
    """Fresh optimization for this commitment. Score fixed initial SOC, never periodic carry-in."""
    checkpoint(f"Contract replay · {year} · {kw:g} kW")
    s = req.fleet.model_copy(update={"year": year})
    e = req.event.model_copy(update={"contracted_kw": kw})
    case = req.model_copy(update={"fleet": s, "event": e})
    f = simulate(cached_fleet(s, req.fixed_population), case)
    contract = Contract((Window(e.start, e.end),), **e.model_dump(exclude={"start", "end"}))
    service = Service(f, contract, diagnostic=True)
    stats = reliability(service)
    ac = verify(f, f.legacy["coordinated"], req.limits)
    return dict(year=year, kw=kw, hours=e.end-e.start, **stats, ac=ac,
                thermal_unit_hours=service.summary["timing"]["coordinated"]["thermal_limit_unit_hours"],
                passes=ac["feasible"] and stats["full_fraction"] >= req.reliability)


def contracts(req):
    return screens.get((MODEL, WEATHER[req.fleet.city], req.model_dump_json()), lambda: _contracts(req))


def _contracts(req):
    cases = sorted(req.capacities_kw)
    dev = [trial(req, year, kw) for year in (2024, 2025) for kw in cases]
    passing = [kw for kw in cases if all(x["passes"] for x in dev if x["kw"] == kw)]
    selected = max(passing, default=None)
    # With no passing commitment, report the smallest as a diagnostic only.
    check = trial(req, 2023, selected or cases[0])
    return dict(**metadata(req), development=dev, selected_kw=selected, held_out=check,
                supported_kw=selected if check["passes"] else None,
                status="historical_pass" if selected and check["passes"] else "no_validated_candidate")
