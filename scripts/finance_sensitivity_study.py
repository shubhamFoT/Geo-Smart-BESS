"""Reproduce Step 27.5 results and optionally export the four Jaipur surfaces."""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from src.finance_sensitivity import Sensitivity, TwinRequest
from src.finance_break_even import break_even


def sites():
    yield TwinRequest()
    yield TwinRequest(city="mumbai", year=2024, sector="industry", archetype="ci_bpcl_ev_hub",
                      policy_regime="ci_tod_kva", monthly_kwh=25000, contract_kva=120,
                      pv_kwp=100, batt_kwh=102.4, panel_key="topcon_bifacial", seed=77)
    yield TwinRequest(city="leh", year=2023, policy_regime="tod_only", has_ev=True,
                      ev_daily_kwh=4, critical_load_pct=45, battery_key="climate_flex_naion")
    yield TwinRequest(city="kochi", policy_regime="net_metering", pv_kwp=6)
    yield TwinRequest(batt_kwh=0)


def study(directory=None, resolution=11):
    for req in sites():
        e = Sensitivity(req)
        print(req.city, req.batt_kwh, e.physics_runs, round(e.setup_seconds, 3), e.boundary[-1:])
        for policy in e.policies if req == TwinRequest() else [req.policy_regime]:
            r = e.evaluate(policy=policy)
            b = r["incremental_battery"]
            print(policy, [b[k] for k in ("annual_saving_inr", "npv_inr", "lcos_inr_kwh",
                                         "eligible_kwh", "first_year_emi_neutral",
                                         "before_replacement", "discounted_recovery")])
            print(break_even(e, policy=policy))
        if req != TwinRequest():
            continue
        start = perf_counter()
        for name, axes in dict(A=((0, 1), (.5, 1.5)), B=((.5, 1.5), (0, 2)),
                               C=((0, .2), (0, .1)), D=((0, 4), (0, 1))).items():
            data = e.surface(name, *(np.linspace(*axis, resolution) for axis in axes))
            values = [p["npv_inr"] for p in data["points"]]
            print(name, data["seconds"], len(values), min(values), max(values), sum(v >= 0 for v in values))
            if directory:
                path = Path(directory)
                path.mkdir(parents=True, exist_ok=True)
                data.update(site=req.model_dump(), metadata=e.evaluate()["metadata"], assumptions=r["assumptions"])
                (path / f"jaipur_{name}.json").write_text(json.dumps(data, allow_nan=False))
        print("surface time", perf_counter()-start)


if __name__ == "__main__":
    import sys
    study(*sys.argv[1:2])
