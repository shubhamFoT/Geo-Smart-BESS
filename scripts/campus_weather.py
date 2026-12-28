"""python -m scripts.campus_weather [downloaded-json]"""

import sys, json, urllib.request
from pathlib import Path
from hashlib import sha256
import pandas as pd
from src.campus_weather import FILE, validate

URL = "https://archive-api.open-meteo.com/v1/archive?latitude=23.21&longitude=72.685&start_date=2025-01-01&end_date=2025-12-31&hourly=temperature_2m,wind_speed_10m,shortwave_radiation,direct_normal_irradiance,diffuse_radiation&wind_speed_unit=ms&timezone=Asia%2FKolkata&models=era5"
if __name__ == "__main__":
    raw = (
        Path(sys.argv[1]).read_bytes()
        if len(sys.argv) > 1
        else urllib.request.urlopen(URL, timeout=90).read()
    )
    record = json.loads(raw)
    if record["utc_offset_seconds"] != 19800 or record["timezone"] != "Asia/Kolkata":
        raise ValueError("Expected IST")
    w = pd.DataFrame(record["hourly"]).rename(
        columns=dict(
            time="timestamp",
            temperature_2m="temp_air",
            wind_speed_10m="wind_speed",
            shortwave_radiation="ghi",
            direct_normal_irradiance="dni",
            diffuse_radiation="dhi",
        )
    )
    w.timestamp = pd.to_datetime(w.timestamp)
    w["hour"] = w.timestamp.dt.hour
    w["month"] = w.timestamp.dt.month
    w["year"] = 2025
    validate(w).to_parquet(FILE, index=False)
    print(sha256(raw).hexdigest(), sha256(FILE.read_bytes()).hexdigest())
