"""Distinguish frozen replay prices from regulated rates. Null means unknown."""
import json
from pathlib import Path

def load(file):
    return json.loads(Path(file).read_text())

cities = load("configs/cities.json")
prices = load("configs/tariffs_2026_11.json")
rows = []
for region, city in cities.items():
    for category in ["residential","industry"]:
        terms = prices[category][region]
        rows.append(dict(region=region, candidateUtility=city["discom"], category=category,
                         source="local-tariffs_2026_11", orderIndex="derc" if region=="delhi" else None,
                         energy=terms["base_import_inr_kwh"], demand=terms.get("demand_charge_inr_kva_mo"),
                         export=terms.get("export_inr_kwh",terms.get("export_net_billing_inr_kwh")),
                         tod={k:v for k,v in terms.items() if k.startswith("tod_") or k.endswith("_hours")}))
for region in ["delhi","gandhinagar"]:
    rows.append(dict(region=region,candidateUtility=None,category="campus VPP • unassigned",
                     source="local-data",orderIndex="derc" if region=="delhi" else "gerc",
                     energy=7,demand=400,export=0,tod=None))
for row in rows:
    row.update(effectiveFY=None,fixed=None,tax=None,surcharge=None,status="illustrative")
registry = dict(version="4.6-study.1", replay="Frozen 2724050 screening assumptions, not historical bills",
                prospective="Require user inputs and applicable order", units="INR/kWh, demand INR/kVA-month, ToD fractions or prices as labelled",
                carbon=dict(source="cea",kgCO2PerKWh=.727,period="FY 2023–24",basis="India average including RE"),
                tariffs=rows)
# Partial documentary examples, kept out of the kWh engine.
registry["historicalExtracts"] = [
    dict(source="gerc", utility="UGVCL", effectiveFY="2024–25", category="GLP item 3",
         energy=3.90, energyUnit="INR/unit", fixed=70, fixedUnit="INR/installation-month"),
    *[dict(source="derc-fy22", utility="TPDDL / BRPL / BYPL / NDMC", effectiveFY="2021–22",
           category="Non-domestic "+band, energy=rate, energyUnit="INR/kVAh", fixed=250,
           fixedUnit="INR/kVA-month") for band,rate in [("≤3 kVA",6),(">3 kVA",8.50)]]
]
for record in registry["historicalExtracts"]:
    record.update(tod=None,demand=None,export=None,tax=None,surcharge=None,
                  status="Partial published schedule. Campus applicability unknown.")
Path("frontend/evidence/tariffs.json").write_text(json.dumps(registry,indent=2)+"\n")
