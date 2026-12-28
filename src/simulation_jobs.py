"""Single-process FIFO. Independent bearer handles can share one computation."""
from collections import deque
from dataclasses import dataclass, field
import json
from secrets import token_urlsafe
from threading import Condition, Thread
from time import monotonic
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field, ValidationError

from src.campus import Campus, study
from src.finance_api import Commercial, Model, economics
from src.http_limits import validation_detail
from src.distribution import Network, distribution
from src.predictive import Strategy, predictive
from src.uncertainty import Stress, uncertainty
from src.multi_studies import Multi, Trials, comparison, frontier, contracts
from src.workload import GATE, probe

router = APIRouter(prefix="/jobs", tags=["Managed simulations"])
OPERATIONS = {
    "campus": (Campus, study),
    "economics": (Commercial, economics),
    "distribution": (Network, distribution),
    "predictive": (Strategy, predictive),
    "uncertainty": (Stress, uncertainty),
    "multi": (Multi, comparison),
    "frontier": (Multi, frontier),
    "contracts": (Trials, contracts),
}


class Submit(Model):
    operation: Literal["campus", "economics", "distribution", "predictive", "uncertainty", "multi", "frontier", "contracts"]
    inputs: dict = Field(default_factory=dict)
    timeout_s: int = Field(120, ge=1, le=240)


class Cancelled(Exception):
    pass


@dataclass
class Work:
    key: tuple
    compute: object
    submitted: float = field(default_factory=monotonic)
    started: float | None = None
    ended: float | None = None
    status: str = "queued"
    stage: str = "Waiting for simulation slot"
    error: str | None = None
    result: bytes | None = None
    handles: set = field(default_factory=set)


class Queue:
    def __init__(self, capacity=4, ttl=300, handles=32):
        self.capacity, self.ttl, self.limit = capacity, ttl, handles
        self.cv = Condition()
        self.waiting = deque()
        self.active, self.records = {}, {}
        self.worker = None

    def finish(self, job, status, error=None):
        job.status, job.ended, job.error, job.stage = status, monotonic(), error, status
        if self.active.get(job.key) is job:
            del self.active[job.key]
        if job in self.waiting:
            self.waiting.remove(job)

    def prune(self):
        now = monotonic()
        for job in list(self.active.values()):
            if now-job.submitted >= job.key[-1]:
                self.finish(job, "timeout", "Deadline exceeded including queue time")
        for handle, job in list(self.records.items()):
            if job.ended is not None and now-job.ended >= self.ttl:
                del self.records[handle]

    def submit(self, key, compute):
        with self.cv:
            self.prune()
            duplicate = key in self.active
            if len(self.records) >= self.limit or (not duplicate and len(self.active) >= self.capacity):
                raise HTTPException(429, "Simulation queue full. Retry later.", headers={"Retry-After": "10"})
            if not duplicate:
                job = self.active[key] = Work(key, compute)
                self.waiting.append(job)
            job = self.active[key]
            handle = token_urlsafe(24)
            self.records[handle] = job
            job.handles.add(handle)
            if self.worker is None:
                self.worker = Thread(target=self.loop, name="fleet-worker", daemon=True)
                self.worker.start()
            self.cv.notify()
            return dict(job_id=handle, status=job.status, shared=duplicate)

    def get(self, handle):
        self.prune()
        if handle not in self.records:
            raise HTTPException(404, "Unknown or expired job. Submit again.")
        return self.records[handle]

    def inspect(self, handle, cancel=False):
        with self.cv:
            job = self.get(handle)
            if cancel and job.ended is None:
                job.handles.remove(handle)
                if not job.handles:
                    self.finish(job, "cancelled")
                else:
                    # A subscriber cannot cancel another caller's work.
                    job = self.records[handle] = Work(job.key, None)
                    self.finish(job, "cancelled")
            now = monotonic()
            return dict(job_id=handle, status=job.status, stage=job.stage, error=job.error,
                        queue_s=(job.started or job.ended or now)-job.submitted,
                        elapsed_s=(job.ended or now)-job.submitted, ttl_s=self.ttl)

    def result(self, handle):
        with self.cv:
            job = self.get(handle)
            if job.status != "completed":
                raise HTTPException(409, job.error or job.status)
            return Response(job.result, media_type="application/json", headers={"Cache-Control": "no-store"})

    def loop(self):
        while True:
            with self.cv:
                self.prune()
                if not self.waiting:
                    self.cv.wait(timeout=min(30, self.ttl))
                    continue
                job = self.waiting.popleft()
            self.run(job)

    def run(self, job):
        def check(stage):
            with self.cv:
                self.prune()
                if job.ended is not None:
                    raise Cancelled()
                job.stage = stage

        token = probe.set(check)
        try:
            with GATE:
                with self.cv:
                    check("Preparing inputs")
                    job.started, job.status = monotonic(), "running"
                data = job.compute()
                check("Encoding")
                body = json.dumps(data, allow_nan=False, separators=(",", ":")).encode()
                if len(body) > 512_000:
                    raise ValueError("Result exceeds 512 kB. Reduce simulation window.")
                with self.cv:
                    check("Complete")
                    job.result = body
                    self.finish(job, "completed")
        except Cancelled:
            pass
        except Exception as exc:
            with self.cv:
                if job.ended is None:
                    error = exc.detail if isinstance(exc, HTTPException) else (
                        str(exc) if isinstance(exc, (ValueError, ArithmeticError)) else "Simulation failed")
                    self.finish(job, "failed", str(error)[:300])
        finally:
            probe.reset(token)
            job.compute = None


queue = Queue()


@router.post("", status_code=202)
def submit(req: Submit):
    """Submit validated inputs. The returned random handle grants access to this subscription."""
    model, execute = OPERATIONS[req.operation]
    try:
        params = model.model_validate(req.inputs)
    except ValidationError as exc:
        raise HTTPException(422, validation_detail(exc)) from exc
    # A meter is private even when another user uploads identical readings.
    identity = token_urlsafe(24) if getattr(params, "meter", None) else params.model_dump_json()
    return queue.submit((req.operation, identity, req.timeout_s), lambda: execute(params))


@router.get("/{job_id}")
def status(job_id: str, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return queue.inspect(job_id)


@router.get("/{job_id}/result")
def result(job_id: str):
    return queue.result(job_id)


@router.delete("/{job_id}")
def cancel(job_id: str):
    """Cancel this handle. Running computations stop cooperatively at checkpoints."""
    return queue.inspect(job_id, cancel=True)
