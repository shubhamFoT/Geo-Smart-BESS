"""Incremental NPV thresholds. Monetary residual tolerance is 0.0001 INR."""
from math import inf, isfinite

TOL = 1e-4
KEYS = ("additional_support_inr", "installed_reduction_inr", "pack_subsidy",
        "pack_price_inr_kwh", "import_mult", "export_mult", "dispatch_inr_kwh")


def _answer(status, value=None, **details):
    return dict(status=status, value=value, **details)


def _threshold(value, residual):
    if abs(residual) > TOL or not isfinite(residual):
        raise ArithmeticError(f"Unresolved NPV residual {residual}")
    return _answer("threshold", value, residual_inr=residual)


def _tariff(engine, p, factor, base, key, check):
    """Scan every affine interval including the unbounded tail; no monotonicity assumption."""
    importing = key == "import_mult"
    pieces = []
    knots = {0.}
    floored = p.policy != "net_metering"
    for sign, (imports, exports) in zip((1, -1), engine._charges[p.policy][1:3]):
        for charge, credit in zip(imports, exports):
            m, b = ((charge, -credit * p.export_mult) if importing
                    else (-credit, charge * p.import_mult))
            pieces.append((sign, float(m), float(b)))
            if floored and m and -b / m > 0:
                knots.add(float(-b / m))

    def cost(x):
        return sum(s * (max(0., m*x+b) if floored else m*x+b) for s, m, b in pieces)

    fixed = base - factor * cost(getattr(p, key))
    points = sorted(knots)
    viable, signs = [], set()
    for left, right in zip(points, points[1:] + [inf]):
        mid = (left + right) / 2 if isfinite(right) else left + max(1., left)
        slope = factor * sum(s*m for s, m, b in pieces if not floored or m*mid + b > 0)
        value = fixed + factor * cost(left)
        if abs(slope) < 1e-10:
            if value >= -1e-6:
                viable.append((left, right))
            continue
        signs.add(slope > 0)
        root = left - value / slope
        lo, hi = (max(left, root), right) if slope > 0 else (left, min(right, root))
        if hi >= lo:
            viable.append((lo, hi))
    merged = []
    for lo, hi in viable:
        if merged and lo <= merged[-1][1] + 1e-12:
            merged[-1] = (merged[-1][0], hi)
        else:
            merged.append((lo, hi))
    details = dict(non_monotonic=len(signs) > 1,
                   viable_intervals=[(lo, hi if isfinite(hi) else None) for lo, hi in merged])
    if not merged:
        return _answer("infeasible", **details)
    x = merged[0][0] if importing else merged[-1][1]
    if not isfinite(x):
        return _answer("unbounded", **details)
    residual = check(key, x)
    if x == 0 and residual > TOL:
        return _answer("viable_at_zero", 0., **details)
    return dict(_threshold(x, residual), **details)


def break_even(engine, **changes):
    """Support is additional; rates, prices and multipliers are absolute thresholds."""
    r = engine.evaluate(**changes)
    if not engine.capacity:
        return {k: _answer("no_battery") for k in KEYS}
    p, a = engine.parameters(changes)
    inc, cap = r["incremental_battery"], r["capital"]
    base = inc["npv_inr"]
    interval = r["metadata"]["replacement_interval_yr"]

    def check(key, value):
        return engine.evaluate(**{**changes, key: value})["incremental_battery"]["npv_inr"]

    def weight(y):
        return (1-a.battery_benefit_degradation)**((y-1) % interval) / (1+a.discount_rate)**y

    years = range(1, a.horizon_yr + 1)
    revenue = sum(weight(y) for y in years) * inc["eligible_kwh"]
    tariff = sum(weight(y) * (1+a.tariff_escalation)**(y-1) for y in years)
    out = {key: _tariff(engine, p, tariff, base, key, check)
           for key in ("import_mult", "export_mult")}
    needed = max(0., -base)
    possible = needed <= cap["net_battery_inr"] + 1e-8
    for key in ("additional_support_inr", "installed_reduction_inr"):
        # Fixed absolute support and replacement schedule, only year-zero outlay changes.
        out[key] = (_answer("already_viable", 0.) if base >= 0 else
                    _threshold(needed, base+needed) if possible else _answer("infeasible"))
    pack = cap["pack_inr"]
    zero_sub = base - cap["pack_subsidy_inr"]
    if zero_sub >= 0:
        out["pack_subsidy"] = _answer("viable_at_zero", 0.)
    elif not pack or not possible or -zero_sub > pack:
        out["pack_subsidy"] = _answer("infeasible")
    else:
        x = -zero_sub / pack
        out["pack_subsidy"] = _threshold(x, check("pack_subsidy", x))

    zero_pay = base - revenue * p.dispatch_inr_kwh
    if zero_pay >= 0:
        out["dispatch_inr_kwh"] = _answer("viable_at_zero", 0.)
    elif not revenue:
        out["dispatch_inr_kwh"] = _answer("no_eligible_energy")
    else:
        x = -zero_pay / revenue
        out["dispatch_inr_kwh"] = _threshold(x, check("dispatch_inr_kwh", x))

    marginal = 1 - p.pack_subsidy
    if p.replacement_mult is None:
        marginal += sum(((1-a.replacement_cost_decline)/(1+a.discount_rate))**y
                        for y in range(interval, a.horizon_yr, interval))
    if not marginal:
        price = _answer("unbounded" if base >= 0 else "infeasible")
    else:
        max_pack = pack + base / marginal
        if max_pack < 0 or max_pack*(1-p.pack_subsidy) + cap["bos_inr"] < p.backup_inr - 1e-8:
            price = _answer("infeasible")
        else:
            unit = engine._case["pack_inr"]
            price = _threshold(max_pack / engine.capacity, check("pack_mult", max_pack / unit))
    out["pack_price_inr_kwh"] = price
    return out
