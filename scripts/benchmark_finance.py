"""Time full API requests, excluding server import. Run in a fresh process."""
from time import perf_counter

from fastapi.testclient import TestClient

from src.server import app


def benchmark():
    with TestClient(app) as client:
        for path, changed in [
            ("evaluate", {"economics": {"discount_rate": .09}}),
            ("vpp/economics", {"terms": {"energy_inr_kwh": 1.6}}),
        ]:
            for mode, body in [("cold", {}), ("reprice", changed), ("repeat", changed)]:
                start = perf_counter()
                r = client.post("/finance/"+path, json=body)
                elapsed = perf_counter()-start
                r.raise_for_status()
                print(path, mode, f"{elapsed:.4f}s", len(r.content), "bytes", flush=True)


if __name__ == "__main__":
    benchmark()
