"""Campus-only ERA5 location. Keep the surrogate registry unchanged."""

from hashlib import sha256
from pathlib import Path
import pandas as pd
import numpy as np

SITE = dict(
    lat=23.21,
    lon=72.685,
    altitude_m=75,
    default_tilt=23,
    climate_zone="hot_semi_arid",
    soiling_by_season=dict(summer=0.06, winter=0.04, monsoon=0.02),
)
# Editable scenario only. No contract or time-of-day eligibility established.
RATES = dict(
    base_import_inr_kwh=7,
    tod_peak_inr_kwh=7,
    tod_solar_inr_kwh=7,
    peak_hours=[18, 19, 20, 21],
    solar_hours=list(range(10, 16)),
    power_factor=0.95,
    demand_charge_inr_kva_mo=400,
    export_inr_kwh=0,
    dg_cost_inr_kwh=0,
)
FILE = Path(__file__).resolve().parents[1] / "data/weather/gandhinagar_2025.parquet"


def validate(frame):
    expected = pd.date_range("2025-01-01", periods=8760, freq="h")
    if (
        not expected.equals(pd.DatetimeIndex(frame.timestamp))
        or not np.isfinite(frame.drop(columns="timestamp")).all().all()
    ):
        raise ValueError("Incomplete Gandhinagar weather")
    return frame


def gandhinagar():
    if (
        sha256(FILE.read_bytes()).hexdigest()
        != "08838fd3494eb206b43fe56b5c7f1c15f610c98ef401e00fff8f85773863c8f1"
    ):
        raise ValueError("Gandhinagar weather checksum mismatch")
    return validate(pd.read_parquet(FILE))
