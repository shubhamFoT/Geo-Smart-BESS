"""Financial mathematics validation."""

import math

from src.finance_v4 import (
    FinanceAssumptions,
    evaluate_incremental_finance,
    npv,
    irr_pct,
    monthly_emi,
    payback_year,
)

count = 0


def check(name, condition):
    global count
    assert condition, name
    count += 1
    print(f"[PASS {count:02d}] {name}")


def close(a, b):
    return math.isclose(
        a, b, rel_tol=1e-8, abs_tol=1e-7
    )


check("Zero discount NPV",
      close(npv([-100, 60, 60], 0), 20))

check("Discounted NPV",
      close(npv([-100, 110], .1), 0))

check("Known IRR",
      close(irr_pct([-100, 110]), 10))

check("Negative IRR",
      close(irr_pct([-100, 90]), -10))

check("Ambiguous IRR rejected",
      irr_pct([-100, 230, -132]) is None)

check("No IRR for all-positive cashflows",
      irr_pct([0, 100, 200]) is None)

check("Zero interest EMI",
      close(monthly_emi(12000, 0, 1), 1000))

check("Zero loan principal",
      monthly_emi(0, .07, 10) == 0)

check("Known amortized EMI",
      close(monthly_emi(100000, .12, 1),
            8884.87886783416))

check("Fractional payback",
      close(payback_year([-100, 60, 60]), 5/3))

check("No payback",
      payback_year([-100, 20, 20]) is None)

check("Replacement-aware sustained payback",
      close(payback_year([-100, 120, -100, 100]), 2.8))

base = dict(
    pv_capex_inr=87000,
    battery_capex_inr=62000,
    pv_annual_saving_inr=23000,
    battery_annual_saving_inr=6500,
    battery_life_yr=4,
    replacement_pack_cost_inr=50000,
    annual_battery_discharge_kwh=1450,
    pv_om_inr_yr=870,
    battery_om_inr_yr=620,
)

r = evaluate_incremental_finance(**base)

p = r["solar_only"]
b = r["incremental_battery"]
c = r["solar_plus_battery"]

check("Grid-only reference NPV",
      r["grid_only"]["npv_inr"] == 0)

check("Incremental NPV identity",
      close(c["npv_inr"] - p["npv_inr"], b["npv_inr"]))

check("Combined CAPEX identity",
      close(c["initial_investment_inr"],
            p["initial_investment_inr"]
            + b["initial_investment_inr"]))

check("15-year cashflow coverage",
      len(r["cashflows"]) == 16)

check("Multiple battery replacements",
      b["replacement_count"] == 3)

check("Replacement timing",
      [x["year"] for x in r["cashflows"]
       if x["replacement_cost_inr"] > 0] == [4, 8, 12])

check("Replacement cost decline",
      close(r["cashflows"][4]["replacement_cost_inr"],
            50000 * .96**4))

check("Positive LCOS",
      b["lcos_inr_kwh"] > 0)

for row in r["cashflows"]:
    assert close(
        row["combined_cashflow_inr"],
        row["pv_cashflow_inr"] + row["battery_cashflow_inr"]
    )

check("All annual cashflow identities", True)

supported = evaluate_incremental_finance(
    **base, battery_subsidy_inr=20000
)

check("Subsidy increases NPV by exact amount",
      close(supported["incremental_battery"]["npv_inr"]
            - b["npv_inr"], 20000))

dispatch = evaluate_incremental_finance(
    **base, annual_dispatch_revenue_inr=1500
)

check("Dispatch compensation improves NPV",
      dispatch["incremental_battery"]["npv_inr"]
      > b["npv_inr"])

charging = evaluate_incremental_finance(
    **base, annual_charging_opportunity_cost_inr=1000
)

check("Charging cost included in LCOS",
      charging["incremental_battery"]["lcos_inr_kwh"]
      > b["lcos_inr_kwh"])

check("No double counting charging cost",
      close(charging["incremental_battery"]["npv_inr"],
            b["npv_inr"]))

zero = evaluate_incremental_finance(
    **{
        **base,
        "battery_capex_inr": 0,
        "battery_annual_saving_inr": 0,
        "replacement_pack_cost_inr": 0,
        "annual_battery_discharge_kwh": 0,
        "battery_om_inr_yr": 0,
    }
)

check("Zero battery incremental NPV",
      zero["incremental_battery"]["npv_inr"] == 0)

check("Zero battery LCOS undefined",
      zero["incremental_battery"]["lcos_inr_kwh"] is None)

check("Zero battery combined equals solar",
      close(zero["solar_plus_battery"]["npv_inr"],
            zero["solar_only"]["npv_inr"]))

short = evaluate_incremental_finance(
    **base,
    assumptions=FinanceAssumptions(horizon_yr=4)
)

check("No replacement at terminal horizon",
      short["incremental_battery"]["replacement_count"] == 0)

degraded = evaluate_incremental_finance(
    **base,
    assumptions=FinanceAssumptions(
        battery_benefit_degradation=.02
    )
)

check("Battery degradation reduces delivered energy",
      close(degraded["cashflows"][2]["battery_discharge_kwh"],
            1450 * .98))

check("Replacement resets battery age",
      close(degraded["cashflows"][5]["battery_discharge_kwh"],
            1450))

check("Minimum support calculation",
      close(b["additional_support_required_inr"],
            max(0, -b["npv_inr"])))

for changes in (
    {"battery_capex_inr": -1},
    {"battery_life_yr": 0},
    {"battery_subsidy_inr": 70000},
    {"annual_battery_discharge_kwh": float("nan")},
):
    try:
        evaluate_incremental_finance(**{**base, **changes})
    except ValueError:
        check(f"Invalid input rejected: {changes}", True)
    else:
        raise AssertionError("Invalid input accepted")

print("\n========== ILLUSTRATIVE FINANCIAL RESULTS ==========")

for key in (
    "grid_only",
    "solar_only",
    "incremental_battery",
    "solar_plus_battery",
):
    print(
        key,
        "| NPV INR:",
        round(r[key]["npv_inr"], 2),
        "| IRR:",
        r[key]["irr_pct"],
        "| Payback:",
        r[key]["payback_yr"],
    )

print("\nBattery LCOS:", b["lcos_inr_kwh"])
print("Replacement count:", b["replacement_count"])
print("Additional support required:",
      b["additional_support_required_inr"])

print(f"\nALL {count} FINANCIAL VALIDATION CHECKS PASSED")
