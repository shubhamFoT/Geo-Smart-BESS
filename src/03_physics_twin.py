"""
Module 03: Coupled hourly PV (pvlib) + Electro-Thermal BESS + Tariff & Economics Twin
Supports both Residential (Home A/B) and Industrial (C&I kVA + ToD + DG) deployments.
"""
import json
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd
import pvlib

from importlib.machinery import SourceFileLoader

ROOT = Path(__file__).resolve().parents[1]
CITIES = json.loads((ROOT / "configs" / "cities.json").read_text())
TARIFFS = json.loads((ROOT / "configs" / "tariffs_2026_11.json").read_text())
CATALOG = json.loads((ROOT / "configs" / "hardware_catalog.json").read_text())

load_mod = SourceFileLoader("load_synth", str(ROOT / "src" / "02_load_synth.py")).load_module()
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
    include_dispatch_pay: bool = True
    include_backup_credit: bool = False
    subsidy_pct: float = 0.0     # Battery subsidy fraction (0.0 to 0.50)
    dg_cost_override: float | None = None


def compute_hourly_pv_kw(weather_df: pd.DataFrame, city_cfg: dict, panel_key: str, pv_kwp: float) -> np.ndarray:
    """Compute hourly AC PV output (kW) using pvlib POA transposition + SAPM cell temp + seasonal soiling."""
    if pv_kwp <= 0:
        return np.zeros(len(weather_df), dtype=float)

    panel = CATALOG["panels"][panel_key]
    times = pd.DatetimeIndex(weather_df["timestamp"]).tz_localize("Asia/Kolkata")
    loc = pvlib.location.Location(city_cfg["lat"], city_cfg["lon"], tz="Asia/Kolkata", altitude=city_cfg["altitude_m"])
    solpos = loc.get_solarposition(times)

    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=city_cfg["default_tilt"],
        surface_azimuth=180.0,
        solar_zenith=solpos["apparent_zenith"],
        solar_azimuth=solpos["azimuth"],
        dni=weather_df["dni"].to_numpy(),
        ghi=weather_df["ghi"].to_numpy(),
        dhi=weather_df["dhi"].to_numpy(),
        model="isotropic",
    )
    poa_global = np.clip(poa["poa_global"].to_numpy(dtype=float), 0.0, None)
    # Apply bifacial rear-side gain if TOPCon
    poa_eff = poa_global * (1.0 + panel["bifacial_gain"])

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
        temp_cell=t_cell,
        pdc0=pv_kwp * 1000.0,
        gamma_pdc=panel["gamma_pdc_per_c"],
    )
    p_ac_w = pvlib.inverter.pvwatts(pdc=p_dc_w, pdc0=pv_kwp * 1050.0, eta_inv_nom=0.965)
    return np.clip(np.asarray(p_ac_w, dtype=float) / 1000.0, 0.0, pv_kwp)


def pm_surya_ghar_pv_subsidy(pv_kwp: float, sector: str) -> float:
    """Verified MNRE PM Surya Ghar panel subsidy: Rs 30k/kW up to 2 kW, Rs 18k for 3rd kW, cap Rs 78,000."""
    if sector != "residential" or pv_kwp <= 0:
        return 0.0
    if pv_kwp <= 2.0:
        return 30000.0 * pv_kwp
    return min(78000.0, 60000.0 + 18000.0 * (pv_kwp - 2.0))


def simulate_year(
    weather_year_df: pd.DataFrame,
    profile: SiteProfile,
    spec: DesignSpec,
    rng: np.random.Generator,
) -> dict:
    """Runs a full-year hourly electro-thermal + economic simulation and returns KPIs + monthly/seasonal tables."""
    city_cfg = CITIES[spec.city]
    panel = CATALOG["panels"][spec.panel_key]
    batt = CATALOG["batteries"][spec.battery_key]
    tariff = TARIFFS[profile.sector][spec.city]

    pv_kw = compute_hourly_pv_kw(weather_year_df, city_cfg, spec.panel_key, spec.pv_kwp)
    load_kw, outage = generate_hourly_load_and_outages(weather_year_df, profile, city_cfg, rng)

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
    peak_set = set(tariff["peak_hours"])
    solar_set = set(tariff["solar_hours"])

    # Hourly arrays for monthly/seasonal accounting
    grid_import = np.zeros(n)
    grid_export = np.zeros(n)
    batt_disch = np.zeros(n)
    eve_disch = np.zeros(n)
    dg_kwh = np.zeros(n)
    unserved_kwh = np.zeros(n)
    pack_temp = np.zeros(n)
    derate_hours = 0

    # Industry monthly peak kVA tracking (baseline vs with BESS)
    pf = tariff.get("power_factor", 0.92)
    peak_target_kw = np.percentile(load_kw, 82) if profile.sector == "industry" else 0.0

    for t in range(n):
        hr = int(hours[t])
        t_amb = temps[t]
        pv = pv_kw[t]
        ld = load_kw[t]
        is_out = bool(outage[t])

        # Effective ambient with PCM damping
        t_eff_amb = t_amb - batt["pcm_offset_c"]

        # Estimate pack operating temp & thermal derating factor
        t_est = t_eff_amb + batt["thermal_rise_per_c_rate_c"] * batt["max_c_rate"]
        if t_est <= batt["t_derate_start_c"]:
            derate = 1.0
        elif t_est >= batt["t_cutoff_c"]:
            derate = 0.0
            derate_hours += 1
        else:
            derate = max(0.0, 1.0 - (t_est - batt["t_derate_start_c"]) / (batt["t_cutoff_c"] - batt["t_derate_start_c"]))
            derate_hours += 1

        # Cold-charge lockout (relevant for Li-ion < 0C; Na-ion charges down to -15C)
        charge_allowed = (t_amb >= batt["t_low_charge_c"])
        p_avail_disch = max_p_kw * derate
        p_avail_chg = max_p_kw * derate if charge_allowed else 0.0

        # Reserve 20% SoC during monsoon or outage-prone hours unless an outage is active
        reserve_kwh = soc_min + (0.15 * cap_kwh * dod if SEASON_MAP[int(months[t])] == "monsoon" else 0.0)

        net = pv - ld  # >0 surplus PV, <0 deficit
        chg = 0.0
        dis = 0.0

        if cap_kwh > 0:
            if net > 0:
                # Charge from solar surplus
                room = max(0.0, soc_max - soc)
                chg = min(net, p_avail_chg, room / rte_sqrt)
                soc += chg * rte_sqrt
                surplus_after = net - chg
                if not is_out:
                    grid_export[t] = surplus_after
            else:
                deficit = -net
                if is_out:
                    # Outage backup: allow discharge down to soc_min
                    avail_e = max(0.0, soc - soc_min) * rte_sqrt
                    dis = min(deficit, p_avail_disch, avail_e)
                    soc -= dis / rte_sqrt
                    rem = deficit - dis
                    if profile.sector == "industry":
                        dg_kwh[t] = rem
                    else:
                        unserved_kwh[t] = rem
                else:
                    # Normal grid-connected dispatch
                    should_disch = False
                    if profile.sector == "residential":
                        if hr >= spec.dispatch_start_hr and hr <= 21:
                            should_disch = True
                    else:
                        # Industry: shave peak ToD hours OR clip kVA spikes above peak_target_kw
                        if (hr in peak_set) or (deficit > peak_target_kw):
                            should_disch = True

                    if should_disch:
                        avail_e = max(0.0, soc - reserve_kwh) * rte_sqrt
                        target_dis = deficit if profile.sector == "residential" else (
                            deficit if hr in peak_set else max(0.0, deficit - peak_target_kw)
                        )
                        dis = min(target_dis, p_avail_disch, avail_e)
                        soc -= dis / rte_sqrt
                        if hr in peak_set:
                            eve_disch[t] = dis
                    grid_import[t] = max(0.0, deficit - dis)
        else:
            if net >= 0 and not is_out:
                grid_export[t] = net
            elif net < 0:
                if is_out:
                    if profile.sector == "industry":
                        dg_kwh[t] = -net
                    else:
                        unserved_kwh[t] = -net
                else:
                    grid_import[t] = -net

        batt_disch[t] = dis
        actual_c = (chg + dis) / cap_kwh if cap_kwh > 0 else 0.0
        pack_temp[t] = t_eff_amb + batt["thermal_rise_per_c_rate_c"] * actual_c

    # Effective pack life via Arrhenius thermal acceleration
    total_cycles_yr = (batt_disch.sum() / (cap_kwh * dod)) if cap_kwh > 0 else 0.0
    mean_t_k = float(np.mean(pack_temp)) + 273.15
    ref_t_k = 25.0 + 273.15
    accel = float(np.exp(batt["arrhenius_ea_over_r"] * (1.0 / ref_t_k - 1.0 / mean_t_k)))
    if city_cfg["climate_zone"] in ("humid_monsoon", "northeast_humid", "warm_humid_coastal", "west_coast_monsoon") and spec.battery_key != "climate_flex_ip65":
        accel *= 1.35  # Coastal / NE humidity ingress ageing penalty for non-IP65 enclosures
    if city_cfg["climate_zone"] == "cold_desert" and batt["t_low_charge_c"] >= 0.0:
        accel *= 1.45  # Sub-zero Li-plating & cold-lockout wear penalty for unheated Li-ion in Ladakh
    if city_cfg["climate_zone"] == "sub_himalayan_cold" and batt["t_low_charge_c"] >= 0.0:
        accel *= 1.22  # Winter night cold-charge derating/wear penalty in sub-Himalayan foothills
    eff_cycles = batt["rated_cycles"] / max(1.0, accel)
    est_life_yr = min(15.0, eff_cycles / max(1.0, total_cycles_yr)) if cap_kwh > 0 else 25.0

    # --- Monthly & Seasonal Billing ---
    monthly_rows = []
    total_base_bill = 0.0
    total_new_bill = 0.0
    total_dispatch_inc = 0.0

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
                net_kwh = max(0.0, float(m_imp.sum() - m_exp.sum()))
                new_bill = net_kwh * base_rate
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

            base_dg = float(m_load[m_out].sum()) * (spec.dg_cost_override if spec.dg_cost_override is not None else tariff["dg_cost_inr_kwh"])
            base_kva = float(m_load[~m_out].max() / pf) if np.any(~m_out) else 0.0
            base_bill = float(np.sum(m_load[~m_out] * hr_rates[~m_out])) + base_kva * tariff["demand_charge_inr_kva_mo"] + base_dg

            new_kva = float(m_imp.max() / pf) if len(m_imp) > 0 else 0.0
            new_dg = float(m_dg.sum()) * (spec.dg_cost_override if spec.dg_cost_override is not None else tariff["dg_cost_inr_kwh"])
            new_bill = max(0.0, float(np.sum(m_imp * hr_rates) - m_exp.sum() * tariff["export_inr_kwh"])) + new_kva * tariff["demand_charge_inr_kva_mo"] + new_dg

            disp_pay = 0.0
            saving = base_bill - new_bill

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

    return {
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
        "total_capex_inr": round(total_capex, 0),
        "annual_saving_inr": round(annual_saving, 0),
        "simple_payback_yr": round(min(99.0, payback_yr), 2),
        "seasonal": seasonal,
        "monthly": monthly_rows,
    }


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
