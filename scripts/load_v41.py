"""Bounded loopback probe of one local Uvicorn PID on Linux."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep

import numpy as np
import requests

BASE = "http://127.0.0.1:8077"


def measure(pid, clients, shared=False):
    proc = Path("/proc")/str(pid)
    assert "src.server:app" in (proc/"cmdline").read_text()

    def cpu():
        return sum(map(int, (proc/"stat").read_text().split()[13:15]))/os.sysconf("SC_CLK_TCK")

    def probe(i):
        seed = 100*clients+i if not shared else 77
        start = monotonic()
        body = {"operation": "economics", "inputs": {"fleet": {"seed": seed}}}
        r = requests.post(BASE+"/jobs", json=body, timeout=10)
        item = dict(submit_ms=1000*(monotonic()-start))
        if r.status_code == 429:
            return dict(item, status="rejected")
        r.raise_for_status()
        item["shared"] = r.json()["shared"]
        url = BASE+"/jobs/"+r.json()["job_id"]
        while monotonic()-start < 130:
            state = requests.get(url, timeout=10).json()
            if state["status"] not in ("running", "queued"):
                if state["status"] == "completed":
                    value = requests.get(url+"/result", timeout=10)
                    value.raise_for_status()
                    assert "npv" in value.json()
                return dict(item, status=state["status"], queue_s=state["queue_s"], total_s=monotonic()-start)
            sleep(.2)
        raise TimeoutError()

    def stats(seq):
        return dict(zip(("p50", "p95"), np.round(np.percentile(seq, [50, 95]), 4).tolist())) if seq else None

    health, rss = [], []
    before, start = cpu(), monotonic()
    with ThreadPoolExecutor(clients) as pool:
        pending = [pool.submit(probe, i) for i in range(clients)]
        while not all(f.done() for f in pending):
            t = monotonic()
            requests.get(BASE+"/health", timeout=5).raise_for_status()
            health.append(1000*(monotonic()-t))
            rss.append(int((proc/"statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")/2**20)
            sleep(.1)
    wall = monotonic()-start
    rows = [f.result() for f in pending]
    completed = sum(x["status"] == "completed" for x in rows)
    rejected = sum(x["status"] == "rejected" for x in rows)
    return dict(clients=clients, identical=shared, completed=completed, rejected=rejected,
                failures=clients-completed-rejected, shared=sum(x.get("shared", False) for x in rows),
                wall_s=round(wall, 3), cpu_pct_one_core=round(100*(cpu()-before)/wall, 2),
                peak_sampled_rss_mib=round(max(rss), 2), health_ms=stats(health), health_samples=len(health),
                **{k: stats([x[k] for x in rows if k in x]) for k in ("submit_ms", "queue_s", "total_s")})


if __name__ == "__main__":
    pid = int(sys.argv[1])
    print(json.dumps([measure(pid, n) for n in (1, 3, 6)]+[measure(pid, 3, True)], indent=2))
