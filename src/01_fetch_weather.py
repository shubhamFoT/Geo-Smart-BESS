"""
Module 01: Fetch 3 years of gridded hourly solar & weather data (2023-2025)
from Open-Meteo Historical Weather API (source model unspecified, CC BY 4.0) in Asia/Kolkata IST.
"""
import json
import time
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CITIES = json.loads((ROOT / "configs" / "cities.json").read_text())
OUT_DIR = ROOT / "data" / "weather"
OUT_DIR.mkdir(parents=True, exist_ok=True)

API_URL = "https://archive-api.open-meteo.com/v1/archive"
HOURLY_VARS = [
    "shortwave_radiation",
    "direct_normal_irradiance",
    "diffuse_radiation",
    "temperature_2m",
    "wind_speed_10m",
    "cloud_cover",
]

def fetch_city_weather(city_key: str, start_date: str = "2023-01-01", end_date: str = "2025-12-31") -> Path:
    cfg = CITIES[city_key]
    out_path = OUT_DIR / f"{city_key}_hourly.parquet"
    if out_path.exists():
        print(f"[cache] {city_key}: {out_path}")
        return out_path

    params = {
        "latitude": cfg["lat"],
        "longitude": cfg["lon"],
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(HOURLY_VARS),
        "wind_speed_unit": "ms",
        "timezone": "Asia/Kolkata",
    }
    print(f"[fetch] {cfg['name']} ({start_date} -> {end_date})...")
    resp = requests.get(API_URL, params=params, timeout=60)
    resp.raise_for_status()
    payload = resp.json()["hourly"]

    df = pd.DataFrame({
        "timestamp": pd.to_datetime(payload["time"]),
        "ghi": payload["shortwave_radiation"],
        "dni": payload["direct_normal_irradiance"],
        "dhi": payload["diffuse_radiation"],
        "temp_air": payload["temperature_2m"],
        "wind_speed": payload["wind_speed_10m"],
        "cloud_cover": payload["cloud_cover"],
    })
    df = df.ffill().bfill()
    df["year"] = df["timestamp"].dt.year
    df["month"] = df["timestamp"].dt.month
    df["hour"] = df["timestamp"].dt.hour
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df.to_parquet(out_path, index=False)
    print(
        f"  saved {len(df):,} rows | max temp={df['temp_air'].max():.1f}°C | "
        f"mean daily GHI={df['ghi'].mean()*24/1000:.2f} kWh/m²"
    )
    return out_path

if __name__ == "__main__":
    for key in CITIES:
        fetch_city_weather(key)
        time.sleep(0.5)
