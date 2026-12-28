"""Regenerate only public, fixed synthetic defaults from repository weather."""
import hashlib
import json
from pathlib import Path
import subprocess

from src.twin_api import DayRequest, simulate_day
from src.vpp_api import VPPDayRequest, vpp_day

root = Path("frontend/plant")
subprocess.run(["node", "scripts/build_demos.mjs"], check=True)
for name, data in (("twin", simulate_day(DayRequest())), ("fleet", vpp_day(VPPDayRequest()))):
    assert len(data["hourly"]) == 24 and data["date"] == "2025-06-17"
    for row in data["hourly"]:
        assert 0 <= (row if name == "twin" else row["coordinated"])["soc_pct"] <= 100
    (root / (name+".json")).write_text(json.dumps(data, allow_nan=False, separators=(",", ":")))
files = [root / n for n in ("twin.json", "fleet.json", "iitgn.json.gz", "north.json.gz",
                            "fot.json.gz", "data.json", "engine.mjs")]
files += [Path("data/weather/jaipur_hourly.parquet"), *sorted(Path("configs").glob("*.json"))]
Path("reports/v4_5/SHA256SUMS").write_text("".join(
    hashlib.sha256(p.read_bytes()).hexdigest()+"  "+str(p)+"\n" for p in files))
