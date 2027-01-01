"""
Module 03: Coupled hourly PV (pvlib) + Electro-Thermal BESS + Tariff & Economics Twin
Supports both Residential (Home A/B) and Industrial (C&I kVA + ToD + DG) deployments.
"""
import json
import math
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd
import pvlib

from importlib import import_module

ROOT = Path(__file__).resolve().parents[1]
CITIES = json.loads((ROOT / "configs" / "cities.json").read_text())
TARIFFS = json.loads((ROOT / "configs" / "tariffs_2026_11.json").read_text())
CATALOG = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())

load_mod = import_module("src.02_load_synth" if __package__ else "02_load_synth")
SiteProfile = load_mod.SiteProfile
SEASON_MAP = load_mod.SEASON_MAP
generate_hourly_load_and_outages = load_mod.generate_hourly_load_and_outages


@dataclass
class DesignSpec:
    city: str
    panel_key: str               # "mono_perc" or "topcon_bifacial"
    pv_kwp: float
    battery_key: str             # "nmc_generic", "lfp_tropic_max", "climate_flex_ip65", "climate_flex_naion"
    batt_kwh: float
    policy_regime: str = "net_billing"   # residential: "net_metering" | "tod_only" | "net_billing"; industry: "ci_tod_kva"
    dispatch_start_hr: int = 18
    include_dispatch_pay: bool = False
    include_backup_credit: bool = False
    subsidy_pct: float = 0.0     # Battery subsidy fraction (0.0 to 0.50)
    dg_cost_override: float | None = None
    critical_pct: float = 0.8   # share of load kept alive in outages; the rest is shed
    reserve_pct: float = 0.0  # additional minimum SOC outside outages, percent of nameplate


def compute_hourly_pv_kw(weather_df: pd.DataFrame, city_cfg: dict, panel_key: str, pv_kwp: float, *, azimuth=180., rear_gain=None, reference_temperature=False) -> np.ndarray:
    """Compute hourly AC PV output (kW) using pvlib POA transposition + SAPM cell temp + seasonal soiling."""
    if pv_kwp <= 0:
        return np.zeros(len(weather_df), dtype=float)

    panel = CATALOG["panels"][panel_key]
    times = pd.DatetimeIndex(weather_df["timestamp"]).tz_localize("Asia/Kolkata")
    loc = pvlib.location.Location(city_cfg["lat"], city_cfg["lon"], tz="Asia/Kolkata", altitude=city_cfg["altitude_m"])
    solpos = loc.get_solarposition(times)

    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=city_cfg["default_tilt"],
        surface_azimuth=azimuth,
        solar_zenith=solpos["apparent_zenith"],
        solar_azimuth=solpos["azimuth"],
        dni=weather_df["dni"].to_numpy(),
        ghi=weather_df["ghi"].to_numpy(),
        dhi=weather_df["dhi"].to_numpy(),
        model="isotropic",
    )
    poa_global = np.clip(poa["poa_global"].to_numpy(dtype=float), 0.0, None)
    # Retain catalogue defaults for historic calls. Rear irradiance depends on layout.
    gain = panel["bifacial_gain"] if rear_gain is None else rear_gain
    if not (0 <= gain <= 1 and 0 <= azimuth <= 360):
        raise ValueError("Invalid array geometry")
    poa_eff = poa_global * (1.0 + gain)

    # Seasonal dust/soiling factor
    months = weather_df["month"].to_numpy()
    soiling = np.array([city_cfg["soiling_by_season"][SEASON_MAP[m]] for m in months])
    poa_eff = poa_eff * (1.0 - soiling)

    sapm_params = pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][panel["sapm_mount"]]
    t_cell = pvlib.temperature.sapm_cell(
        poa_global=poa_eff,
        temp_air=weather_df["temp_air"].to_numpy(dtype=float),
        wind_speed=weather_df["wind_speed"].to_numpy(dtype=float),
        **sapm_params,
    )

    p_dc_w = pvlib.pvsystem.pvwatts_dc(
        effective_irradiance=poa_eff,
        temp_cell=25. if reference_temperature else t_cell,
        pdc0=pv_kwp * 1000.0,
        gamma_pdc=panel["gamma_pdc_per_c"],
    )
    p_ac_w = pvlib.inverter.pvwatts(pdc=p_dc_w, pdc0=pv_kwp * 1050.0, eta_inv_nom=0.965)
    return np.clip(np.asarray(p_ac_w, dtype=float) / 1000.0, 0.0, pv_kwp)


def pm_surya_ghar_pv_subsidy(pv_kwp: float, sector: str) -> float:
    """Illustrative PM Surya Ghar schedule, eligibility unverified: Rs 30k/kW up to 2 kW, Rs 18k for 3rd kW, cap Rs 78,000."""
    if sector != "residential" or pv_kwp <= 0:
        return 0.0
    if pv_kwp <= 2.0:
        return 30000.0 * pv_kwp
    return min(78000.0, 60000.0 + 18000.0 * (pv_kwp - 2.0))


MODULE_KWH = 5.12   # one thermal module = 5.12 kWh, 51.2 V, 100 Ah


def _thermal_params(batt: dict) -> dict:
    return dict(
        rth=float(batt.get("rth_k_per_w", 0.341)),      # K/W per module, calibrated so uncurbed peak = deck value at 45 C
        c=float(batt.get("c_j_per_k", 30000.0)),        # J/K per module
        rint=float(batt.get("rint_ohm", 0.15)),         # ohm per module
        v=float(batt.get("v_nom", 51.2)),
        sd=float(batt.get("start_offset_c", 0.0)),
    )


def _thermal_step(T: float, t_eff: float, p_mod_kw: float, th: dict) -> float:
    """Exact 1-hour solution of C dT/dt = Q - (T - T_eff)/Rth with Q = (P*1000/V)^2 * R_int."""
    q = (p_mod_kw * 1000.0 / th["v"]) ** 2 * th["rint"]
    tinf = t_eff + q * th["rth"]
    return tinf + (T - tinf) * math.exp(-3600.0 / (th["rth"] * th["c"]))


def _guard_scale(T: float, t_eff: float, p_mod_kw: float, th: dict, t_hi: float) -> float:
    """Largest power scale s in [0,1] such that end-of-hour cell temperature stays <= t_hi (sub-hour BMS guard)."""
    if p_mod_kw <= 0.0:
        return 1.0
    if T >= t_hi:
        return 0.0
    if _thermal_step(T, t_eff, p_mod_kw, th) <= t_hi:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(10):
        mid = 0.5 * (lo + hi)
        if _thermal_step(T, t_eff, p_mod_kw * mid, th) > t_hi:
            hi = mid
        else:
            lo = mid
    return lo


def evening_stress(battery_key: str, t_amb: float, demand_kwh: float = 4.20, pack_kwh: float = 5.12) -> dict:
    """One-day stress duty for the dashboard Stress Lab:
    solar charge 09-15 h, discharge 18-22 h, hourly thermal state, BMS derate f=(60-T)/10 multiplies discharge power."""
    batt = CATALOG["batteries"][battery_key]
    th = _thermal_params(batt)
    eta = math.sqrt(batt["rte"])
    usable = pack_kwh * batt["dod"]
    pmax = pack_kwh * batt["max_c_rate"]
    t_lo = batt["t_derate_start_c"]
    t_hi = batt["t_cutoff_c"]
    t_eff = t_amb - batt["pcm_offset_c"]
    T = t_eff + th["sd"]
    target = min(demand_kwh, usable * eta)
    if t_amb < batt["t_low_charge_c"]:
        return dict(pct=0.0, kwh=0.0, peak_t=round(t_eff, 1), blocked=True, target=round(target, 2))
    n_mod = pack_kwh / MODULE_KWH
    w_c = {h: max(0.0, math.sin(math.pi * (h + 0.5 - 6) / 12)) ** 1.3 for h in range(9, 15)}
    w_d = {h: 0.5 + 0.9 * math.exp(-(((h + 0.5) - 20) / 2.2) ** 2) for h in range(18, 22)}
    sc, sd_ = sum(w_c.values()), sum(w_d.values())
    soc = 0.0
    delivered = 0.0
    peak = T
    for h in range(24):
        f = 1.0 if T <= t_lo else (0.0 if T >= t_hi else (t_hi - T) / (t_hi - t_lo))
        pc = pd_ = 0.0
        if h in w_c:
            pc = min((usable / eta) * w_c[h] / sc, pmax, (usable - soc) / eta)
        elif h in w_d:
            pd_ = min(target * w_d[h] / sd_, soc * eta) * f
        s = _guard_scale(T, t_eff, max(pc, pd_) / n_mod / eta, th, t_hi)
        pc *= s
        pd_ *= s
        soc = min(max(soc + eta * pc - pd_ / eta, 0.0), usable)
        delivered += pd_
        T = _thermal_step(T, t_eff, max(pc, pd_) / n_mod / eta, th)
        peak = max(peak, T)
    return dict(pct=round(100.0 * delivered / target, 1), kwh=round(delivered, 2), peak_t=round(peak, 1), blocked=False, target=round(target, 2))



def estimate_pack_life(city_cfg, battery_key, total_cycles_yr, mean_temp_c, *, battery=None):
    """Shared calendar and cycle fade approximation for an installed pack."""
    batt = battery if battery is not None else CATALOG["batteries"][battery_key]
    mean_t_k = float(mean_temp_c) + 273.15
    ref_t_k = 25.0 + 273.15
    accel = float(np.exp(batt["arrhenius_ea_over_r"] * (1.0 / ref_t_k - 1.0 / mean_t_k)))
    if city_cfg["climate_zone"] in ("humid_monsoon", "northeast_humid", "warm_humid_coastal", "west_coast_monsoon") and battery_key != "climate_flex_ip65":
        accel *= 1.35  # Coastal / NE / Konkan humidity ingress ageing penalty for non-IP65 enclosures
    if city_cfg["climate_zone"] == "cold_desert" and batt["t_low_charge_c"] >= 0.0:
        accel *= 1.45  # Sub-zero Li-plating & cold-lockout wear penalty for unheated Li-ion in Ladakh
    if city_cfg["climate_zone"] == "sub_himalayan_cold" and batt["t_low_charge_c"] >= 0.0:
        accel *= 1.22  # Winter night cold-charge derating/wear penalty in sub-Himalayan foothills
    eff_cycles = batt["rated_cycles"] / max(1.0, accel)
    cycle_fade = 0.2 * total_cycles_yr / max(eff_cycles, 1.0)
    cal_fade = float(batt.get("calendar_fade_per_yr", 0.01)) * max(1.0, accel)
    return float(min(15.0, 0.2 / max(cycle_fade + cal_fade, 1e-6)))


def settle_bank(month, net_kwh, bank_kwh, base_rate, exp_rate):
    """Forward-only monthly credit bank with December surplus settlement."""
    balance = net_kwh - bank_kwh
    bank_kwh = max(0.0, -balance)
    bill = max(0.0, balance) * base_rate
    if month == 12:
        bill -= bank_kwh * exp_rate
    return bill, bank_kwh


def simulate_year(
    weather_year_df: pd.DataFrame,
    profile: SiteProfile,
    spec: DesignSpec,
    rng: np.random.Generator,
    return_telemetry: bool = False,
    *, return_accounting: bool = False, initial_state=None, pv_per_kwp=None,
    campus_load=None, inverter_kw=None, campus_site=None, campus_tariff=None,
) -> dict:
    """Runs a full-year hourly electro-thermal + economic simulation and returns KPIs + monthly/seasonal tables."""
    city_cfg = campus_site or CITIES[spec.city]
    panel = CATALOG["panels"][spec.panel_key]
    batt = CATALOG["batteries"][spec.battery_key]
    tariff = campus_tariff or TARIFFS[profile.sector][spec.city]

    if pv_per_kwp is None:
        pv_kw = compute_hourly_pv_kw(weather_year_df, city_cfg, spec.panel_key, spec.pv_kwp)
    else:
        if pv_per_kwp.shape != (len(weather_year_df),):
            raise ValueError("PV profile must match weather hours")
        pv_kw = pv_per_kwp * spec.pv_kwp
    if campus_load is None:
        load_kw, outage = generate_hourly_load_and_outages(weather_year_df, profile, city_cfg, rng)
    else:
        load_kw = np.asarray(campus_load, dtype=float)
        if load_kw.shape != pv_kw.shape or not np.isfinite(load_kw).all() or np.any(load_kw < 0):
            raise ValueError("Invalid campus load")
        outage = np.zeros(len(load_kw), dtype=bool)  # grid-connected campus study

    n = len(weather_year_df)
    hours = weather_year_df["hour"].to_numpy()
    months = weather_year_df["month"].to_numpy()
    temps = weather_year_df["temp_air"].to_numpy(dtype=float)

    # Battery state parameters
    cap_kwh = float(spec.batt_kwh)
    dod = batt["dod"]
    soc_min = cap_kwh * (1.0 - dod)
    soc_max = cap_kwh
    soc = cap_kwh * 0.50 if cap_kwh > 0 else 0.0
    rte_sqrt = float(np.sqrt(batt["rte"]))
    max_p_kw = cap_kwh * batt["max_c_rate"]
    if inverter_kw is not None:
        if not math.isfinite(inverter_kw) or inverter_kw < 0:
            raise ValueError("Invalid inverter limit")
        max_p_kw = min(max_p_kw, inverter_kw)
    peak_set = set(tariff["peak_hours"])
    solar_set = set(tariff["solar_hours"])

    # v3.2: dynamic thermal state (replaces static ambient + rise proxy) and critical-load share
    t_lo = float(batt["t_derate_start_c"])
    t_hi = float(batt["t_cutoff_c"])
    th = _thermal_params(batt)
    n_mod = cap_kwh / MODULE_KWH if cap_kwh > 0 else 1.0
    T = float(temps[0]) - batt["pcm_offset_c"] + th["sd"]
    if initial_state is not None:
        soc, T = initial_state
        if not (soc_min - 1e-9 <= soc <= soc_max + 1e-9 and math.isfinite(T)):
            raise ValueError("Invalid initial battery energy or temperature")
    crit = float(np.clip(getattr(spec, "critical_pct", 0.8), 0.1, 1.0))

    # Hourly arrays for monthly/seasonal accounting
    grid_import = np.zeros(n)
    grid_export = np.zeros(n)
    batt_disch = np.zeros(n)
    eve_disch = np.zeros(n)
    dg_kwh = np.zeros(n)
    unserved_kwh = np.zeros(n)
    pack_temp = np.zeros(n)
    derate_hours = 0

    # === V4 OPTIONAL HOURLY TELEMETRY ===
    _trace = None
    if return_telemetry:
        _trace = {
            key: np.zeros(n, dtype=float)
            for key in (
                "soc_kwh",
                "charge_kw",
                "thermal_derate",
                "guard_scale",
                "cold_lockout",
                "curtailed_pv_kw",
            )
        }

    # Industry monthly peak kVA tracking (baseline vs with BESS)
    pf = tariff.get("power_factor", 0.92)
    peak_target_kw = np.percentile(load_kw, 82) if profile.sector == "industry" else 0.0

    for t in range(n):
        hr = int(hours[t])
        t_amb = float(temps[t])
        pv = float(pv_kw[t])
        ld = float(load_kw[t])
        is_out = bool(outage[t])
        t_eff_amb = t_amb - batt["pcm_offset_c"]

        # BMS derate from CURRENT cell temperature (50 C -> 60 C); multiplies discharge power
        if T >= t_hi:
            derate = 0.0
        elif T <= t_lo:
            derate = 1.0
        else:
            derate = (t_hi - T) / (t_hi - t_lo)
        if derate < 1.0 and cap_kwh > 0:
            derate_hours += 1

        charge_allowed = (t_amb >= batt["t_low_charge_c"])
        p_avail_disch = max_p_kw
        p_avail_chg = max_p_kw if charge_allowed else 0.0
        reserve_kwh = soc_min + (0.15 * cap_kwh * dod if SEASON_MAP[int(months[t])] == "monsoon" else 0.0)

        reserve_kwh = max(reserve_kwh, cap_kwh * spec.reserve_pct / 100)
        chg_req = dis_req = 0.0
        need = 0.0
        deficit = 0.0
        if is_out:
            crit_load = ld * crit
            need = max(0.0, crit_load - pv)          # only critical share is served; rest is shed
            if cap_kwh > 0:
                avail_e = max(0.0, soc - soc_min) * rte_sqrt
                dis_req = min(need, p_avail_disch, avail_e) * derate
                if pv > crit_load:
                    chg_req = min(pv - crit_load, p_avail_chg, max(0.0, soc_max - soc) / rte_sqrt)
        else:
            net = pv - ld
            if cap_kwh > 0:
                if net > 0:
                    chg_req = min(net, p_avail_chg, max(0.0, soc_max - soc) / rte_sqrt)
                else:
                    deficit = -net
                    should_disch = False
                    if profile.sector == "residential":
                        if hr >= spec.dispatch_start_hr and hr <= 21:
                            should_disch = True
                    else:
                        if (hr in peak_set) or (deficit > peak_target_kw):
                            should_disch = True
                    if should_disch:
                        avail_e = max(0.0, soc - reserve_kwh) * rte_sqrt
                        target_dis = deficit if profile.sector == "residential" else (
                            deficit if hr in peak_set else max(0.0, deficit - peak_target_kw)
                        )
                        dis_req = min(target_dis, p_avail_disch, avail_e) * derate

        # Hourly thermal guard: never let end-of-hour cell temperature exceed cut-off
        chg, dis = chg_req, dis_req
        s_ = 1.0
        if cap_kwh > 0 and (chg_req > 0 or dis_req > 0):
            s_ = _guard_scale(T, t_eff_amb, max(chg_req, dis_req) / n_mod / rte_sqrt, th, t_hi)
            chg, dis = chg_req * s_, dis_req * s_
        if chg > 0:
            soc += chg * rte_sqrt
        if dis > 0:
            soc -= dis / rte_sqrt

        if is_out:
            rem = max(0.0, need - dis)
            if profile.sector == "industry":
                dg_kwh[t] = rem
            else:
                unserved_kwh[t] = rem
        else:
            net = pv - ld
            if net > 0:
                grid_export[t] = max(0.0, net - chg)
            else:
                grid_import[t] = max(0.0, -net - dis)
                if hr in peak_set:
                    eve_disch[t] = dis
        batt_disch[t] = dis

        if return_telemetry:
            _trace["soc_kwh"][t] = soc
            _trace["charge_kw"][t] = chg
            _trace["thermal_derate"][t] = (
                derate if cap_kwh > 0 else 1.0
            )
            _trace["guard_scale"][t] = s_
            _trace["cold_lockout"][t] = (
                cap_kwh > 0 and not charge_allowed
            )
            _trace["curtailed_pv_kw"][t] = (
                max(0.0, pv - ld * crit - chg)
                if is_out else 0.0
            )
        if cap_kwh > 0:
            T = _thermal_step(T, t_eff_amb, max(chg, dis) / n_mod / rte_sqrt, th)
            pack_temp[t] = T
        else:
            pack_temp[t] = t_amb

    # Effective pack life: cycle fade + calendar fade, Arrhenius-accelerated by mean cell temp + 11-zone environmental multipliers
    total_cycles_yr = (batt_disch.sum() / (cap_kwh * dod)) if cap_kwh > 0 else 0.0
    est_life_yr = estimate_pack_life(
        city_cfg, spec.battery_key, total_cycles_yr, np.mean(pack_temp)
    ) if cap_kwh > 0 else 25.0

    # --- Monthly & Seasonal Billing ---
    monthly_rows = []
    billing = []
    total_base_bill = 0.0
    total_new_bill = 0.0
    total_dispatch_inc = 0.0
    bank_kwh = 0.0

    for m in range(1, 13):
        idx = (months == m)
        m_hrs = hours[idx]
        m_load = load_kw[idx]
        m_pv = pv_kw[idx]
        m_imp = grid_import[idx]
        m_exp = grid_export[idx]
        m_eve = eve_disch[idx]
        m_out = outage[idx]
        m_dg = dg_kwh[idx]

        if profile.sector == "residential":
            base_rate = tariff["base_import_inr_kwh"]
            exp_rate = tariff["export_net_billing_inr_kwh"]
            # Hourly import tariff under ToD vs flat
            hr_rates = np.full(len(m_hrs), base_rate)
            if spec.policy_regime == "tod_only":
                for i, h in enumerate(m_hrs):
                    if h in solar_set:
                        hr_rates[i] = base_rate * (1.0 - tariff["tod_solar_discount"])
                    elif h in peak_set:
                        hr_rates[i] = base_rate * (1.0 + tariff["tod_peak_surcharge"])

            base_bill = float(np.sum(m_load[~m_out] * hr_rates[~m_out]))

            if spec.policy_regime == "net_metering":
                net_kwh = float(m_imp.sum() - m_exp.sum())
                new_bill, bank_kwh = settle_bank(m, net_kwh, bank_kwh, base_rate, exp_rate)
            elif spec.policy_regime == "tod_only":
                new_bill = max(0.0, float(np.sum(m_imp * hr_rates) - np.sum(m_exp * base_rate * (1.0 - tariff["tod_solar_discount"]))))
            else:  # net_billing
                new_bill = max(0.0, float(m_imp.sum() * base_rate - m_exp.sum() * exp_rate))

            disp_pay = (
                float(m_eve.sum()) * tariff["dispatch_payment_inr_kwh"] * tariff["homeowner_dispatch_share"]
                if (spec.include_dispatch_pay and cap_kwh > 0) else 0.0
            )
            sub_fee = (tariff["subscription_inr_yr"] / 12.0) if cap_kwh > 0 else 0.0
            saving = (base_bill - new_bill) + disp_pay - sub_fee

        else:
            # Industry: ToD energy + kVA max demand charge + diesel (DG) offset
            hr_rates = np.full(len(m_hrs), tariff["base_import_inr_kwh"])
            for i, h in enumerate(m_hrs):
                if h in solar_set:
                    hr_rates[i] = tariff["tod_solar_inr_kwh"]
                elif h in peak_set:
                    hr_rates[i] = tariff["tod_peak_inr_kwh"]

            base_dg = float(m_load[m_out].sum()) * crit * (spec.dg_cost_override if spec.dg_cost_override is not None else tariff["dg_cost_inr_kwh"])
            base_kva = float(m_load[~m_out].max() / pf) if np.any(~m_out) else 0.0
            base_bill = float(np.sum(m_load[~m_out] * hr_rates[~m_out])) + base_kva * tariff["demand_charge_inr_kva_mo"] + base_dg

            new_kva = float(m_imp.max() / pf) if len(m_imp) > 0 else 0.0
            new_dg = float(m_dg.sum()) * (spec.dg_cost_override if spec.dg_cost_override is not None else tariff["dg_cost_inr_kwh"])
            new_bill = max(0.0, float(np.sum(m_imp * hr_rates) - m_exp.sum() * tariff["export_inr_kwh"])) + new_kva * tariff["demand_charge_inr_kva_mo"] + new_dg

            disp_pay = 0.0
            saving = base_bill - new_bill

        if return_accounting:
            industrial = profile.sector == "industry"
            billing.append({
                "month": m,
                "import_kwh": float(m_imp.sum()),
                "export_kwh": float(m_exp.sum()),
                "import_charge_inr": float(np.sum(m_imp * hr_rates)),
                "demand_inr": new_kva * tariff["demand_charge_inr_kva_mo"] if industrial else 0.0,
                "diesel_inr": new_dg if industrial else 0.0,
                "subscription_inr": 0.0 if industrial else sub_fee,
                "bill_inr": new_bill,
            })

        total_base_bill += base_bill
        total_new_bill += new_bill
        total_dispatch_inc += disp_pay

        monthly_rows.append({
            "month": m,
            "season": SEASON_MAP[m],
            "pv_kwh": round(float(m_pv.sum()), 1),
            "load_kwh": round(float(m_load.sum()), 1),
            "grid_import_kwh": round(float(m_imp.sum()), 1),
            "grid_export_kwh": round(float(m_exp.sum()), 1),
            "evening_shifted_kwh": round(float(m_eve.sum()), 1),
            "batt_cycles": round(float(batt_disch[idx].sum() / (cap_kwh * dod)) if cap_kwh > 0 else 0.0, 1),
            "net_saving_inr": round(saving, 0),
        })

    # --- CAPEX & Payback ---
    pv_capex_unit = panel["capex_res_inr_per_kwp"] if profile.sector == "residential" else panel["capex_ci_inr_per_kwp"]
    pv_capex = max(0.0, spec.pv_kwp * pv_capex_unit - pm_surya_ghar_pv_subsidy(spec.pv_kwp, profile.sector))

    if cap_kwh > 0:
        pack_raw = cap_kwh * batt["pack_capex_inr_per_kwh"]
        bos = batt["bos_install_inr_fixed_res"] if profile.sector == "residential" else cap_kwh * batt["bos_install_inr_per_kwh_ci"]
        batt_capex = pack_raw * (1.0 - spec.subsidy_pct) + bos
        if spec.include_backup_credit and profile.sector == "residential":
            batt_capex = max(0.0, batt_capex - 16000.0)
    else:
        batt_capex = 0.0

    total_capex = pv_capex + batt_capex
    annual_saving = sum(r["net_saving_inr"] for r in monthly_rows)
    payback_yr = (total_capex / annual_saving) if annual_saving > 0 else 99.0

    # Seasonal summary
    m_df = pd.DataFrame(monthly_rows)
    seasonal = (
        m_df.groupby("season", as_index=False)[["pv_kwh", "load_kwh", "evening_shifted_kwh", "net_saving_inr"]]
        .sum()
        .to_dict(orient="records")
    )

    _result = (
{
        "city": spec.city,
        "sector": profile.sector,
        "archetype": profile.archetype,
        "panel": spec.panel_key,
        "pv_kwp": spec.pv_kwp,
        "battery": spec.battery_key,
        "batt_kwh": cap_kwh,
        "policy": spec.policy_regime,
        "peak_pack_temp_c": round(float(pack_temp.max()), 1),
        "derate_hours": int(derate_hours),
        "est_batt_life_yr": round(est_life_yr, 1),
        "annual_pv_kwh": round(float(pv_kw.sum()), 1),
        "annual_shifted_kwh": round(float(eve_disch.sum()), 1),
        "unserved_outage_kwh": round(float(unserved_kwh.sum()), 1),
        "dg_kwh_yr": round(float(dg_kwh.sum()), 1),
        "critical_pct": crit,
        "total_capex_inr": round(total_capex, 0),
        "annual_saving_inr": round(annual_saving, 0),
        "simple_payback_yr": round(min(99.0, payback_yr), 2),
        "seasonal": seasonal,
        "monthly": monthly_rows,
    }
    )

    if return_accounting:
        _result["accounting"] = {
            "monthly": billing,
            "reference_bill_inr": total_base_bill,
            "bill_inr": total_new_bill,
            "dispatch_inr": total_dispatch_inc,
            "pv_gross_inr": spec.pv_kwp * pv_capex_unit,
            "pv_subsidy_inr": spec.pv_kwp * pv_capex_unit - pv_capex,
            "pack_inr": pack_raw if cap_kwh else 0.0,
            "installation_inr": bos if cap_kwh else 0.0,
            "battery_net_inr": batt_capex,
            "battery_life_yr": est_life_yr if cap_kwh else None,
        }

    if return_telemetry:
        _result["telemetry"] = {
            "timestamp": [
                str(x) for x in weather_year_df["timestamp"]
            ],
            "ambient_c": temps.tolist(),
            "pack_temp_c": pack_temp.tolist(),
            "pv_kw": pv_kw.tolist(),
            "load_kw": load_kw.tolist(),
            "soc_kwh": _trace["soc_kwh"].tolist(),
            "soc_pct": (
                (_trace["soc_kwh"] / cap_kwh * 100).tolist()
                if cap_kwh > 0 else [0.0] * n
            ),
            "charge_kw": _trace["charge_kw"].tolist(),
            "discharge_kw": batt_disch.tolist(),
            "grid_import_kw": grid_import.tolist(),
            "grid_export_kw": grid_export.tolist(),
            "dg_kw": dg_kwh.tolist(),
            "unserved_kw": unserved_kwh.tolist(),
            "outage": outage.tolist(),
            "thermal_derate": _trace["thermal_derate"].tolist(),
            "thermal_guard_scale": _trace["guard_scale"].tolist(),
            "cold_charge_lockout": (
                _trace["cold_lockout"].astype(bool).tolist()
            ),
            "shed_noncritical_kw": (
                np.where(outage, load_kw * (1.0 - crit), 0.0)
                .tolist()
            ),
            "curtailed_pv_kw": _trace["curtailed_pv_kw"].tolist(),
        }

    return _result


if __name__ == "__main__":
    rng = np.random.default_rng(42)

    # Smoke Test 1: Jaipur Archetype A Home (Tropic-Max LFP vs Generic NMC, 2024 real weather)
    w_jpr = pd.read_parquet(ROOT / "data/weather/jaipur_hourly.parquet")
    w_jpr_24 = w_jpr[w_jpr["year"] == 2024].reset_index(drop=True)
    home_a = SiteProfile("residential", "home_a", monthly_kwh=510.0, contract_kva=5.0)

    for bkey in ["nmc_generic", "lfp_tropic_max"]:
        res = simulate_year(
            w_jpr_24, home_a,
            DesignSpec("jaipur", "topcon_bifacial", 3.0, bkey, 5.12, "net_billing", 18, True, True, 0.0),
            rng,
        )
        print(
            f"[JAIPUR HOME A | {bkey:15s}] PeakT={res['peak_pack_temp_c']}°C | DerateHrs={res['derate_hours']:4d} | "
            f"Life={res['est_batt_life_yr']:4.1f}yr | Save=₹{res['annual_saving_inr']:,.0f}/yr | "
            f"Payback={res['simple_payback_yr']:.2f}yr"
        )

    # Smoke Test 2: Pune Cold Storage Industry (50 kWp TOPCon + 100 kWh Tropic-Max LFP)
    w_pune = pd.read_parquet(ROOT / "data/weather/pune_hourly.parquet")
    w_pune_24 = w_pune[w_pune["year"] == 2024].reset_index(drop=True)
    cold_store = SiteProfile("industry", "ci_cold_storage", monthly_kwh=18000.0, contract_kva=60.0)
    res_ci = simulate_year(
        w_pune_24, cold_store,
        DesignSpec("pune", "topcon_bifacial", 50.0, "lfp_tropic_max", 100.0, "ci_tod_kva"),
        rng,
    )
    print(
        f"\n[PUNE COLD STORAGE | 50kWp+100kWh] PeakT={res_ci['peak_pack_temp_c']}°C | "
        f"CAPEX=₹{res_ci['total_capex_inr']:,.0f} | Save=₹{res_ci['annual_saving_inr']:,.0f}/yr | "
        f"Payback={res_ci['simple_payback_yr']:.2f}yr"
    )
    print("Seasonal breakdown:", res_ci["seasonal"])
