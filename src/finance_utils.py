"""
Financial valuation utilities for Geo-Smart BESS.
Computes 11-year NPV (8% discount, 3% tariff escalation, 0.5%/yr PV degradation,
thermal battery replacement), bisection IRR (%), and 10-year 7% EMI neutrality.
"""
from typing import Optional


def calc_irr_pct(
    cfs: list[float],
    lo: float = -0.5,
    hi: float = 3.0,
    iters: int = 80,
) -> Optional[float]:
    def npv_at(r: float) -> float:
        return sum(c / ((1.0 + r) ** t) for t, c in enumerate(cfs))

    f_lo, f_hi = npv_at(lo), npv_at(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if npv_at(mid) * f_lo <= 0:
            hi = mid
        else:
            lo = mid
            f_lo = npv_at(lo)
    return round(0.5 * (lo + hi) * 100.0, 2)


def evaluate_project_finance(
    net_capex_inr: float,
    annual_saving_p50_inr: float,
    batt_kwh: float,
    battery_key: str,
    catalog: dict,
    est_batt_life_yr: float = 11.0,
    horizon_yr: int = 11,
    discount_rate: float = 0.08,
    tariff_esc: float = 0.03,
    pv_deg: float = 0.005,
    om_frac: float = 0.01,
    loan_rate: float = 0.07,
    loan_yr: int = 10,
    loan_ltv: float = 0.90,
) -> dict:
    net_capex = max(1000.0, float(net_capex_inr))
    batt_info = catalog.get("batteries", {}).get(battery_key, {})
    unit_pack = float(batt_info.get("pack_capex_inr_per_kwh", 10254.0))
    repl_yr = max(2, int(round(est_batt_life_yr))) if est_batt_life_yr < horizon_yr else None

    cfs = [-net_capex]
    for y in range(1, horizon_yr + 1):
        sav = float(annual_saving_p50_inr) * ((1.0 - pv_deg) ** (y - 1)) * ((1.0 + tariff_esc) ** (y - 1))
        om = om_frac * net_capex * ((1.0 + tariff_esc) ** (y - 1))
        repl = (batt_kwh * unit_pack * ((1.0 - 0.04) ** y)) if (repl_yr is not None and y == repl_yr) else 0.0
        cfs.append(sav - om - repl)

    npv = sum(c / ((1.0 + discount_rate) ** t) for t, c in enumerate(cfs))
    irr_pct = calc_irr_pct(cfs)

    principal = net_capex * loan_ltv
    r_m = loan_rate / 12.0
    n_m = loan_yr * 12
    emi = principal * r_m * ((1.0 + r_m) ** n_m) / (((1.0 + r_m) ** n_m) - 1.0)
    monthly_saving = float(annual_saving_p50_inr) / 12.0

    return {
        "npv_11yr_inr": round(npv, 0),
        "irr_pct": irr_pct,
        "monthly_emi_inr": round(emi, 0),
        "monthly_saving_inr": round(monthly_saving, 0),
        "emi_neutral": monthly_saving >= emi,
    }
