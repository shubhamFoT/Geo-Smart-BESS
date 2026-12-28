"""Independent hypothetical AC screen for public central dispatch cases."""
import json
from math import sqrt
from pathlib import Path
import subprocess
from src.distribution import BASE, solve


def replay():
    report = {}
    with subprocess.Popen(["node", "scripts/plant_injections.mjs"],
                          stdout=subprocess.PIPE, text=True) as proc:
        for line in proc.stdout:
            site, mode, hour, account, loads = json.loads(line)
            r = report.setdefault(f"{site}-{mode}", dict(
                samples=0, failed=0, low=1., high=1., loading=0., reverse=0,
                violations=0, loss_mwh=0., max_residual_mva=0.))
            # Synthetic 5 MVA transformer, 11 kV radial spurs, unity PF inverters.
            branches = [(0, complex(.01, .05)*BASE/5, 5.)]
            branches += [(1, complex(.08, .06)*BASE/11**2, 3.)]*len(loads)
            pq = [0j] + [complex(p, load*sqrt(1/.95**2-1))/1000 for p, load in loads]
            result = solve(pq, branches)
            r["samples"] += 1
            if not result["converged"]:
                r["failed"] += 1
                continue
            lo, hi = min(result["voltage_pu"]), max(result["voltage_pu"])
            peak = max(f["loading_pct"] for f in result["flows"])
            r["violations"] += int(lo < .95 or hi > 1.05 or peak > 100)
            r["low"], r["high"] = min(r["low"], lo), max(r["high"], hi)
            r["loading"] = max(r["loading"], peak)
            r["loss_mwh"] += result["loss_mw"]
            r["reverse"] += int(result["reverse"])
            r["max_residual_mva"] = max(r["max_residual_mva"], result["residual_mva"])
        if proc.wait():
            raise RuntimeError("Injection export failed")
    assert len(report) == 4
    for key, r in report.items():
        assert r["samples"] == 8760*(9 if key.startswith("north") else 1)
    Path("reports/v4_4/ac.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    replay()
