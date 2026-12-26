"""Generate the static climate intelligence dataset from archived weather."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
cities = json.loads((ROOT / "configs/cities.json").read_text())
zones = json.loads((ROOT / "configs/climate_zones_11.json").read_text())
catalog = json.loads((ROOT / "configs/hardware_catalog.json").read_text())

def r(value, digits=2):
    return round(float(value), digits)

output = {
    "schema_version": 1,
    "source": "Open-Meteo archive, 2023-2025",
    "cities": {},
    "zones": zones["zones"],
    "batteries": catalog["batteries"]
}

for key, cfg in cities.items():
    df = pd.read_parquet(
        ROOT / "data/weather" / f"{key}_hourly.parquet"
    )

    assert len(df) == 26304, f"{key}: incomplete dataset"
    assert not df.isna().any().any(), f"{key}: missing data"
    assert not df["timestamp"].duplicated().any(), f"{key}: duplicates"
    assert df.groupby("year").size().to_dict() == {
        2023: 8760, 2024: 8784, 2025: 8760
    }

    monthly = []
    for month, g in df.groupby("month"):
        monthly.append({
            "month": int(month),
            "mean_temp_c": r(g.temp_air.mean()),
            "max_temp_c": r(g.temp_air.max()),
            "min_temp_c": r(g.temp_air.min()),
            "ghi_daily": r(g.ghi.mean() * 24 / 1000, 3),
            "wind_ms": r(g.wind_speed.mean()),
            "hot_hours": int((g.temp_air >= 40).sum()),
            "freezing_hours": int((g.temp_air < 0).sum())
        })

    output["cities"][key] = {
        "config": cfg,
        "hours": len(df),
        "max_temp_c": r(df.temp_air.max()),
        "min_temp_c": r(df.temp_air.min()),
        "mean_temp_c": r(df.temp_air.mean()),
        "ghi_daily": r(df.ghi.mean() * 24 / 1000, 3),
        "wind_ms": r(df.wind_speed.mean()),
        "hours_above_40": int((df.temp_air >= 40).sum()),
        "hours_above_45": int((df.temp_air >= 45).sum()),
        "hours_below_zero": int((df.temp_air < 0).sum()),
        "monthly": monthly
    }

    print(f"{key}: climate statistics generated")

output["total_hours"] = sum(
    c["hours"] for c in output["cities"].values()
)

assert len(output["cities"]) == 11
assert output["total_hours"] == 289344

encoded = json.dumps(output, ensure_ascii=False, allow_nan=False, indent=2)
for directory in ("docs", "frontend"):
    target = ROOT / directory / "assets/climate-v4.json"
    target.write_text(encoded, encoding="utf-8")

print(f"Generated {target.name}: {target.stat().st_size:,} bytes")
