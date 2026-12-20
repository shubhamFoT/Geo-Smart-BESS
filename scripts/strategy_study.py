"""Produce paired operating evidence. No fitting or contract guarantees."""
import json
from src.predictive import Strategy, predictive


def study():
    results = {}
    for name, forecast, config, event in [
        ("combined", "combined", {}, {}), ("oracle", "perfect", {}, {}),
        ("demand", "demand", {}, {}), ("solar", "solar", {}, {}),
        ("2024", "combined", {"year": 2024}, {}), ("2023", "combined", {"year": 2023}, {}),
        ("more_storage", "combined", {"batt_kwh": 7.68}, {}),
        ("more_reserve", "combined", {"reserve_pct": 50.}, {}),
        ("less_pv", "combined", {"pv_kwp": 2.}, {}),
        ("earlier", "combined", {}, {"start": 19, "end": 21}),
        ("hot_pack", "combined", {"battery_key": "nmc_generic"}, {}),
    ]:
        request = Strategy(forecast=forecast, fleet=config, event=event, terms=dict(energy_inr_kwh=1.6))
        r = predictive(request)
        row = results[name] = dict(forecast=forecast, fleet_overrides=config, event_overrides=event,
                                  opening_mean_kwh=r["opening_mean_kwh"], net_mae_kw=r["forecast_mae_kw"])
        for mode in ("original", "optimized"):
            case = r[mode]
            s = case["service"]
            screen = r["peak_screen"][mode]["result"]
            row[mode] = dict(eligible_mwh=s["eligible_kwh"]/1000, delivery=s["performance"],
                             full=s["full_delivery_events"], first_pass=case["initial_state_replay"]["performance"],
                             peak_mw=case["comparison"]["coordinated"]["peak_import_mw"],
                             thermal_unit_hours=s["timing"]["coordinated"]["thermal_limit_unit_hours"],
                             peak_min_pu=min(screen["voltage_pu"]) if screen["converged"] else None,
                             ratings=case["ratings"], npv=case["npv"], feasibility=case["limits"]["status"])
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    study()
