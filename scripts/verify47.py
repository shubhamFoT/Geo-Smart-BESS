"""Cross-check browser discounting and weather identities against Python sources."""
import json
from pathlib import Path
from src.finance_v4 import npv
from scripts.geography47 import inputs

root = Path("docs/plant")
for city, geo in json.loads((root/"geography47.json").read_text()).items():
    assert geo["sha256"] == inputs(city)[1]
for case in ("iitgn", "north", "building"):
    result = json.loads((root/f"demo47-{case}.json").read_text())
    for row in result["rows"].values():
        assert abs(npv(row["cashflows"], .08)-row["npv"]) < 1e-4
        assert abs(row["balance"]) < 1e-4
        assert abs(row["batteryResidual"]) < 1e-5
    print(case, "Financial Lab and energy identities passed")
