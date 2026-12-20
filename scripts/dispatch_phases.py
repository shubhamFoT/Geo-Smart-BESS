"""CPython 3.12 line probes for a separate reference coordinated year."""
from collections import Counter
from inspect import getsourcelines
import json
from sys import monitoring as mon
from time import perf_counter

from src.vpp_engine import reference_dispatch, VPPConfig, build_population
from src.twin_api import load_weather


def main():
    weather, cfg = load_weather("jaipur", 2025), VPPConfig()
    population = build_population(weather, cfg)
    lines, first = getsourcelines(reference_dispatch)
    markers = {"hr = hours[t]": "availability_and_charge", "feeder_before = baseline[t] + np.dot(": "allocation",
               "soc += eta * chg - dis / eta": "soc_and_bounds", "for j in range(len(groups)):": "temperature",
               "trace = result[\"cohorts\"]": "recording"}
    probes = {first+i: markers[s.strip()] for i, s in enumerate(lines) if s.strip() in markers}
    assert len(probes) == len(markers)
    times, phase, last = Counter(), None, None

    def tick(code, line):
        nonlocal phase, last
        if line not in probes:
            return mon.DISABLE
        now = perf_counter()
        if phase:
            times[phase] += now-last
        last, phase = now, probes[line]

    mon.use_tool_id(4, "dispatch phases")
    mon.register_callback(4, mon.events.LINE, tick)
    mon.set_local_events(4, reference_dispatch.__code__, mon.events.LINE)
    try:
        reference_dispatch(weather, cfg, population, "coordinated", audit=True)
    finally:
        mon.set_local_events(4, reference_dispatch.__code__, 0)
        mon.register_callback(4, mon.events.LINE, None)
        mon.free_tool_id(4)
    print(json.dumps(times, indent=2))


if __name__ == "__main__":
    main()
