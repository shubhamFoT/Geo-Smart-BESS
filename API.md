# HTTP API · 4.5.0

Start the [local server](README.md#run-locally). Inspect `/docs` or `/openapi.json` on that server for current field names, types and bounds. The public service can lag this branch. Times use IST. Incoming JSON is limited to 65,536 bytes, including streamed requests. Use the documented keys. Legacy endpoints now reject unknown fields. Send finite numbers. Power is in kW unless labeled MW, energy in kWh unless labeled MWh, currency in INR. Use percentages for fields ending in `_pct`. Planner and twin subsidy inputs are fractions.

| Method and path | Purpose |
| --- | --- |
| GET /health, /version, /metrics | Readiness, software and surrogate versions, simulated holdout report |
| GET /cities, /zones, /discom-rules | Locations, climate templates and illustrative policy snapshots |
| POST /customer-policy | City or PIN prefix, bill and site screen. Confirm resolved location before use |
| POST /recommend | Rank candidate systems, replay the winner and compare against PV-only |
| POST /simulate/day, /simulate/year, /simulate/compare | Hourly selected day, annual totals with optional hourly rows, or battery comparison |
| GET /campus/config | Synthetic preset, city keys and regional prices for [campus jobs](CAMPUS.md) |
| GET /vpp/config | Fleet settings and available hardware |
| POST /vpp/day, /vpp/simulate | Day or year of baseline, independent and coordinated fleet operation |
| GET /finance/config | Default cases, version and deployment identity |
| POST /finance/evaluate, /finance/compare, /finance/break-even | Matched site cash flows, policy comparison and thresholds |
| POST /finance/sensitivity, /finance/surface | One- and two-dimensional scenarios |
| POST /finance/vpp/services, /finance/vpp/economics, /finance/vpp/feasibility | Delivery, participant settlement and support interval |
| POST /jobs | Queue a validated study. Returns HTTP 202 and a private handle |
| GET /jobs/{id}, /jobs/{id}/result | Poll status, then retrieve completed JSON |
| DELETE /jobs/{id} | Cancel one subscription. Other subscribers retain access |

The five Twin and VPP simulation paths return `X-Simulation: fresh` or `X-Simulation: cached` for replay-eligible responses, also visible to cross-origin clients. Hourly annual exports bypass this cache and have no replay header. Stored results are deterministic server outputs. The static examples are separate files. An absent header from an older backend gives no evidence of cache origin.

A synchronous simulation that cannot acquire capacity within one second returns HTTP 503 with a five-second retry hint. A full job queue returns HTTP 429 with a ten-second hint. A missing handle after restart or expiry returns HTTP 404. Submit a new job only after checking its state. Cancellation is cooperative. Job identifiers are bearer secrets and must stay out of logs.

```sh
base=http://127.0.0.1:8000
curl -fsS "$base/version"
curl -fsS "$base/simulate/day" -H 'Content-Type: application/json' \
  -d '{"year":2024,"day":"2024-02-29","city":"leh","seed":42}'
curl -fsS "$base/jobs" -H 'Content-Type: application/json' \
  -d '{"operation":"multi","inputs":{},"timeout_s":240}'
```

Use the returned `job_id` for status, result or cancellation. Poll every 1–2 seconds while queued or running. Only fetch the result after completion. Terminal states also include failed, cancelled and timeout. The 1–240 s deadline includes queue time and defaults to 120 s. Identical active requests including deadline share work but have separate handles. Maximum encoded result size is 512,000 bytes. Operations are economics, distribution, predictive, uncertainty, multi, frontier and contracts. See [input examples and financial conventions](docs/FINANCE.md).

| HTTP | Client action |
| --- | --- |
| 400, 422 | Correct malformed or incompatible inputs, unsupported locations or infeasible design constraints. Inspect detail or error |
| 404 | Check resource or expired handle. Submit again if needed |
| 409 | Inspect job state before requesting a result |
| 413 | Reduce the JSON body |
| 429, 503 | Wait for Retry-After when present. Avoid repeated parallel submissions |
| 5xx or interrupted connection | Check health and state before retrying. An accepted request can continue running |

Public, credential-free simulation endpoints allow cross-origin browser access. Do not submit personal records. Handles are bearer capabilities and must stay out of shared logs and analytics. The container disables Uvicorn access logs. Hosting proxies can still log paths. Restarting discards jobs. There is no durable queue, identity layer, per-client quota or availability guarantee.

## V4.4 campus VPP

GET /plant/ serves the standalone workspace, including /plant/catalogue.json and /plant/data.json. It also works under a relative static hosting prefix. The command centre uses a module worker. It never submits meter data to the API. The legacy POST /jobs campus contract and GET /campus/config remain as documented in CAMPUS.md. GET /version identifies API 4.4.0 independently of the deployed ML bundle.

Import compare(data, config, day) from frontend/plant/engine.mjs for Node 24 or modern browsers. Clone a data.sites entry (iitgn, north or fot). day selects an IST audit day from 1 to 365. compare returns an object keyed by A, C, B, R, D, F, S, K, E and I. Each value contains annual kWh, peak kW, INR bill and cash vectors, t CO₂, account peaks, pack lives, daily peaks and 24 trace frames. Links index config.nodes and specify sent and received kWh for PV, Pack or Charge. The lower-level simulate(data, config, mode, day, days, observe) accepts a synchronous account-hour observer for scientific replay. Use full years for economics.

One to 32 nodes, integer account 1–9999, hours [start,end), positive feeder and transformer kVA. Capacity kWh, aggregate inverter power kW, existing and extra kWp, efficiency fractions 0.5–1, reserve 0.1–1. A meter array replaces a group's demand with 8,760 nonnegative hourly gross kWh readings. The optional browser CSV uses timestamp,kwh with 2025-01-01T00:00 through 2025-12-31T23:00 in order. Never paste private JSON into a public issue. Downloaded plans contain summaries. See [model and limitations](reports/v4_4/README.md).

## V4.4 design experiments

Open /plant/#design. The module lab-worker.mjs accepts a local message with c (validated draft), placement (distributed or central), and mode (P, G, Q or O). It emits progress followed by rows or an error. Budget filtering stays on the client. No remote optimization or meter endpoint was added.

For Node use study(data, config, mode, observe, days) in frontend/plant/design.mjs. The default is 365 days. Short runs are for verification only. The optional observer receives zero-based hour, account ID, group records, active node injections in kW and the AC result. Compare accounts within the same model. price(result, baseline) adds discounted economics and screening status. frontier(rows, budget) selects nondominated eligible choices. See [assumptions and benchmark keys](reports/v4_4/investigation/README.md).
