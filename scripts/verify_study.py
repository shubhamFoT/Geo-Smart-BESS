"""Compare a fresh study_v42 JSON document with the published scientific record."""
import json
from pathlib import Path
import sys


def scientific(path):
    data = json.loads(Path(path).read_text())
    del data["seconds"], data["peak_mib_linux"]
    for key in ("matched", "frontier", "sizing_1h", "sizing_2h"):
        del data[key]["model"]  # Includes all Python source, even HTTP-only changes.
    return data


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    expected = scientific(root / "reports/v4_2/evidence.json")
    actual = scientific(sys.argv[1])
    if actual != expected:
        keys = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
        raise SystemExit(f"Changed study sections: {keys}. Inspect full JSON before release.")
    print("All scientific sections, inputs and weather fingerprints match.")
