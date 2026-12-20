"""
Geo-Smart BESS V4 Financial Mathematics.

Independent lifetime valuation engine.
Does not modify the legacy recommender.
All monetary values are INR.
Annual cash flows occur at year-end.
"""

import math
from dataclasses import dataclass, asdict

import numpy as np


@dataclass(frozen=True)
class FinanceAssumptions:
    horizon_yr: int = 15
    discount_rate: float = 0.08
    tariff_escalation: float = 0.03
    maintenance_escalation: float = 0.03
    pv_degradation: float = 0.005
    battery_benefit_degradation: float = 0.0
    replacement_cost_decline: float = 0.04
    loan_rate: float = 0.07
    loan_yr: int = 10
    loan_ltv: float = 0.90

    def __post_init__(self):
        if not 1 <= self.horizon_yr <= 40:
            raise ValueError("Horizon must be 1-40 years")

        if not 1 <= self.loan_yr <= 40:
            raise ValueError("Loan tenure must be 1-40 years")

        for key, value in asdict(self).items():
            if not math.isfinite(value):
                raise ValueError(f"{key} must be finite")

        for key in (
            "discount_rate",
            "tariff_escalation",
            "maintenance_escalation",
            "loan_rate",
        ):
            if not 0 <= getattr(self, key) <= 1:
                raise ValueError(f"Invalid {key}")

        for key in (
            "pv_degradation",
            "battery_benefit_degradation",
            "replacement_cost_decline",
        ):
            if not 0 <= getattr(self, key) < 1:
                raise ValueError(f"Invalid {key}")

        if not 0 <= self.loan_ltv <= 1:
            raise ValueError("Invalid loan LTV")


def npv(cashflows, rate):
    if not math.isfinite(rate) or rate <= -1:
        raise ValueError("Invalid discount rate")

    return float(sum(
        cf / (1 + rate) ** year
        for year, cf in enumerate(cashflows)
    ))


def irr_pct(cashflows):
    """
    Return unique conventional IRR when identifiable.

    Non-conventional cash flows are flagged rather than
    presenting a potentially ambiguous single IRR.
    """

    signs = [
        math.copysign(1, x)
        for x in cashflows if abs(x) > 1e-9
    ]

    changes = sum(
        a != b for a, b in zip(signs, signs[1:])
    )

    if changes != 1:
        return None

    lo, hi = -0.999, 1.0

    while npv(cashflows, lo) * npv(cashflows, hi) > 0:
        hi = hi * 2 + 1
        if hi > 1e6:
            return None

    f_lo = npv(cashflows, lo)

    for _ in range(100):
        mid = (lo + hi) / 2
        f_mid = npv(cashflows, mid)

        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo = mid
            f_lo = f_mid

    return float((lo + hi) * 50)


def monthly_emi(principal, annual_rate, years):
    if (
        not all(math.isfinite(x) for x in
                (principal, annual_rate, years))
        or principal < 0
        or annual_rate < 0
        or years <= 0
    ):
        raise ValueError("Invalid loan configuration")

    n = years * 12
    r = annual_rate / 12

    if principal == 0:
        return 0.0

    if r == 0:
        return principal / n

    return principal * r / (
        -math.expm1(-n * math.log1p(r))
    )


def payback_year(cashflows, discount_rate=0.0):
    """
    Sustained payback: cumulative cash flow becomes
    non-negative and remains so through the horizon.
    """

    discounted = [
        cf / (1 + discount_rate) ** y
        for y, cf in enumerate(cashflows)
    ]

    cumulative = np.cumsum(discounted)

    if cumulative[-1] < -1e-8:
        return None

    if np.all(cumulative >= -1e-8):
        return 0.0

    negative = np.flatnonzero(cumulative < -1e-8)

    i = int(negative[-1]) + 1

    if i >= len(cumulative):
        return None

    return float(
        i - 1 + (-cumulative[i - 1]) / discounted[i]
    )


def summarize_cashflows(cashflows, assumptions):
    initial = max(0.0, -cashflows[0])

    principal = initial * assumptions.loan_ltv

    emi = monthly_emi(
        principal,
        assumptions.loan_rate,
        assumptions.loan_yr
    )

    first_year_net = (
        cashflows[1] / 12 if len(cashflows) > 1 else 0
    )

    return {
        "initial_investment_inr": initial,
        "npv_inr": npv(
            cashflows, assumptions.discount_rate
        ),
        "irr_pct": irr_pct(cashflows),
        "payback_yr": payback_year(cashflows),
        "discounted_payback_yr": payback_year(
            cashflows, assumptions.discount_rate
        ),
        "lifetime_net_cashflow_inr": float(sum(cashflows)),
        "loan_principal_inr": principal,
        "down_payment_inr": initial - principal,
        "monthly_emi_inr": emi,
        "first_year_monthly_net_benefit_inr": first_year_net,
        "first_year_monthly_cash_surplus_inr":
            first_year_net - emi,
        "first_year_emi_neutral": first_year_net >= emi,
    }


def evaluate_incremental_finance(
    *,
    pv_capex_inr,
    battery_capex_inr,
    pv_annual_saving_inr,
    battery_annual_saving_inr,
    battery_life_yr,
    replacement_pack_cost_inr,
    annual_battery_discharge_kwh,
    pv_om_inr_yr=0.0,
    battery_om_inr_yr=0.0,
    annual_dispatch_revenue_inr=0.0,
    annual_charging_opportunity_cost_inr=0.0,
    battery_subsidy_inr=0.0,
    backup_credit_inr=0.0,
    assumptions=None,
):
    a = assumptions or FinanceAssumptions()

    values = (
        pv_capex_inr,
        battery_capex_inr,
        pv_annual_saving_inr,
        battery_annual_saving_inr,
        battery_life_yr,
        replacement_pack_cost_inr,
        annual_battery_discharge_kwh,
        pv_om_inr_yr,
        battery_om_inr_yr,
        annual_dispatch_revenue_inr,
        annual_charging_opportunity_cost_inr,
        battery_subsidy_inr,
        backup_credit_inr,
    )

    if not all(math.isfinite(x) for x in values):
        raise ValueError("All inputs must be finite")

    nonnegative = (
        pv_capex_inr,
        battery_capex_inr,
        replacement_pack_cost_inr,
        annual_battery_discharge_kwh,
        pv_om_inr_yr,
        battery_om_inr_yr,
        annual_dispatch_revenue_inr,
        annual_charging_opportunity_cost_inr,
        battery_subsidy_inr,
        backup_credit_inr,
    )

    if any(x < 0 for x in nonnegative):
        raise ValueError("Negative cost or energy input")

    if battery_life_yr < 1:
        raise ValueError("Battery life must be >= 1 year")

    if battery_subsidy_inr + backup_credit_inr > battery_capex_inr:
        raise ValueError("Support exceeds battery CAPEX")

    net_battery_capex = (
        battery_capex_inr
        - battery_subsidy_inr
        - backup_credit_inr
    )

    # Integer-year approximation of replacement events.
    interval = max(1, math.ceil(battery_life_yr))

    pv_cf = [-float(pv_capex_inr)]
    battery_cf = [-float(net_battery_capex)]

    rows = [{
        "year": 0,
        "pv_cashflow_inr": pv_cf[0],
        "battery_cashflow_inr": battery_cf[0],
        "combined_cashflow_inr": pv_cf[0] + battery_cf[0],
        "replacement_cost_inr": 0.0,
        "battery_discharge_kwh": 0.0,
    }]

    discounted_storage_cost = net_battery_capex
    discounted_delivered_energy = 0.0

    for y in range(1, a.horizon_yr + 1):

        tariff_factor = (
            1 + a.tariff_escalation
        ) ** (y - 1)

        om_factor = (
            1 + a.maintenance_escalation
        ) ** (y - 1)

        pv_factor = (
            1 - a.pv_degradation
        ) ** (y - 1)

        battery_age = (y - 1) % interval

        battery_factor = (
            1 - a.battery_benefit_degradation
        ) ** battery_age

        pv_saving = (
            pv_annual_saving_inr
            * pv_factor
            * tariff_factor
        )

        battery_saving = (
            battery_annual_saving_inr
            * battery_factor
            * tariff_factor
        )

        dispatch_revenue = (
            annual_dispatch_revenue_inr
            * battery_factor
        )

        pv_om = pv_om_inr_yr * om_factor
        battery_om = battery_om_inr_yr * om_factor

        replacement = 0.0

        if (
            y < a.horizon_yr
            and y % interval == 0
            and replacement_pack_cost_inr > 0
        ):
            replacement = (
                replacement_pack_cost_inr
                * (1 - a.replacement_cost_decline) ** y
            )

        energy = (
            annual_battery_discharge_kwh
            * battery_factor
        )

        charging_cost = (
            annual_charging_opportunity_cost_inr
            * battery_factor
            * tariff_factor
        )

        p = pv_saving - pv_om

        # Incremental bill savings already include
        # foregone solar exports. Do not deduct charging
        # opportunity cost again from project cash flow.
        b = (
            battery_saving
            + dispatch_revenue
            - battery_om
            - replacement
        )

        pv_cf.append(p)
        battery_cf.append(b)

        df = (1 + a.discount_rate) ** y

        discounted_storage_cost += (
            battery_om + replacement + charging_cost
        ) / df

        discounted_delivered_energy += energy / df

        rows.append({
            "year": y,
            "pv_saving_inr": pv_saving,
            "battery_saving_inr": battery_saving,
            "dispatch_revenue_inr": dispatch_revenue,
            "pv_maintenance_inr": pv_om,
            "battery_maintenance_inr": battery_om,
            "replacement_cost_inr": replacement,
            "charging_opportunity_cost_inr": charging_cost,
            "battery_discharge_kwh": energy,
            "pv_cashflow_inr": p,
            "battery_cashflow_inr": b,
            "combined_cashflow_inr": p + b,
        })

    combined_cf = [
        p + b for p, b in zip(pv_cf, battery_cf)
    ]

    pv = summarize_cashflows(pv_cf, a)
    battery = summarize_cashflows(battery_cf, a)
    combined = summarize_cashflows(combined_cf, a)

    battery["lcos_inr_kwh"] = (
        discounted_storage_cost / discounted_delivered_energy
        if discounted_delivered_energy > 0 else None
    )

    # An installed battery still resets age when a future pack is free.
    installed = battery_capex_inr or annual_battery_discharge_kwh or replacement_pack_cost_inr
    events = list(range(interval, a.horizon_yr, interval)) if installed else []
    battery["replacement_years"] = events
    battery["replacement_count"] = len(events)

    battery["additional_support_required_inr"] = max(
        0.0, -battery["npv_inr"]
    )

    battery["viable_with_initial_support_only"] = (
        battery["additional_support_required_inr"]
        <= net_battery_capex + 1e-8
    )

    battery["additional_support_pct_gross_capex"] = (
        100 * battery["additional_support_required_inr"]
        / battery_capex_inr
        if battery_capex_inr > 0 else None
    )

    for i, row in enumerate(rows):
        row["cumulative_pv_cashflow_inr"] = sum(
            pv_cf[:i + 1]
        )
        row["cumulative_battery_cashflow_inr"] = sum(
            battery_cf[:i + 1]
        )
        row["cumulative_combined_cashflow_inr"] = sum(
            combined_cf[:i + 1]
        )

    return {
        "assumptions": asdict(a),
        "grid_only": summarize_cashflows(
            [0.0] * (a.horizon_yr + 1), a
        ),
        "solar_only": pv,
        "incremental_battery": battery,
        "solar_plus_battery": combined,
        "cashflows": rows,
        "metadata": {
            "valuation_basis": "Unlevered incremental DCF",
            "grid_only_basis": "Zero incremental investment",
            "replacement_interval_yr": interval,
            "replacement_timing": "End of integer year",
            "residual_value_inr": 0,
            "taxes_included": False,
            "financing_in_npv": False,
            "dispatch_revenue_escalation": 0,
            "lcos_basis": (
                "Net battery CAPEX, maintenance, replacement "
                "and supplied charging opportunity cost"
            ),
            "irr_method": (
                "Unique sign-change cashflows only; "
                "otherwise null"
            ),
        },
    }
