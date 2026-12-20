# 27.13 · Execution budget

POST /jobs with JSON `{"operation":"economics","inputs":{},"timeout_s":120}`.
Inputs match /finance/vpp/economics. Poll GET /jobs/{job_id}, fetch GET
/jobs/{job_id}/result after completed, or DELETE /jobs/{job_id} to cancel
that subscription. A handle is a random capability. Keep it private.
Polling exposes the stage and measured queue and elapsed seconds.
HTTP 422 rejects malformed scenarios. A 429 means the queue or handle
budget is full. A 409 means no completed result. A 404 means unknown
or expired. Failed or timed-out work must be resubmitted.

One daemon thread serves at most four active tasks including waiting
items. Up to 32 handles share in-flight computations with identical
validated inputs, operation and timeout. Each can withdraw independently.
Terminal records expire after 300 seconds, with cleanup during access or
on a worker timer. Results are finite JSON, up to 512,000 bytes each.
Deadlines include waiting. Cancellation and timeout prevent publication.
Weekly dispatch probes stop running work cooperatively. Native calls or
other stages can hold the lock until the next probe. No OS thread is killed.

One reentrant lock serializes jobs with synchronous finance and legacy
VPP computations. A busy synchronous request returns 503 after one second.
Existing planner and site twin endpoints remain separate. The deployment
uses one Uvicorn process. Restart loses jobs. Additional replicas would
require external task storage, a shared broker, global admission control
and authenticated result ownership. No Redis or paid workers are configured.
