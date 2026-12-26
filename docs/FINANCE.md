# Financial Lab · site and feeder valuation

The production entry point is `src.server:app`. Its router in
`src/finance_api.py` calls the same periodic sensitivity, threshold and
fleet settlement engines used by the research scripts. The dashboard
mounts `finance-v4.js` from the existing V4 router. SVG plots and tables
share the returned data. Leaving the module aborts requests and removes
the view. API errors have an explicit retry and no sample result.

## HTTP reference

Use JSON bodies for POST and the [interactive schema](https://geo-smart-bess.onrender.com/docs)
for model definitions. All paths below are relative to the API origin.

| Method | Path | Inputs and result |
|---|---|---|
| GET | /finance/config | Cities, catalogue, years, axis names, limits, defaults and release metadata |
| POST | /finance/evaluate | Optional site and economics, four summaries, capital, bills, debt and annual project ledgers |
| POST | /finance/compare | Same inputs, one battery summary per compatible retail policy |
| POST | /finance/sensitivity | Add parameter and 2–41 increasing values for one-dimensional NPV |
| POST | /finance/surface | Add kind and two increasing axes x and y of 2–11 points each, x outermost |
| POST | /finance/break-even | Seven one-at-a-time thresholds and statuses, including nonmonotonic tariff intervals |
| POST | /finance/vpp/services | Optional fleet, fixed_population and event, returns aggregate annual attribution |
| POST | /finance/vpp/economics | Add terms, policy and financial overrides for fleet accounts and annual flows |
| POST | /finance/vpp/feasibility | Same commercial inputs, annual gross revenue bounds, NPVs and current payments |

```bash
API=http://127.0.0.1:8077/finance
curl -fsS "$API/config"
curl -fsS "$API/evaluate" --json '{"site":{"city":"jaipur","reserve_pct":20},"economics":{"discount_rate":0.08,"loan_rate":0}}'
curl -fsS "$API/compare" --json '{}'
curl -fsS "$API/sensitivity" --json '{"parameter":"horizon_yr","values":[10,15,20]}'
curl -fsS "$API/surface" --json '{"kind":"A","x":[0,0.5,1],"y":[0.8,1,1.2]}'
curl -fsS "$API/break-even" --json '{}'
curl -fsS "$API/vpp/services" --json '{"event":{"start":20,"end":22,"contracted_kw":10000}}'
curl -fsS "$API/vpp/economics" --json '{"terms":{"energy_inr_kwh":1.6,"share":0.75}}'
curl -fsS "$API/vpp/feasibility" --json '{"fixed_population":true,"terms":{"share":0.5}}'
```

Supply percentages for reserve, initial SOC and critical load. Rates,
eligibility, availability, share and pack subsidy are fractions. Keep inherited
legacy incentive switches off and legacy subsidy_pct at zero. Use economics
for site support. Prices are INR, consumption and pack capacity kWh, PV kWp,
contract demand kVA and service power kW. A multiplier of one retains the
reference price. Omitted or null PV degradation and diesel price use the
catalogue and tariff. An unset replacement multiplier tracks initial pack
pricing. Surface A varies subsidy and import multiplier, B pack and export
multipliers, C discount and storage fade, D peak payment and subsidy.

The site reserve raises the grid-connected SOC floor above the chemistry
and seasonal minima where applicable. It can be spent during outages.
The EV add-on is residential. Industry uses embedded load profiles, requires
ci_tod_kva and has no residential grant. Conditional standard solar support
assumes approval and eligible equipment, without checking local eligibility.
No battery assistance or service price is assured. Dispatch pay uses eligible
non-outage peak discharge. Coordinated fleet service has its own ledger.
No single-site income from that ledger is inferred.

The fleet default matches the 27.6 study population. Use fixed_population
for adoption sweeps. Set contracted_kw to zero when there are no battery homes.
Daily events use IST and exclude the end hour. Fleet terms default to zero
prices. Multiple payment types require explicit stacking. Annual capability
is constant. The NPV interval concerns existing-owner participation, with
all fleet totals in INR. Do not add purchase NPV to participation NPV.

See [equations](EQUATIONS.md) for definitions. Null metrics carry reasons
in the summary. Null thresholds have statuses. A null tariff interval end
means unbounded. HTTP 422 covers invalid combinations and nonconvergence.
The archive is Open-Meteo hourly weather for 2023–25. Demand and outages
are synthetic. The twin and ageing estimates require calibration. Historical
perfect forecasts and an aggregate feeder omit real network constraints,
live BMS signals and forecast errors. Returns and service are simulations.

## Runtime and release

Run a single Uvicorn worker as in the existing Dockerfile. One process-local
lock serializes Financial Lab computations. Contention beyond one second
returns 503 with Retry-After. A browser abort prevents stale display but
does not kill a running engine. Caches hold eight site summaries and one
fleet for ten minutes, plus sixteen operation-specific results for two
minutes. Keys include the model and config snapshot and city weather digest.
All physical fields, year, seed and fleet population mode participate. Site
policy is normalized within sector for dispatch, then reapplied to billing.
Full requests distinguish financial results. Contract changes reuse fleet
dispatch. Restart when changing archives, source or configs. Each worker
has independent memory. No persistent customer database is needed
for the measured defaults. Browser timeout for synchronous calls is 150 seconds. Cold hosting,
slow convergence and simultaneous users can exceed interactive limits.

From the repository root with the virtual environment active, run the README
test commands, then the following in separate terminals as appropriate.

```bash
python -m scripts.benchmark_finance
python -m uvicorn src.server:app --port 8077 --no-access-log
# With the server running
npm install --prefix /tmp/lab-browser --no-save playwright@1.56.1
/tmp/lab-browser/node_modules/.bin/playwright install chromium
NODE_PATH=/tmp/lab-browser/node_modules LAB_SHOTS=/tmp/lab node scripts/finance_browser.cjs
python scripts/finance_smoke.py /tmp/lab-reference.json
```

Follow the [approval and deployment plan](../RELEASE.md). Require green CI for the exact
commit. Refresh refs and verify ancestry before any authorized release.
Check main CI, Render /finance/config and the Pages workflow. From the release
checkout run `python scripts/finance_smoke.py /tmp/lab-reference.json --live`.
It compares 23 API responses, omitting timing and checking runtime revision
separately, and compares nine Pages files byte-for-byte with Git. An absent
RENDER_GIT_COMMIT leaves backend revision unverified. Set LAB_URL to the
Pages URL for a live Chromium run. On failure inspect deployment logs and
the failing comparison before a forward fix or an approved revert commit.
Keep the pre-release backup and avoid history rewrites.

## V4.1 managed studies

Submit JSON to `POST /jobs`. The example below selects an imperfect forecast
with no access to later observations in the fixed-initial-state replay.

```json
{
  "operation": "predictive",
  "inputs": {
    "fleet": {"city":"jaipur","year":2025,"seed":42},
    "event": {"start":20,"end":22,"contracted_kw":10000},
    "terms": {"energy_inr_kwh":1.6,"share":0.75},
    "forecast":"combined",
    "forecast_seed":23,
    "reliability":0.95
  },
  "timeout_s":220
}
```

The 202 response contains a private job_id. Poll `GET /jobs/{job_id}`
about once a second. Read `GET /jobs/{job_id}/result` after completion.
Cancel with `DELETE /jobs/{job_id}`. Status includes stage, elapsed_s,
queue_s and terminal error. Timeouts include the queue. Retry after a
429 or resubmit an expired handle. Treat handles as private and avoid
putting them in analytics or published logs.

| Operation | Inputs | Returned evidence |
|---|---|---|
| economics | Same inputs as /finance/vpp/economics | Annual accounts, transfers, limits and customer NPVs |
| distribution | fleet, day, start_hour, hours (1–72), optional voltage and additional load assumptions | Matched grid, solar, autonomous and coordinated power flows |
| predictive | Commercial inputs plus forecast (combined, demand, solar, perfect), forecast_seed, reliability and optional import_limit_kw | Baseline and LP replay, payments, peak snapshots and historical ratings |
| uncertainty | Commercial inputs plus severity in (0,1] | Three pack assumption cases with the original dispatch rule |

POST examples for the other operations are
`{"operation":"economics"}`,
`{"operation":"distribution","inputs":{"day":"2025-06-17","hours":24}}`
and `{"operation":"uncertainty","inputs":{"severity":0.5}}`.
The Grid & VPP form supplies the distribution day. The Financial Lab
commercial tab uses its own event, customer and hypothetical payment terms.
Only predicted physical dispatch depends on the service request. Repricing
reuses an unchanged plan, including forecast seed, year, physical settings,
availability, window, cap, import target, source and weather identity. A
single plan is cached for at most ten minutes. Stress perturbations run
on demand without retaining all perturbed traces.

The default deployment needs one Uvicorn process and no additional
service. Jobs, handles and caches disappear on restart. Up to four
different tasks can be in flight, one computing at a time. A thread
shares the expensive work lock with the original finance and VPP routes.
Lightweight endpoints remain outside this lock. Max 32 handles, five-minute
terminal retention, 512,000 bytes per result and a 240 s deadline. Cancellation
is cooperative. Review [queue semantics](../reports/v4_1/jobs.md) and
[local acceptance](../reports/v4_1/acceptance.md) before scaling.
For production verification run `node scripts/v41_browser.cjs` with the same
LAB_URL and NODE_PATH as the existing live test. Never run the load probe
against a remote host.

## V4.2 dispatch jobs

Open **VPP economics → Multi-objective optimization**. This study inherits
the fleet, tariff policy, project assumptions and payment form. Grid & VPP
also offers a compact form. Example JSON bodies for `POST /jobs` follow.

```json
{"operation":"multi","inputs":{"forecast":"combined","forecast_seed":23,"limits":{"low_pu":0.95,"import_mw":63},"terms":{"energy_inr_kwh":1.6,"share":0.75}}}
```
```json
{"operation":"frontier","timeout_s":220,"inputs":{"weights":{"service":20,"peak":25,"customer":40,"wear":5,"rebound":10}}}
```
```json
{"operation":"contracts","timeout_s":220,"inputs":{"event":{"start":20,"end":22},"capacities_kw":[1000,3000],"reliability":0.95}}
```

Poll `GET /jobs/{job_id}`, then read `GET /jobs/{job_id}/result` on completion.
Cancel via `DELETE /jobs/{job_id}`. Keep handles private. The existing
single-process queue allows four active computations including waiting work,
one expensive execution at a time and 32 handles. Identical in-flight requests
share computation. The 1–240 second deadline includes waiting. Cancellation is
cooperative. Retry after overload or expiration. Results expire after 300 s,
are limited to 512 kB and disappear on restart. No external worker is required.

Job inputs extend the existing commercial model. Use 2–3 distinct positive
candidate sizes, a fractional reliability target of 0.5–1 and a call inside
the dispatch window. Sizing uses combined forecasts. Other studies accept
`perfect`, `demand`, `solar` and `combined`. Error scale is 0–3. Priorities
are 0–100 with a positive sum. HiGHS permits 50–500 iterations per solve.
No-storage references require zero commitment. Zero commitment has no
delivery fraction. Annual AC failure excludes a sample from dominance and
contract acceptance. See [method](EQUATIONS.md#multi-objective-dispatch).

The cache holds one optimized trace and one underlying fleet. Study summaries
(18) and contract studies (2) expire after five minutes. Model/configuration
and weather digests, population and physical settings distinguish scenarios.
Changes to revenue share, service price, penalty or tariff policy can affect
dispatch. Pure valuation changes can reuse a resident plan. Final settlement
uses simulated imports, exports, eligible service and replacement schedules
once. The gross payment interval holds that dispatch fixed. Re-run after
changing an incentive to measure any dispatch response. Independent purchase
NPV plus participation NPV gives the purchase-and-join result. The consolidated
account cancels internal transfers. No terms represent approved payments.
