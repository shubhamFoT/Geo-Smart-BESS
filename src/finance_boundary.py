"""Periodic battery boundary for a repeated historical year."""
from src.twin_api import run_physics, twin


def terminal(trace):
    return float(trace.soc_kwh.iloc[-1]), float(trace.pack_temp_c.iloc[-1])


def periodic_run(req, runner=run_physics):
    """Iterate annual map, bracketing SOC for slow drift. Fail closed on non-convergence."""
    lo = req.batt_kwh * (1 - twin.CATALOG["batteries"][req.battery_key]["dod"])
    hi = req.batt_kwh
    state = None
    history = []
    for i in range(40):
        annual, trace = runner(req, return_accounting=True, initial_state=state)
        end, temp = terminal(trace)
        start = state[0] if state else req.batt_kwh / 2
        delta = end - start
        dt = temp - state[1] if state else None
        history.append(dict(start_kwh=start, end_kwh=end, delta_kwh=delta,
                            delta_c=dt, discharge_kwh=float(trace.discharge_kw.sum()),
                            bill_inr=annual["accounting"]["bill_inr"]))
        if dt is not None and abs(delta) <= 1e-7 and abs(dt) <= 1e-6:
            return annual, trace, history
        if delta > 1e-7:
            lo = start
        elif delta < -1e-7:
            hi = start
        # Jump toward the fixed point for large, slowly drifting stores.
        if i >= 2 and abs(delta) > 1e-7 and abs(delta) < (hi - lo) / 2:
            end = (lo + hi) / 2
        state = end, temp
    raise ArithmeticError("Annual battery state did not converge in 40 passes")
