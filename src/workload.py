"""Resource budget shared by synchronous and queued fleet simulations."""
from contextlib import contextmanager
from contextvars import ContextVar
from threading import RLock

from fastapi import HTTPException

GATE = RLock()
probe = ContextVar("simulation_probe", default=None)


def checkpoint(stage="Dispatch"):
    check = probe.get()
    if check:
        check(stage)


@contextmanager
def capacity():
    if not GATE.acquire(timeout=1):
        raise HTTPException(503, "Simulation busy. Retry shortly.", headers={"Retry-After": "5"})
    try:
        yield
    finally:
        GATE.release()
