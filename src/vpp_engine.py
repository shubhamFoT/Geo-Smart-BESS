"""Geo-Smart BESS V4: cohort-based VPP feeder simulation."""

import importlib
import math
from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd

from src.workload import checkpoint

twin = importlib.import_module("src.03_physics_twin")


@dataclass
class VPPConfig:
    city: str = "jaipur"
    households: int = 30000
    solar_households: int = 10000
    battery_households: int = 10000
    monthly_kwh: float = 510.0
    pv_kwp: float = 3.0
    batt_kwh: float = 5.12
    battery_key: str = "lfp_tropic_max"
    panel_key: str = "mono_perc"
    reserve_pct: float = 20.0
    initial_soc_pct: float = 50.0
    independent_start: int = 18
    coordinated_start: int = 17
    dispatch_end: int = 22
    cohorts: int = 12
    seed: int = 42

    def validate(self):
        if self.city not in twin.CITIES:
            raise ValueError("Unsupported city")

        if not (
            0 <= self.battery_households
            <= self.solar_households
            <= self.households
        ):
            raise ValueError("Invalid household allocation")

        if not 1 <= self.households <= 1000000:
            raise ValueError("Invalid household count")

        if not 1 <= self.cohorts <= 48:
            raise ValueError("Invalid cohort count")

        if self.battery_key not in twin.CATALOG["batteries"]:
            raise ValueError("Unknown battery")

        if self.panel_key not in twin.CATALOG["panels"]:
            raise ValueError("Unknown solar panel")

        if not all(math.isfinite(x) for x in (
            self.monthly_kwh, self.pv_kwp,
            self.batt_kwh, self.reserve_pct,
            self.initial_soc_pct
        )):
            raise ValueError("Non-finite configuration")

        if self.monthly_kwh <= 0:
            raise ValueError("Consumption must be positive")

        if self.batt_kwh <= 0 or self.pv_kwp < 0:
            raise ValueError("Invalid system capacity")

        if not 0 <= self.reserve_pct <= 100:
            raise ValueError("Invalid reserve")

        if not 0 <= self.initial_soc_pct <= 100:
            raise ValueError("Invalid initial SOC")

        if not (
            0 <= self.coordinated_start
            <= self.independent_start
            < self.dispatch_end <= 24
        ):
            raise ValueError("Invalid dispatch window")


def allocate(total, count):
    q, r = divmod(total, count)
    return np.array(
        [q + int(i < r) for i in range(count)],
        dtype=float
    )


def build_population(weather, cfg):
    rng = np.random.default_rng(cfg.seed)
    city = twin.CITIES[cfg.city]

    groups = [
        ("battery", cfg.battery_households),
        ("solar", cfg.solar_households
         - cfg.battery_households),
        ("plain", cfg.households
         - cfg.solar_households)
    ]

    unit_pv = twin.compute_hourly_pv_kw(
        weather, city, cfg.panel_key, cfg.pv_kwp
    )

    population = []

    for kind, total in groups:
        for i, count in enumerate(
            allocate(total, cfg.cohorts)
        ):
            if count == 0:
                continue

            factor = rng.uniform(0.8, 1.2)

            profile = twin.SiteProfile(
                sector="residential",
                archetype="home_a" if i % 2 == 0
                else "home_b",
                monthly_kwh=cfg.monthly_kwh * factor,
                contract_kva=max(
                    5.0, cfg.monthly_kwh * factor / 100
                )
            )

            load, _ = twin.generate_hourly_load_and_outages(
                weather, profile, city, rng
            )

            pv = (
                unit_pv.copy()
                if kind != "plain"
                else np.zeros(len(weather))
            )

            population.append({
                "kind": kind,
                "count": count,
                "load": load,
                "pv": pv
            })

    return population


def peak_target(net_kw, available_kwh, power_kw):
    """Idealized energy-limited peak-shaving target."""
    net_kw = np.maximum(
        np.asarray(net_kw, dtype=float), 0
    )

    if len(net_kw) == 0:
        return 0.0

    lo = 0.0
    hi = float(net_kw.max())

    for _ in range(40):
        mid = (lo + hi) / 2

        required = np.minimum(
            np.maximum(net_kw - mid, 0),
            power_kw
        ).sum()

        if required > available_kwh:
            lo = mid
        else:
            hi = mid

    return hi


def reference_dispatch(weather, cfg, population, mode, *, audit=False, initial_state=None):
    n = len(weather)

    load = sum(
        g["load"] * g["count"]
        for g in population
    )

    pv = sum(
        g["pv"] * g["count"]
        for g in population
    )

    baseline = load - pv

    result = {
        "load_kw": load.copy(),
        "pv_kw": pv.copy(),
        "feeder_kw": baseline.copy(),
        "charge_kw": np.zeros(n),
        "discharge_kw": np.zeros(n),
        "stored_kwh": np.zeros(n),
        "soc_pct": np.zeros(n),
        "peak_pack_temp_c": np.zeros(n),
        "thermal_limited_units": np.zeros(n),
        "cold_locked_units": np.zeros(n),
        "target_kw": np.zeros(n)
    }

    result["initial_stored_kwh"] = 0.0

    if audit:
        result["available_kw"] = np.zeros(n)
        result["reserve_limited_units"] = np.zeros(n)
    if mode == "baseline" or cfg.battery_households == 0:
        return result

    batt = twin.CATALOG["batteries"][cfg.battery_key]
    th = twin._thermal_params(batt)

    eta = math.sqrt(batt["rte"])
    cap = cfg.batt_kwh
    pmax = cap * batt["max_c_rate"]
    modules = cap / twin.MODULE_KWH

    soc_min = cap * (1 - batt["dod"])

    reserve = max(
        soc_min, cap * cfg.reserve_pct / 100
    )

    t_lo = batt["t_derate_start_c"]
    t_hi = batt["t_cutoff_c"]

    groups = [
        g for g in population
        if g["kind"] == "battery"
    ]

    counts = np.array([g["count"] for g in groups])

    initial_soc = max(
        soc_min, cap * cfg.initial_soc_pct / 100
    )

    soc = np.full(len(groups), initial_soc)

    result["initial_stored_kwh"] = float(
        np.dot(soc, counts)
    )

    ambient = weather["temp_air"].to_numpy(dtype=float)
    hours = weather["hour"].to_numpy(dtype=int)

    days = pd.to_datetime(
        weather["timestamp"]
    ).dt.normalize().to_numpy()

    temperature = np.full(
        len(groups),
        ambient[0] - batt["pcm_offset_c"] + th["sd"]
    )

    if initial_state is not None:
        soc, temperature = (v.copy() for v in initial_state)
        result["initial_stored_kwh"] = float(soc @ counts)
    if audit:
        result["initial_state"] = (soc.copy(), temperature.copy())
        result["cohorts"] = {k: np.empty((n, len(groups))) for k in
                             ("soc", "temperature", "charge", "discharge")}

    target = 0.0
    target_day = None

    for t in range(n):
        hr = hours[t]
        t_eff = ambient[t] - batt["pcm_offset_c"]

        cold = ambient[t] < batt["t_low_charge_c"]

        derate = np.clip(
            (t_hi - temperature) / (t_hi - t_lo),
            0, 1
        )

        chg = np.zeros(len(groups))
        dis = np.zeros(len(groups))
        available = np.zeros(len(groups))

        limited = derate < 1

        for j, g in enumerate(groups):
            surplus = max(
                0.0, g["pv"][t] - g["load"][t]
            )

            if not cold:
                requested = min(
                    surplus,
                    pmax,
                    max(0.0, cap - soc[j]) / eta
                )

                scale = twin._guard_scale(
                    temperature[j],
                    t_eff,
                    requested / modules / eta,
                    th, t_hi
                )

                chg[j] = requested * scale * derate[j]
                limited[j] |= scale < 0.999999

            available[j] = min(
                pmax,
                max(0.0, soc[j] - reserve) * eta
            ) * derate[j]

            if chg[j] > 0:
                available[j] = 0.0

            scale = twin._guard_scale(
                temperature[j],
                t_eff,
                available[j] / modules / eta,
                th, t_hi
            )

            available[j] *= scale
            limited[j] |= scale < 0.999999

        if audit:
            result["available_kw"][t] = available @ counts
            result["reserve_limited_units"][t] = counts[soc <= reserve + 1e-9].sum()

        feeder_before = baseline[t] + np.dot(
            chg, counts
        )

        if mode == "independent":
            if cfg.independent_start <= hr < cfg.dispatch_end:
                for j, g in enumerate(groups):
                    deficit = max(
                        0.0, g["load"][t] - g["pv"][t]
                    )

                    dis[j] = min(
                        deficit, available[j]
                    )

        elif mode == "coordinated":
            if cfg.coordinated_start <= hr < cfg.dispatch_end:

                if target_day != days[t]:
                    mask = (
                        (days == days[t])
                        & (hours >= hr)
                        & (hours < cfg.dispatch_end)
                    )

                    energy = float(np.dot(
                        np.maximum(soc - reserve, 0) * eta,
                        counts
                    ))

                    target = peak_target(
                        baseline[mask],
                        energy,
                        pmax * counts.sum()
                    )

                    target_day = days[t]

                requested = max(
                    0.0, feeder_before - target
                )

                total_available = float(
                    np.dot(available, counts)
                )

                if total_available > 0:
                    dis = available * min(
                        1.0,
                        requested / total_available
                    )

                result["target_kw"][t] = target

        else:
            raise ValueError("Unknown dispatch mode")

        soc += eta * chg - dis / eta

        if np.any(soc < soc_min - 1e-8):
            raise RuntimeError("SOC lower bound violated")

        if np.any(soc > cap + 1e-8):
            raise RuntimeError("SOC upper bound violated")

        for j in range(len(groups)):
            temperature[j] = twin._thermal_step(
                temperature[j],
                t_eff,
                max(chg[j], dis[j]) / modules / eta,
                th
            )

        if audit:
            trace = result["cohorts"]
            trace["soc"][t] = soc
            trace["temperature"][t] = temperature
            trace["charge"][t] = chg
            trace["discharge"][t] = dis

        charge_total = float(np.dot(chg, counts))
        discharge_total = float(np.dot(dis, counts))

        result["charge_kw"][t] = charge_total
        result["discharge_kw"][t] = discharge_total

        result["feeder_kw"][t] = (
            baseline[t] + charge_total - discharge_total
        )

        result["stored_kwh"][t] = float(
            np.dot(soc, counts)
        )

        result["soc_pct"][t] = (
            100 * np.dot(soc, counts)
            / (cap * counts.sum())
        )

        result["peak_pack_temp_c"][t] = float(
            temperature.max()
        )

        result["thermal_limited_units"][t] = float(
            counts[limited].sum()
        )

        result["cold_locked_units"][t] = (
            float(counts.sum()) if cold else 0.0
        )

    return result



def simulate_dispatch(weather, cfg, population, mode, *, audit=False, initial_state=None, plan=None,
                      battery=None, correction=None):
    """Full resolution. Use contiguous hourly net-demand rows and scalar cohort states.

    Small NumPy operations inside the state recurrence cost more than the arithmetic.
    Keep the original thermal and guard routines, daily solver and float64 records.
    """
    result = reference_dispatch(weather, cfg, population, "baseline", audit=audit)
    if mode == "baseline" or not cfg.battery_households:
        return result
    if mode not in ("independent", "coordinated"):
        raise ValueError("Unknown dispatch mode")
    groups = [g for g in population if g["kind"] == "battery"]
    counts = [float(g["count"]) for g in groups]
    units = sum(counts)
    net = np.column_stack([g["load"]-g["pv"] for g in groups])
    ambient = weather.temp_air.to_numpy(dtype=float).tolist()
    hours = weather.hour.to_numpy(dtype=int).tolist()
    baseline = result["feeder_kw"]
    b = battery or twin.CATALOG["batteries"][cfg.battery_key]
    th = twin._thermal_params(b)
    cap = cfg.batt_kwh
    modules = cap/twin.MODULE_KWH
    eta = math.sqrt(b["rte"])
    pmax = cap*b["max_c_rate"]
    floor = cap*(1-b["dod"])
    reserve = max(floor, cap*cfg.reserve_pct/100)
    hi, lo = b["t_cutoff_c"], b["t_derate_start_c"]
    m = len(groups)
    soc = [max(floor, cap*cfg.initial_soc_pct/100)]*m
    temp = [ambient[0]-b["pcm_offset_c"]+th["sd"]]*m
    if initial_state is not None:
        soc, temp = (a.tolist() for a in initial_state)
    result["initial_stored_kwh"] = float(np.dot(soc, counts))
    if audit:
        result["initial_state"] = np.array(soc), np.array(temp)
        trace = result["cohorts"] = {k: np.empty(net.shape) for k in
                                     ("soc", "temperature", "charge", "discharge")}
    available, charge, discharge = [0.]*m, [0.]*m, [0.]*m
    guard, thermal = twin._guard_scale, twin._thermal_step
    for t, hour in enumerate(hours):
        if t % 168 == 0:
            checkpoint(f"{mode} · hour {t+1}/{len(hours)}")
        local = net[t].tolist()
        cold = ambient[t] < b["t_low_charge_c"]
        air = ambient[t]-b["pcm_offset_c"]
        charging = possible = limited = depleted = 0.
        for j, count in enumerate(counts):
            T = temp[j]
            derate = 1. if T <= lo else max(0., (hi-T)/(hi-lo))
            scale = 1.
            c = 0.
            if not cold and local[j] < 0 and soc[j] < cap:
                request = min(-local[j], pmax, (cap-soc[j])/eta)
                scale = guard(T, air, request/modules/eta, th, hi)
                c = request*scale*derate
            charge[j] = c
            charging += c*count
            a = min(pmax, (soc[j]-reserve)*eta)*derate if soc[j] > reserve and not c else 0.
            guard_d = guard(T, air, a/modules/eta, th, hi) if a else 1.
            available[j] = a*guard_d
            possible += count*available[j]
            if derate < 1 or min(scale, guard_d) < .999999:
                limited += count
            if soc[j] <= reserve+1e-9:
                depleted += count
        if audit:
            result["available_kw"][t] = possible
            result["reserve_limited_units"][t] = depleted

        fraction = 0.
        independent = mode == "independent" and cfg.independent_start <= hour < cfg.dispatch_end
        if mode == "coordinated" and cfg.coordinated_start <= hour < cfg.dispatch_end:
            if hour == cfg.coordinated_start or not t:
                energy = float(np.dot(np.maximum(np.asarray(soc)-reserve, 0)*eta, counts))
                if plan is None:
                    target = peak_target(baseline[t:t+cfg.dispatch_end-hour], energy, pmax*units)
                else:
                    schedule = plan(t, energy, pmax*units)
            if plan is not None:
                requested = schedule[hour-cfg.coordinated_start]
                if correction is not None:
                    requested = correction(t, requested, possible, baseline[t]+charging,
                                           sum(max(x-reserve, 0.)*eta*k for x, k in zip(soc, counts)))
                target = max(0., baseline[t]+charging-requested)
            result["target_kw"][t] = target
            if possible:
                fraction = min(1., max(0., baseline[t]+charging-target)/possible)

        # V4.2 only. Meet the aggregate setpoint from self-use first, then exports.
        if correction is not None and fraction:
            own = [min(max(x, 0.), a) for x, a in zip(local, available)]
            total = sum(x*k for x, k in zip(own, counts))
            due = fraction*possible
            self_share = min(1., due/total) if total else 0.
            spill = min(1., max(0., due-total)/(possible-total)) if possible > total else 0.
        stored = discharging = 0.
        for j, count in enumerate(counts):
            d = min(max(0., local[j]), available[j]) if independent else available[j]*fraction
            if correction is not None and fraction:
                d = own[j]*self_share+(available[j]-own[j])*spill
            discharge[j] = d
            discharging += d*count
            c = charge[j]
            soc[j] += eta*c-d/eta
            if not floor-1e-8 <= soc[j] <= cap+1e-8:
                raise ArithmeticError("SOC out of bounds")
            stored += soc[j]*count
            temp[j] = thermal(temp[j], air, max(c, d)/modules/eta, th)
        if audit:
            trace["soc"][t], trace["temperature"][t] = soc, temp
            trace["charge"][t], trace["discharge"][t] = charge, discharge
        result["charge_kw"][t] = charging
        result["discharge_kw"][t] = discharging
        baseline[t] += charging-discharging
        result["stored_kwh"][t] = stored
        result["soc_pct"][t] = 100*stored/(cap*units)
        result["peak_pack_temp_c"][t] = max(temp)
        result["thermal_limited_units"][t] = limited
        result["cold_locked_units"][t] = units if cold else 0.
    return result


def summarize(result, baseline_peak):
    feeder = result["feeder_kw"]
    peak = float(max(0, feeder.max()))

    ramp = (
        float(np.abs(np.diff(feeder)).max())
        if len(feeder) > 1 else 0.0
    )

    return {
        "peak_import_mw": peak / 1000,
        "peak_reduction_pct": (
            100 * (baseline_peak - peak) / baseline_peak
            if baseline_peak > 0 else 0.0
        ),
        "maximum_ramp_mw_per_hour": ramp / 1000,
        "grid_import_mwh": float(
            np.maximum(feeder, 0).sum() / 1000
        ),
        "grid_export_mwh": float(
            np.maximum(-feeder, 0).sum() / 1000
        ),
        "battery_charge_mwh": float(
            result["charge_kw"].sum() / 1000
        ),
        "battery_discharge_mwh": float(
            result["discharge_kw"].sum() / 1000
        ),
        "peak_pack_temp_c": float(
            result["peak_pack_temp_c"].max()
        ),
        "final_soc_pct": float(
            result["soc_pct"][-1]
        )
    }


def simulate_vpp(weather, cfg):
    cfg.validate()

    if len(weather) == 0:
        raise ValueError("Weather data is empty")

    timestamps = pd.to_datetime(weather["timestamp"])

    if not timestamps.diff().iloc[1:].eq(
        pd.Timedelta(hours=1)
    ).all():
        raise ValueError("Weather must be hourly-contiguous")

    population = build_population(weather, cfg)

    scenarios = {
        mode: simulate_dispatch(
            weather, cfg, population, mode
        )
        for mode in (
            "baseline", "independent", "coordinated"
        )
    }

    base_peak = float(max(
        0, scenarios["baseline"]["feeder_kw"].max()
    ))

    return {
        "configuration": asdict(cfg),
        "metadata": {
            "model": "Representative household cohorts",
            "weather": "Repository historical archive",
            "load": "Synthetic residential archetypes",
            "controller": "Ideal-forecast peak-shaving heuristic",
            "time_step_hours": 1,
            "timezone": "Asia/Kolkata",
            "grid_connected": True,
            "network_power_flow": False,
            "hardware_validated": False,
            "battery_export_assumed": True,
            "outages_modelled": False,
            "cohort_count": len(population)
        },
        "installed_storage_mwh": (
            cfg.battery_households * cfg.batt_kwh / 1000
        ),
        "timestamp": timestamps.astype(str).tolist(),
        "summary": {
            mode: summarize(result, base_peak)
            for mode, result in scenarios.items()
        },
        "scenarios": {
            mode: {
                key: value.tolist()
                if isinstance(value, np.ndarray)
                else value
                for key, value in result.items()
            }
            for mode, result in scenarios.items()
        }
    }
