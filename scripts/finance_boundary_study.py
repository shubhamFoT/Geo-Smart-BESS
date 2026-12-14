"""Run with python -m scripts.finance_boundary_study."""
from time import perf_counter

from src.finance_boundary import periodic_run, terminal
from src.twin_api import TwinRequest, run_physics, twin


def study(req):
    start = perf_counter()
    _, _, history = periodic_run(req)
    elapsed = perf_counter() - start
    legacy, repeat = history[0], history[-1]
    _, previous = run_physics(req.model_copy(update={"year": req.year - 1}))
    warm, trace = run_physics(req, initial_state=terminal(previous), return_accounting=True)
    # Illustrative terminal inventory mark at flat retail value of usable AC energy.
    eta = twin.CATALOG["batteries"][req.battery_key]["rte"] ** 0.5
    mark = legacy["delta_kwh"] * eta * twin.TARIFFS[req.sector][req.city]["base_import_inr_kwh"]
    print(req.batt_kwh, req.pv_kwp, len(history), round(elapsed, 3), legacy, repeat,
          "legacy excess saving", repeat["bill_inr"] - legacy["bill_inr"],
          "marked excess", repeat["bill_inr"] - legacy["bill_inr"] + mark,
          "warm delta", terminal(trace)[0] - terminal(previous)[0],
          "warm excess", repeat["bill_inr"] - warm["accounting"]["bill_inr"])


if __name__ == "__main__":
    for capacity, pv in [(5.12, 3), (512, 0.1), (10000, 0.1), (512, 12)]:
        study(TwinRequest(batt_kwh=capacity, pv_kwp=pv))
