"""
Module 02: Bottom-up synthetic hourly load & outage generator
for Residential (Archetype A / B) and Industrial (Cold Storage, 1-Shift, 2-Shift, Continuous) profiles.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd

SEASON_MAP = {
    3: "summer", 4: "summer", 5: "summer", 6: "summer",
    7: "monsoon", 8: "monsoon", 9: "monsoon", 10: "monsoon",
    11: "winter", 12: "winter", 1: "winter", 2: "winter",
}

@dataclass
class SiteProfile:
    sector: str              # "residential" or "industry"
    archetype: str           # "home_a", "home_b", "ci_cold_storage", "ci_1shift", "ci_2shift", "ci_continuous"
    monthly_kwh: float       # Average monthly energy consumption
    contract_kva: float      # Connected / contract demand (kVA)
    has_ev: bool = False     # Optional evening EV home charging (residential)
    ev_daily_kwh: float = 0.0

def generate_hourly_load_and_outages(
    weather_df: pd.DataFrame,
    profile: SiteProfile,
    city_cfg: dict,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    """Returns (load_kw, is_outage_bool) aligned with weather_df (length N hours)."""
    n = len(weather_df)
    hour = weather_df["hour"].to_numpy()
    month = weather_df["month"].to_numpy()
    dow = weather_df["dayofweek"].to_numpy()
    temp = weather_df["temp_air"].to_numpy()
    is_weekend = (dow >= 5).astype(float)

    # Cooling & heating sensitivity driven by real hourly city temperature
    cdh = np.clip(temp - 26.0, 0.0, None)   # Cooling degree hours (AC / chillers)
    hdh = np.clip(18.0 - temp, 0.0, None)   # Heating degree hours (geysers / heaters)

    if profile.sector == "residential":
        # Base diurnal curve: morning activity (7-9), low midday, strong evening peak (18-23)
        diurnal = np.array([
            0.55, 0.50, 0.45, 0.45, 0.50, 0.65, 0.90, 1.15,
            1.10, 0.85, 0.75, 0.72, 0.75, 0.78, 0.82, 0.88,
            0.98, 1.20, 1.55, 1.85, 1.95, 1.80, 1.45, 0.90,
        ])[hour]

        # Evening & night AC surge when temperature > 26C
        ac_window = ((hour >= 13) & (hour <= 16)) * 0.45 + ((hour >= 19) | (hour <= 4)) * 1.0
        ac_weight = 0.055 if profile.archetype == "home_a" else 0.085
        geyser_window = ((hour >= 6) & (hour <= 9)).astype(float)

        raw = diurnal + ac_weight * cdh * ac_window + 0.04 * hdh * geyser_window
        raw *= (1.0 + 0.08 * is_weekend)

        # Mild stochastic household variability (+/- 10%)
        noise = rng.normal(1.0, 0.10, size=n).clip(0.65, 1.45)
        raw = raw * noise

        # Scale to exact annual target (monthly_kwh * 12)
        annual_target_kwh = profile.monthly_kwh * 12.0 * (n / 8760.0)
        load_kw = raw * (annual_target_kwh / raw.sum())

        # Add optional evening EV home charging (21:00-02:00)
        if profile.has_ev and profile.ev_daily_kwh > 0:
            ev_hours = ((hour >= 21) | (hour <= 1)).astype(float)
            load_kw += ev_hours * (profile.ev_daily_kwh / 5.0)

    else:
        # Industry templates
        if profile.archetype == "ci_cold_storage":
            # 24x7 compressor baseload heavily coupled to ambient heat + daytime loading docks
            dock = ((hour >= 8) & (hour <= 18)).astype(float) * 0.25
            raw = 0.85 + 0.032 * cdh + dock
        elif profile.archetype == "ci_1shift":
            # Single shift 08:00-18:00 Mon-Sat
            shift = ((hour >= 8) & (hour < 18)).astype(float)
            sunday = (dow == 6).astype(float)
            raw = 0.15 + 1.40 * shift * (1.0 - 0.85 * sunday) + 0.012 * cdh * shift
        elif profile.archetype == "ci_2shift":
            # Two shifts 06:00-22:00 Mon-Sat
            shift = ((hour >= 6) & (hour < 22)).astype(float)
            sunday = (dow == 6).astype(float)
            raw = 0.20 + 1.25 * shift * (1.0 - 0.80 * sunday) + 0.015 * cdh * shift
        elif profile.archetype == "ci_bpcl_ev_hub":
            # BPCL solarised fuel outlet + DC fast EV chargers (morning & evening rush peaks + 24x7 canopy/mart)
            ev_morning = ((hour >= 8) & (hour <= 11)).astype(float) * 0.75
            ev_evening = ((hour >= 17) & (hour <= 22)).astype(float) * 1.45
            midday = ((hour >= 12) & (hour <= 16)).astype(float) * 0.55
            raw = 0.35 + ev_morning + midday + ev_evening + 0.018 * cdh
        elif profile.archetype == "ci_commercial_it":
            # IT park / commercial complex / hospital wing (strong daytime HVAC + evening overlap)
            occ = ((hour >= 8) & (hour <= 20)).astype(float)
            sunday = (dow == 6).astype(float)
            raw = 0.25 + 1.15 * occ * (1.0 - 0.55 * sunday) + 0.026 * cdh * occ
        else:
            # Continuous 3-shift process
            raw = 0.95 + 0.010 * cdh + 0.08 * ((hour >= 9) & (hour <= 17))

        noise = rng.normal(1.0, 0.07, size=n).clip(0.75, 1.30)
        raw = raw * noise
        annual_target_kwh = profile.monthly_kwh * 12.0 * (n / 8760.0)
        load_kw = raw * (annual_target_kwh / raw.sum())

    # Cap instantaneous load at 1.15x contract kVA * 0.95 PF
    load_kw = np.clip(load_kw, 0.05, profile.contract_kva * 1.10)

    # Stochastic grid outages weighted by city season (peaks in monsoon & hot summer evenings)
    outage = np.zeros(n, dtype=bool)
    outage_cfg = city_cfg["outage_hours_per_yr"]
    for s_name, target_hrs in outage_cfg.items():
        s_mask = np.array([SEASON_MAP[m] == s_name for m in month])
        s_idx = np.where(s_mask)[0]
        if len(s_idx) == 0 or target_hrs <= 0:
            continue
        # Sample 1-to-3 hour outage blocks preferentially during afternoon/evening
        n_events = max(1, int(round(target_hrs / 2.0)))
        weights = np.where((hour[s_idx] >= 14) & (hour[s_idx] <= 22), 2.2, 0.6)
        weights /= weights.sum()
        starts = rng.choice(s_idx, size=min(n_events, len(s_idx)), replace=False, p=weights)
        for st in starts:
            dur = int(rng.integers(1, 4))
            outage[st:min(n, st + dur)] = True

    return load_kw, outage
