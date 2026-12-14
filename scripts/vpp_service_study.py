"""Regenerate Step 27.6 simulated fleet datasets with python -m scripts.vpp_service_study."""
from dataclasses import replace, asdict
import json
from pathlib import Path
from time import perf_counter

import pandas as pd

from src.finance_sensitivity import Sensitivity, Prices
from src.finance_v4 import FinanceAssumptions
from src.vpp_services import Fleet, Contract, Window, Service, VPPConfig
from src.vpp_finance import Terms, cohort_accounts


ROOT = Path(__file__).resolve().parents[1]/"reports"/"finance_27_6"
CALL = Contract((Window(20, 22),), contracted_kw=10000)
PAID = Terms(energy_inr_kwh=1.6, share=.75)
EXAMPLE = replace(PAID, administration=200000, communication=200000, platform=100000,
                  maintenance_per_home=50, programme=100000, infrastructure=1000000,
                  procurement_inr_kwh=5, rebound_inr_kwh=3)


def save(name, obj):
    (ROOT/name).write_text(json.dumps(obj, indent=2, allow_nan=False)+"\n")


def study():
    ROOT.mkdir(exist_ok=True, parents=True)
    cases = {}
    for name, cfg in dict(jaipur=VPPConfig(), zero=VPPConfig(battery_households=0),
                          same_window=VPPConfig(coordinated_start=18),
                          reserve=VPPConfig(reserve_pct=80),
                          hot=VPPConfig(battery_key="nmc_generic"),
                          leh=VPPConfig(city="leh", battery_key="climate_flex_naion")).items():
        f = Fleet(cfg)
        contract = CALL if cfg.battery_households else Contract(CALL.windows)
        service = Service(f, contract)
        old = Service(f, contract, diagnostic=True)
        cases[name] = dict(configuration=asdict(cfg), contract=asdict(contract),
                           seconds=f.seconds, closure=f.closure, comparison=f.comparison(),
                           service=service.summary,
                           initial_inventory_change_kwh={
                               k: float(v["stored_kwh"][-1]-v["initial_stored_kwh"])
                               for k,v in f.legacy.items()},
                           legacy_excess_eligible_kwh=old.summary["eligible_kwh"]-service.summary["eligible_kwh"],
                           legacy_excess_signed_kwh=old.summary["signed_kwh"]-service.summary["signed_kwh"])
        print(name, f.seconds, service.summary["eligible_kwh"], f.closure, flush=True)
        if name != "jaipur":
            continue
        service.hourly.to_csv(ROOT/"hourly.csv", index_label="timestamp", float_format="%.10g")
        service.daily.to_csv(ROOT/"daily.csv", index_label="date")
        pd.DataFrame(service.events).to_csv(ROOT/"events.csv", index=False)
        for key, rule in dict(constrained=replace(CALL, cap_kw=2000, availability=.9,
                                                   minimum_performance=.15, penalty_inr_kwh=.1),
                              early=replace(CALL, windows=(Window(19, 21),))).items():
            tested = Service(f, rule)
            cases[key] = dict(physical_case="jaipur", contract=asdict(rule), service=tested.summary)
            if key == "constrained":
                paid = Sensitivity.coordinated_service(tested, PAID)
                paid.pop("cohorts")
                save("finance_constrained.json", paid)
        start = perf_counter()
        for key, terms in dict(zero=Terms(), paid=PAID, illustration=EXAMPLE,
                               infeasible=replace(EXAMPLE, procurement_inr_kwh=0, rebound_inr_kwh=0)).items():
            r = Sensitivity.coordinated_service(service, terms)
            if key == "zero":
                old_rows = cohort_accounts(f, Prices("net_billing", 0), FinanceAssumptions(), diagnostic=True)
                def delta(rows):
                    return sum(v["homes"]*v["bill_inr"]*(1 if v["mode"]=="independent" else -1)
                               for v in rows)
                cases[name]["legacy_excess_bill_savings_inr"] = delta(old_rows)-delta(r["cohorts"])
                save("cohorts.json", r["cohorts"])
            r.pop("cohorts")
            save(f"finance_{key}.json", r)
        cases[name]["four_settlements_with_export_seconds"] = perf_counter()-start
    save("annual.json", dict(year=2025, simulated=True, hypothetical=True, cases=cases))


if __name__ == "__main__":
    study()
