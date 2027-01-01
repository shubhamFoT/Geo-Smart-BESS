"""Generate lazy per-climate inputs from the site twin, with no unverified rear gain."""
import json
import numpy as np
from scripts.geography47 import ROOT, CITIES47, inputs, save
from src.campus import twin, CATALOG


def build(city):
    w, digest = inputs(city)
    out = dict(sha256=digest, temp=w.temp_air.tolist(), arrays={})
    for key, panel in CATALOG["panels"].items():
        for az in (90, 180, 270):
            def run(ref):
                return twin.compute_hourly_pv_kw(w, CITIES47[city], key, 1.,
                    azimuth=az, rear_gain=0, reference_temperature=ref)
            pv = run(False)
            assert np.isfinite(pv).all() and 0 <= pv.min() <= pv.max() <= 1
            if key == "mono_perc" and az == 180:
                np.testing.assert_array_equal(pv, twin.compute_hourly_pv_kw(w, CITIES47[city], key, 1.))
            out["arrays"][f"{key}-{az}"] = dict(pv=pv.tolist(),
                monthly=[float(pv[w.month == m].sum()) for m in range(1,13)],
                thermalKWh=float((run(True)-pv).sum()))
    for tree in ("docs","frontend"):
        (ROOT/tree/"plant"/f"solar47-{city}.json").write_text(
            json.dumps(out, allow_nan=False, separators=(",",":"))+"\n")


if __name__ == "__main__":
    save("hardware47.json", CATALOG)
    for city in ("gandhinagar","delhi","jaipur","kochi","pune","mumbai"):
        build(city)
