"""Build public 2025 climate cache without altering training or weather archives."""
from hashlib import sha256
import json
from pathlib import Path
from src.campus import CITIES, SITE, gandhinagar, load_weather

ROOT = Path(__file__).resolve().parents[1]
CITIES47 = {**CITIES, "gandhinagar": SITE}


def inputs(city):
    local = city == "gandhinagar"
    path = ROOT / "data/weather" / (city + ("_2025" if local else "_hourly") + ".parquet")
    w = gandhinagar() if local else load_weather(city, 2025)
    assert len(w) == 8760
    return w, sha256(path.read_bytes()).hexdigest()


def save(name, data):
    for tree in ("docs", "frontend"):
        (ROOT/tree/"plant"/name).write_text(json.dumps(data, allow_nan=False, indent=2)+"\n")


if __name__ == "__main__":
    result = {}
    for city, site in CITIES47.items():
        w, digest = inputs(city)
        result[city] = dict(
            lat=site["lat"], lon=site["lon"], zone=site["climate_zone"],
            source="Open-Meteo ERA5 2025" if city == "gandhinagar" else "Open-Meteo 2023–25 city proxy",
            sha256=digest, tilt=site["default_tilt"], soiling=site["soiling_by_season"],
            missing=["humidity", "precipitation"], year=2025,
            months=[dict(ghiKWhM2=m.ghi.sum()/1000, minC=m.temp_air.min(),
                         maxC=m.temp_air.max(), meanWindMS=m.wind_speed.mean(),
                         hotHours=int((m.temp_air >= 40).sum()))
                    for _, m in w.groupby("month")])
    save("geography47.json", result)
