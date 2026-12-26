"""One Linux process per observation. Run from the target checkout with PYTHONPATH=."""
import json
from resource import getrusage, RUSAGE_SELF
from time import perf_counter, process_time


def benchmark():
    rows = {}

    def measure(key, run):
        wall, cpu = perf_counter(), process_time()
        result = run()
        rows[key] = dict(wall_s=round(perf_counter()-wall, 5), cpu_s=round(process_time()-cpu, 5),
                         peak_mib=round(getrusage(RUSAGE_SELF).ru_maxrss/1024, 2))
        return result

    def load():
        from src.server import app
        from src.finance_api import Commercial, economics
        assert app.version
        return Commercial, economics

    request, economics = measure("import", load)
    first = measure("economics", lambda: economics(request()))
    repeat = measure("repeat", lambda: economics(request()))
    assert first == repeat and "npv" in repeat
    from importlib import import_module
    planner = import_module("src.06_api")
    for label in ("planner", "planner_repeat"):
        result = measure(label, lambda: planner.recommend(planner.RecommendRequest()))
        assert result["best_recommendation"]
    print(json.dumps(rows, allow_nan=False))


if __name__ == "__main__":
    benchmark()
