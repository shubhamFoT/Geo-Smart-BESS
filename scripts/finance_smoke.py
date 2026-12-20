"""Record a local API reference or compare a deployment to it. No credentials used."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
from time import perf_counter, sleep

import requests


CASES = dict.fromkeys(["finance/config", "health", "cities", "metrics", "version",
                      "zones", "discom-rules", "vpp/config"])
CASES.update({k: {} for k in ["customer-policy", "recommend", "simulate/day", "simulate/year",
                              "simulate/compare", "vpp/day", "vpp/simulate", "finance/evaluate",
                              "finance/compare", "finance/break-even", "finance/vpp/services"]})
CASES.update({
    "finance/sensitivity": dict(parameter="pack_mult", values=[.5, 1, 1.5]),
    "finance/surface": dict(kind="A", x=[0, .5, 1], y=[.5, 1, 1.5]),
    "finance/vpp/economics": dict(terms=dict(energy_inr_kwh=1.6)),
    "finance/vpp/feasibility": dict(terms=dict(energy_inr_kwh=1.6)),
})


def compare(a, b, path):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), (path, a.keys() ^ b.keys())
        for k in a:
            if k not in ("revision", "surrogate_scoring_ms"):
                compare(a[k], b[k], path+"/"+k)
    elif isinstance(a, list):
        for i, pair in enumerate(zip(a, b, strict=True)):
            compare(*pair, f"{path}/{i}")
    elif isinstance(a, float):
        assert math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6), (path, a, b)
    else:
        assert a == b, (path, a, b)


def fetch(url, body=None):
    for attempt in range(3):
        try:
            response = requests.request("GET" if body is None else "POST", url, json=body, timeout=155)
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            if attempt == 2 or (error.response is not None and error.response.status_code < 500):
                raise
            sleep(6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    ref = json.loads(args.reference.read_text()) if args.live else {}
    base = "https://geo-smart-bess.onrender.com/" if args.live else "http://127.0.0.1:8077/"
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    start = perf_counter()
    for path, body in CASES.items():
        t = perf_counter()
        data = fetch(base+path, body).json()
        assert data and isinstance(data, (dict, list))
        json.dumps(data, allow_nan=False)
        if path == "finance/config":
            print("Runtime revision", data.get("revision") or "unverified")
            if args.live and data.get("revision"):
                assert data["revision"] == sha
        if path == "finance/evaluate":
            print("Battery NPV INR", data["incremental_battery"]["npv_inr"])
        if path == "finance/vpp/services":
            print("Eligible kWh", data["service"]["eligible_kwh"])
        if args.live:
            compare(ref[path], data, path)
        else:
            ref[path] = data
        print("PASS", path, round(perf_counter()-t, 3), flush=True)
    if args.live:
        pages = "https://shubhamfot.github.io/Geo-Smart-BESS/"
        for asset in ["index.html", "js/dashboard-v4.js", "css/dashboard-v4.css",
                      "js/finance-v4.js", "css/finance-v4.css", "js/vpp-v4.js",
                      "js/studies-v41.js", "css/studies-v41.css", "js/multi-v42.js"]:
            expected = subprocess.check_output(["git", "show", f"{sha}:docs/{asset}"])
            actual = fetch(pages+asset+"?verify="+sha).content
            assert expected == actual, asset
            print("PASS", asset, hashlib.sha256(actual).hexdigest())
    else:
        args.reference.write_text(json.dumps(ref, allow_nan=False))
    print(len(CASES), "API checks in", round(perf_counter()-start, 2), "seconds including asset checks")


if __name__ == "__main__":
    main()
