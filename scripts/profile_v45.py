"""Run in a fresh process with PYTHONPATH=. and the Docker thread budget."""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from resource import getrusage, RUSAGE_SELF
from time import perf_counter


def measure(label, fn):
    start = perf_counter()
    value = fn()
    print(json.dumps([label, round(perf_counter()-start, 6),
                      round(getrusage(RUSAGE_SELF).ru_maxrss/1024, 2)]), flush=True)
    return value


measure("python", lambda: subprocess.check_call([sys.executable, "-c", "pass"]))
# Time nested model loading without importing joblib before the app.
import importlib
import importlib.abc
import importlib.machinery


class Hook(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == "joblib":
            spec = importlib.machinery.PathFinder.find_spec(fullname, path)
            execute = spec.loader.exec_module

            def wrap(module):
                execute(module)
                load = module.load
                module.load = lambda *a, **kw: measure("model", lambda: load(*a, **kw))
            spec.loader.exec_module = wrap
            return spec


sys.meta_path.insert(0, Hook())
app = measure("import", lambda: importlib.import_module("src.server").app)
from fastapi.testclient import TestClient
from src.twin_api import load_weather

client = TestClient(app)
health = lambda: client.get("/health").raise_for_status()
measure("first", health)
for _ in range(10):
    measure("warm", health)
for key in ("weather", "weather_repeat"):
    measure(key, lambda: load_weather("jaipur", 2025))


def request(path):
    return client.post("/"+path, json={}).raise_for_status().json()


for path in ["simulate/day", "simulate/year", "vpp/simulate", "recommend"]:
    for suffix in ["", "_repeat"]:
        measure(path+suffix, lambda: request(path))
with ThreadPoolExecutor(4) as pool:
    measure("four_daily", lambda: list(pool.map(request, ["simulate/day"]*4)))
from src.campus import Campus, study
measure("campus", lambda: study(Campus()))
measure("campus_vpp", lambda: subprocess.check_call(["node", "--input-type=module", "-e",
    """import {compare} from './frontend/plant/engine.mjs';
    import d from './frontend/plant/data.json' with {type:'json'};
    compare(d,d.sites.iitgn,10)"""]))
from scripts.dispatch_milp import optimize
day = json.loads(subprocess.check_output(["node", "scripts/benchmark_day.mjs"]).splitlines()[0])
measure("milp", lambda: optimize(day, list(range(len(day["c"]["nodes"]))), True))
