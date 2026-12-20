"""Independent process per engine. Request timings exclude imports, network and sleep."""
import cProfile
import json
import pstats
import resource
import sys
from time import perf_counter, process_time

import numpy as np
from src import finance_api as api, vpp_engine, vpp_services
from src.twin_api import load_weather


def main():
    if "--reference" in sys.argv and hasattr(vpp_engine, "reference_dispatch"):
        vpp_services.simulate_dispatch = vpp_engine.reference_dispatch
    req = api.Commercial()
    start = process_time()
    data = {}
    for kind in ("cold", "reprice", "warm"):
        times = []
        for i in range(5):
            if kind == "cold":
                load_weather.cache_clear()
                api.fleets.entries.clear()
            if kind != "warm":
                api.results.entries.clear()
            t = perf_counter()
            result = api.economics(req)
            body = api.Settlement.model_validate(result).model_dump_json()
            times.append(perf_counter()-t)
        data[kind] = dict(seconds=times, median=np.median(times), p95=np.percentile(times, 95))
        print(kind, times, file=sys.stderr, flush=True)
    data.update(peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                cpu_seconds=process_time()-start, bytes=len(body),
                closure=result["metadata"]["boundary"], service=result["service"]["eligible_kwh"])
    load_weather.cache_clear()
    api.fleets.entries.clear()
    api.results.entries.clear()
    profile = cProfile.Profile()
    with profile:
        api.Settlement.model_validate(api.economics(req)).model_dump_json()
    data["profile_seconds"] = {
        name: [nc, own, cum] for (_, _, name), (_, nc, own, cum, _) in pstats.Stats(profile).stats.items()
        if name in {"load_weather", "build_population", "compute_hourly_pv_kw", "_thermal_step",
                    "_guard_scale", "peak_target", "simulate_dispatch", "reference_dispatch",
                    "_periodic", "settle", "model_dump_json", "economics", "_dispatch_fast"}}
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
