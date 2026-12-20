"""Offline Step 27.19 evidence. Run with python -m scripts.study_v42."""
import json
import resource
from time import perf_counter

from src.multi_studies import Multi, Trials, comparison, contracts, frontier, cached, trial


def compact(r):
    return {k: v for k, v in r.items() if k not in ("feeder_mw", "pack_c", "soc_pct")}


def study():
    evidence = {}
    times = {}

    def measure(name, fn, req):
        start = perf_counter()
        result = fn(req)
        times[name] = perf_counter()-start
        return result

    results = measure("matched", comparison, Multi())
    for section in ("strategies", "references"):
        results[section] = {k: compact(v) for k, v in results[section].items()}
    evidence["matched"] = results
    sample = measure("sample", frontier, Multi())
    sample["points"] = {k: compact(v) for k, v in sample["points"].items() if k != "selected"}
    evidence["frontier"] = sample
    evidence["scenarios"] = {}
    for name, kw in [
        ("oracle", dict(forecast="perfect")),
        ("solar", dict(forecast="solar")),
        ("demand", dict(forecast="demand")),
        ("double_error", dict(error_scale=2.)),
        ("alternate_seed", dict(forecast_seed=137)),
        ("tight", dict(limits=dict(import_mw=45., low_pu=.97, export_mw=0.))),
        ("hypothetical", dict(terms=dict(energy_inr_kwh=3, procurement_inr_kwh=6, rebound_inr_kwh=2))),
        ("reprice", dict(terms=dict(energy_inr_kwh=4.5, procurement_inr_kwh=6, rebound_inr_kwh=2))),
    ]:
        case = Multi(**kw)
        evidence["scenarios"][name] = dict(overrides=kw, result=compact(measure(name, cached, case)))
    for hours in (2, 1):
        req = Trials(event={"end": 20+hours})
        evidence[f"sizing_{hours}h"] = measure(f"sizing_{hours}h", contracts, req)
    evidence["sensitivity"] = {}
    for name, kw in [
        ("fixed", dict(fixed_population=True)),
        ("half_adoption", dict(fixed_population=True, fleet={"battery_households": 5000})),
        ("reserve", dict(fleet={"reserve_pct": 45})),
        ("nmc", dict(fleet={"battery_key":"nmc_generic"})),
        ("double_error", dict(error_scale=2.)),
    ]:
        case = Trials(**kw)
        evidence["sensitivity"][name] = dict(overrides=kw, result=trial(case, 2025, 1000.))
    evidence["seconds"] = times
    evidence["peak_mib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    print(json.dumps(evidence, indent=2, allow_nan=False))


if __name__ == "__main__":
    study()
