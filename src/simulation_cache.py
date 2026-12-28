"""Process-local replay of public synthetic requests only. Never wrap jobs or uploads."""
from collections import OrderedDict
from functools import wraps
from pathlib import Path
from threading import Lock

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response

from src.workload import capacity

MAX_BYTES = 4 * 1024**2
MAX_ITEMS = 64
ROOT = Path(__file__).resolve().parents[1]
ENGINE = "4.5.0/physics-v4/dispatch-v4"
_cache = OrderedDict()
_lock = Lock()


def limited(fn):
    @wraps(fn)
    def run(*args, **kwargs):
        with capacity():
            return fn(*args, **kwargs)
    return run


def replay(fn):
    @wraps(fn)
    def run(req):
        if getattr(req, "include_hourly", False):
            with capacity():
                return fn(req)
        # Installed code and catalogues are immutable for this process.
        archive = ROOT / "data" / "weather" / f"{req.city}_hourly.parquet"
        version = archive.stat().st_mtime_ns if archive.is_file() else None
        key = ENGINE, version, fn.__name__, req.model_dump_json()

        def lookup():
            with _lock:
                if key in _cache:
                    _cache.move_to_end(key)
                    return Response(_cache[key], media_type="application/json",
                                    headers={"X-Simulation": "cached", "Cache-Control": "no-store"})

        if hit := lookup():
            return hit
        with capacity():
            if hit := lookup():
                return hit
            value = fn(req)
            response = JSONResponse(jsonable_encoder(value),
                                    headers={"X-Simulation": "fresh", "Cache-Control": "no-store"})
            if len(response.body) <= 512_000:
                with _lock:
                    _cache[key] = response.body
                    while len(_cache) > MAX_ITEMS or sum(map(len, _cache.values())) > MAX_BYTES:
                        _cache.popitem(last=False)
            return response
    return run
