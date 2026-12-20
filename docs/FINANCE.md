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
has independent memory. No persistent customer data or job queue is needed
for the measured defaults. Browser timeout is 150 seconds. Cold hosting,
slow convergence and simultaneous users can exceed interactive limits.

From the repository root with the virtual environment active, run the README
test commands, then the following in separate terminals as appropriate.

```bash
python -m scripts.benchmark_finance
python -m uvicorn src.server:app --port 8077
# With the server running
npm install --prefix /tmp/lab-browser --no-save playwright@1.56.1
/tmp/lab-browser/node_modules/.bin/playwright install chromium
NODE_PATH=/tmp/lab-browser/node_modules LAB_SHOTS=/tmp/lab node scripts/finance_browser.cjs
python scripts/finance_smoke.py /tmp/lab-reference.json
```

Push feature/geosmart-v4 and require a passing tests workflow for the exact
commit. Refresh refs, verify ancestry and fast-forward main only when safe.
Check main CI, Render /finance/config and the Pages workflow. From the release
checkout run `python scripts/finance_smoke.py /tmp/lab-reference.json --live`.
It compares 23 API responses, omitting timing and checking runtime revision
separately, and compares five Pages files byte-for-byte with Git. An absent
RENDER_GIT_COMMIT leaves backend revision unverified. Set LAB_URL to the
Pages URL for a live Chromium run. On failure inspect deployment logs and
the failing comparison before a forward fix or an approved revert commit.
Keep the pre-release backup and avoid history rewrites.
