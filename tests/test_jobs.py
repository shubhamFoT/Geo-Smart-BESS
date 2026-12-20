from threading import Event
from time import monotonic, sleep

from fastapi.testclient import TestClient
import pytest

from src.server import app
from src import simulation_jobs as jobs
from src.workload import checkpoint

client = TestClient(app)


def wait(handle, states=("completed", "failed", "timeout")):
    end = monotonic()+10
    while monotonic() < end:
        r = client.get("/jobs/"+handle).json()
        if r["status"] in states:
            return r
        sleep(.01)
    pytest.fail("Job did not finish")


def test_endpoints():
    assert client.post("/jobs", json={"operation": "x"}).status_code == 422
    assert client.post("/jobs", json={"operation": "economics", "inputs": {"bad": 1}}).status_code == 422
    r = client.post("/jobs", json={"operation": "economics", "inputs": {
        "fleet": {"battery_households": 0}, "event": {"contracted_kw": 0}}})
    assert r.status_code == 202
    h = r.json()["job_id"]
    assert wait(h)["status"] == "completed"
    assert client.get(f"/jobs/{h}/result").json()["limits"]["status"] == "no_participants"


def test_controls(monkeypatch):
    started, release = Event(), Event()
    calls = []

    def slow(p):
        calls.append(p)
        started.set()
        while not release.wait(.01):
            checkpoint("Working")
        return {"ok": True}

    monkeypatch.setitem(jobs.OPERATIONS, "economics", (jobs.Commercial, slow))
    monkeypatch.setattr(jobs, "queue", jobs.Queue(2))

    def send(n=10, timeout=6):
        return client.post("/jobs", json=dict(operation="economics", inputs=dict(horizon_yr=n), timeout_s=timeout))

    try:
        a = send().json()
        assert started.wait(3)
        b = send().json()
        assert b["shared"] and a["job_id"] != b["job_id"]
        assert client.delete("/jobs/"+a["job_id"]).json()["status"] == "cancelled"
        assert client.get("/health").json()["status"] == "ok"
        c = send(11).json()["job_id"]
        assert client.get("/jobs/"+c).json()["status"] == "queued"
        assert client.get("/jobs/"+c+"/result").status_code == 409
        assert send(12).status_code == 429
        assert client.delete("/jobs/"+c).json()["status"] == "cancelled"
        assert client.delete("/jobs/"+b["job_id"]).json()["status"] == "cancelled"
        h = send(13, 1).json()["job_id"]
        assert wait(h)["status"] == "timeout"
        assert len(calls) == 2
    finally:
        release.set()


def test_bounded_serialization_retry_and_expiry(monkeypatch):
    monkeypatch.setattr(jobs, "queue", jobs.Queue(1, ttl=.2))
    for output in [{"bad": float("nan")}, {"data": "x"*512001}, {"valid": True}]:
        handle = jobs.queue.submit(("same", 10), lambda: output)["job_id"]
        assert wait(handle)["status"] == ("completed" if "valid" in output else "failed")
    sleep(.25)
    assert client.get("/jobs/"+handle).status_code == 404
