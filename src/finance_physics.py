"""Matched annual twin runs for unlevered lifetime valuation (INR).

Tariffs are illustrative. The optional standard residential PV grant assumes
eligibility, DCR compliance and approval, none of which is checked here.
Special-category rates are not inferred. Pack support, residential backup
credit and dispatch payments are hypothetical TwinRequest opt-ins.
"""
from math import isclose

from src.finance_boundary import periodic_run
from src.finance_v4 import FinanceAssumptions, evaluate_incremental_finance
from src.twin_api import TwinRequest, run_physics, twin


def _lost_exports(req, solar, combined):
    """Rebill solar-only imports with BESS exports. Used solely for LCOS."""
    tariff = twin.TARIFFS[req.sector][req.city]
    bank = cost = 0.0
    for s, c in zip(solar["monthly"], combined["monthly"], strict=True):
        if req.policy_regime == "net_metering":
            bill, bank = twin.settle_bank(
                s["month"], s["import_kwh"] - c["export_kwh"], bank,
                tariff["base_import_inr_kwh"], tariff["export_net_billing_inr_kwh"],
            )
        else:
            if req.sector == "industry":
                rate = tariff["export_inr_kwh"]
            elif req.policy_regime == "tod_only":
                rate = tariff["base_import_inr_kwh"] * (1 - tariff["tod_solar_discount"])
            else:
                rate = tariff["export_net_billing_inr_kwh"]
            bill = max(0.0, s["import_charge_inr"] - c["export_kwh"] * rate)
        cost += bill + s["diesel_inr"] + s["demand_inr"] - s["bill_inr"]
    return max(0.0, cost)


def matched_cases(req, assume_standard_pv_subsidy=False, runner=None):
    """Validate and collect the common annual basis for both financial engines."""
    traces = {}
    designs = {
        "grid_only": req.model_copy(update={"pv_kwp": 0, "batt_kwh": 0}),
        "solar_only": req.model_copy(update={"batt_kwh": 0}),
        "solar_plus_battery": req,
    }
    cases = {}
    matched = ["timestamp", "ambient_c", "load_kw", "outage"]
    for name, design in designs.items():
        annual, trace = (runner or run_physics)(design, return_accounting=True)
        traces[name] = trace
        if name == "grid_only":
            reference = trace[matched]
        elif not trace[matched].equals(reference):
            raise ValueError("Unmatched site, load or outage series")
        if name == "solar_only":
            pv = trace.pv_kw
        elif name == "solar_plus_battery" and not trace.pv_kw.equals(pv):
            raise ValueError("Unmatched PV generation")

        case = cases[name] = annual["accounting"]
        if not assume_standard_pv_subsidy:
            case["pv_subsidy_inr"] = 0.0
        gross = case["pv_gross_inr"] + case["pack_inr"] + case["installation_inr"]
        case.update(
            gross_capex_inr=gross,
            net_capex_inr=case["pv_gross_inr"] - case["pv_subsidy_inr"] + case["battery_net_inr"],
            discharge_kwh=float(trace.discharge_kw.sum()),
            pv_kwh=float(trace.pv_kw.sum()),
            load_kwh=float(trace.load_kw.sum()),
            outage_hours=int(trace.outage.sum()),
            unserved_critical_kwh=float(trace.unserved_kw.sum()),
            end_soc_kwh=float(trace.soc_kwh.iloc[-1]),
        )
        for component in ("diesel_inr", "demand_inr", "subscription_inr"):
            case[component] = sum(m[component] for m in case["monthly"])
        case["energy_net_of_exports_inr"] = case["bill_inr"] - case["diesel_inr"] - case["demand_inr"]
        case["bill_saving_inr"] = cases["grid_only"]["bill_inr"] - case["bill_inr"]
        case["annual_saving_inr"] = (
            case["bill_saving_inr"] + case["dispatch_inr"] - case["subscription_inr"]
        )
        if not isclose(case["reference_bill_inr"], cases["grid_only"]["bill_inr"], abs_tol=1e-6):
            raise ValueError("Grid reference does not reconcile")

    return cases, traces


def evaluate_matched_finance(
    req: TwinRequest, *, assume_standard_pv_subsidy=False,
    pv_om_inr_yr=0.0, battery_om_inr_yr=0.0, assumptions=None, cyclic=False,
):
    """Compare one historical weather year of simulated operation per design.

    Subscription escalates with maintenance. Diesel and demand savings follow
    tariff escalation. Replacements cover the pack only. No grid charging.
    """
    req = TwinRequest.model_validate(req.model_dump())
    if req.batt_kwh and not req.pv_kwp:
        raise ValueError("Without PV the initial SOC cannot be replenished")
    if req.sector == "industry" and (
        assume_standard_pv_subsidy or req.include_backup_credit or req.include_dispatch_pay
    ):
        raise ValueError("Residential incentives unavailable for industry")
    if (not req.batt_kwh and battery_om_inr_yr) or (not req.pv_kwp and pv_om_inr_yr):
        raise ValueError("Maintenance requires installed equipment")
    if battery_om_inr_yr < 0:
        raise ValueError("Negative battery maintenance")

    def runner(design, **kwargs):
        if cyclic and design.batt_kwh:
            return periodic_run(design)[:2]
        return run_physics(design, **kwargs)

    cases, _ = matched_cases(req, assume_standard_pv_subsidy, runner)
    solar, combined = cases["solar_only"], cases["solar_plus_battery"]
    pack = combined["pack_inr"]
    battery = pack + combined["installation_inr"]
    subsidy = pack * req.subsidy_pct
    backup = max(0.0, battery - subsidy - combined["battery_net_inr"]) if req.include_backup_credit else 0.0
    panel = twin.CATALOG["panels"][req.panel_key]
    result = evaluate_incremental_finance(
        pv_capex_inr=solar["net_capex_inr"],
        battery_capex_inr=battery,
        pv_annual_saving_inr=solar["bill_saving_inr"],
        battery_annual_saving_inr=solar["bill_inr"] - combined["bill_inr"],
        battery_life_yr=combined["battery_life_yr"] or 1,
        replacement_pack_cost_inr=pack,
        annual_battery_discharge_kwh=combined["discharge_kwh"],
        annual_charging_opportunity_cost_inr=_lost_exports(req, solar, combined),
        annual_dispatch_revenue_inr=combined["dispatch_inr"],
        battery_subsidy_inr=subsidy,
        backup_credit_inr=backup,
        pv_om_inr_yr=pv_om_inr_yr,
        battery_om_inr_yr=battery_om_inr_yr + combined["subscription_inr"],
        assumptions=assumptions or FinanceAssumptions(pv_degradation=panel["annual_degradation"]),
    )
    if not req.batt_kwh:
        result["metadata"]["replacement_interval_yr"] = None
    result["site"] = req.model_dump()
    result["scenarios"] = cases
    result["metadata"].update(
        cyclic=cyclic,
        tariff_version=twin.TARIFFS["version"],
        tariff_basis=twin.TARIFFS["notes"],
        pv_support="Standard residential grant assumed, eligibility unverified"
        if assume_standard_pv_subsidy else "Excluded",
        battery_subsidy_inr=subsidy, backup_credit_inr=backup,
        subscription_included_in_battery_maintenance=True,
        dispatch_basis="Hypothetical residential peak discharge payment",
    )
    inc = result["incremental_battery"]
    inc["gross_capex_inr"] = battery
    inc["annual_saving_inr"] = combined["annual_saving_inr"] - solar["annual_saving_inr"]
    for key, value in (
        ("gross_capex_inr", battery),
        ("net_capex_inr", inc["initial_investment_inr"]),
        ("annual_saving_inr", result["cashflows"][1]["battery_cashflow_inr"]
         + battery_om_inr_yr + result["cashflows"][1]["replacement_cost_inr"]),
        ("npv_inr", inc["npv_inr"]),
    ):
        source = result if key == "npv_inr" else cases
        delta = source["solar_plus_battery"][key] - source["solar_only"][key]
        if not isclose(delta, value, rel_tol=1e-10, abs_tol=1e-6):
            raise ArithmeticError(f"Incremental {key} does not reconcile")
    return result
