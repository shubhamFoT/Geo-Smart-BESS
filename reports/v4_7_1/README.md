# Geo-Smart BESS V4.7.1 · Local product review

This comparison starts at `5279eb1`. The production branch, historical studies and submissions are unchanged. These are subsequent decision-support demonstrations. No hardware is controlled.

## What a visitor sees

Overview now leads to planning, campus analysis and three saved examples. The sidebar groups tools by purpose. Existing engineering routes, documentation, historical demonstrations and concept workspaces remain reachable. The campus form starts with a site, physical constraints and hours. Analyse Campus opens a weekday flow chart and hourly slider, then View recommendations opens the four outcome groups. Advanced Engineering & Evidence opens the original audit, with separate entry points for live studies, network analysis and evidence.

| Chromium at 900 px height | Before | After |
| --- | ---: | ---: |
| Desktop overview controls in view | 22 | 20 |
| Mobile overview controls in view | 8 | 7 |
| Desktop campus controls in view | 26 | 25 |
| Mobile campus controls in view | 12 | 12 |
| Initial decoded bytes | 160,091 | 175,397 |
| Initial files, HTML and linked CSS/JS | 11 | 12 |
| Initial bytes, gzip per file | 42,069 | 47,330 |
| Cumulative decoded bytes through campus entry | 774,012 | 659,888 |

[Before measurements](before.json) and [after measurements](after.json) use the same local static hosting, fresh pages and Chromium. Counts include partially visible links, sidebar controls, fields and disclosure summaries. Mobile campus control count is unchanged. The main change is what is shown first. On desktop the old audit report was two actions from Overview via Campus and step 8. The new featured study reaches the recommendation in two actions, or three via the editable default form. The previous report had no equivalent four-group summary. These are route counts, with no measured time-to-understanding or participant study.

The shell adds 15,306 decoded bytes, including shared readiness and the new overview. Campus entry saves 114,124 cumulative bytes. The saved flow and recommendation required no further downloads in this capture. Edited annual runs start in a worker on submission. One local Python import sample per checkout measured 3.08 s and 181.25 MiB peak RSS before, 0.97 s and 180.77 MiB after. Cache state and concurrent load varied. No backend speedup or production cold-start estimate follows from these samples.

### Screenshots

| View | Desktop 1440 | Mobile 375 |
| --- | --- | --- |
| Overview | [Before](before-overview-1440.jpg) · [After](after-overview-1440.jpg) | [Before](before-overview-375.jpg) · [After](after-overview-375.jpg) |
| Campus | [Before](before-campus-1440.jpg) · [After](after-campus-1440.jpg) | [Before](before-campus-375.jpg) · [After](after-campus-375.jpg) |
| Energy flow | [After](after-flow-1440.jpg) | [After](after-flow-375.jpg) |
| Recommendations | [After](after-strategy-1440.jpg) | [After](after-strategy-375.jpg) |

## How to interpret the results

Campus uses the V4.7 hourly profiles, AC screening, dispatch, economic calculations, weather archives and hardware catalogue. The compact geography component also serves Geo-Planner and links to Climate Intelligence. Institutional loads do not enter the residential predictor. Gandhinagar uses the ERA5 archive. City profiles such as Delhi are proxies. The illustrative hourly comparison shows Friday 10 January 2025 for existing assets, expanded solar and a combined configuration. The annual ranking also considers other scenarios. A flow snapshot does not describe every winning configuration.

The default plans retain the archived cases and evaluate six additional TOPCon alternatives per site. The ranking selects the highest NPV among passing candidates. These are finite comparisons of two generic module families. Differences in module response, catalogue pricing and configuration matter. No manufacturer performance or globally optimal capacity is established.

| Illustrative case | Added solar | Investment | Yearly bill saving | 11-year NPV | Grid purchases avoided per year |
| --- | --- | ---: | ---: | ---: | ---: |
| IIT Gandhinagar, F with demand measures | 1,200 kWp TOPCon | ₹5.17 crore | ₹1.58 crore | ₹5.74 crore | 2,085 MWh |
| DU North, F with demand measures | 960 kWp Mono PERC | ₹3.75 crore | ₹82.29 lakh | ₹1.85 crore | 1,068 MWh |
| FoT building, E solar only | 50 kWp TOPCon | ₹21.50 lakh | ₹6.47 lakh | ₹23.12 lakh | 81 MWh |

DU illustrates why generation and financial rankings differ. Under equal added capacity, TOPCon adds 1,554 MWh/year against 1,461 for Mono PERC. Solar-only NPV favours Mono PERC at ₹1.81 crore against ₹1.63 crore. The best matched battery additions reduce NPV by ₹49.80 lakh at IITGN and ₹20.92 lakh at DU. FoT has no proposed battery to rank. These comparisons have their own scope and do not supersede historical central-storage findings.

IITGN already shares solar, with 500 kWp documented. The hostel and academic additions of 900 and 300 kWp are hypothetical. Roof blanks retain proposals with unknown feasibility. Entered roofs constrain new capacity after the existing footprint and clearances, rounded down to 0.1 kWp. Confirm actual roofs, structural limits, meter boundaries and single-line diagrams. DU keeps nine accounts separate. FoT covers the proposed building alone. Building allocations, loads and schedules are synthetic. Verify consumption, controls costs and hourly flexibility before investment. Sharing and shifting do not count as energy conserved.

The comparison repeats 2025 over eleven years at 8% real discount and 1% annual maintenance. Export defaults to zero. Rates and cost estimates are illustrative. The average import factor of 0.727 kg CO₂/kWh measures an accounting change. Marginal emissions and carbon credits are outside scope. Verify tariffs, export eligibility and vendor quotations independently.

## Recovery behaviour

Try `#campus/iitgn/flow`, `#campus/north/5`, `#campus/building/strategy` and `#finance/2`. Edited campus runs are session-only. Refreshing a local-result URL asks for a fresh analysis. Do not use institutional readings for public demonstrations. The separate live campus tool submits explicitly provided data to the server.

One shared connection check validates health and version compatibility. A short readiness cache avoids duplicate probes. Connection attempts have backoff, cancellation and a 150-second ceiling. A successful check leaves individual service errors visible. Calculation requests are never automatically replayed. Cancelling a browser request cannot guarantee remote computation has stopped. Navigation and saved demonstrations remain available with the API blocked while static assets are reachable. Full offline caching of the website is outside scope.

## Validation and reproduction

Use Python 3.12, Node with the mock timers API, and Playwright 1.56.1 with its three matching engines. The checked-in workflow `.github/workflows/tests.yml` lists the full commands and environment. Run from the repository root in a disposable checkout for regeneration.

```bash
export PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python -m pip install -r requirements-test.txt
python -m pip check
python -m pytest tests -q
python -m scripts.test_twin_telemetry
python -m scripts.test_twin_api
python -m scripts.test_vpp
python -m scripts.test_finance_v4
python -m scripts.verify47
sha256sum -c --quiet reports/v4_5/SHA256SUMS
python -m scripts.benchmark46
for file in tests/*.mjs
do
  node "$file" || exit 1
done
diff -qr --exclude EQUATIONS.md --exclude FINANCE.md docs frontend
```

Regenerate the three public plans only when needed with `node scripts/strategy471.mjs`. Check the resulting diff against the committed plans. The script reads the archived baseline and writes only the versioned plan files. No historical simulation was regenerated during integration testing.

For browser reproduction, start `python -m uvicorn src.server:app --host 127.0.0.1 --port 8077 --no-access-log`. Use `BROWSER=chromium node scripts/product471_browser.cjs` and repeat with firefox and webkit. Follow CI for the full matrix, including restarting the server before the campus tests to clear retained job handles. For snapshots run the two static servers in separate terminals, from the same repository root.

```bash
old=$(mktemp -d)
git archive 5279eb1 docs | tar -x -C "$old"
python -m http.server 8177 --bind 127.0.0.1 --directory "$old/docs"
# Second terminal
python -m http.server 8179 --bind 127.0.0.1 --directory docs
# Third terminal
node scripts/ux471.cjs before
node scripts/ux471.cjs after
```

### Local results

- Python passed 194 tests in 78.81 s. Two dependency deprecations concern OpenTelemetry logs and Starlette TestClient. Dependency checks, telemetry, Twin API, 52 VPP checks, 36 finance checks, OpenAPI paths, V4.5 manifest and V4.7 Financial Lab and energy identities passed.
- JavaScript passed 36 tests across six files. The new plan tests compare historical inputs, exact baseline NPVs and 24 hourly samples per displayed mode, with hourly residual below 0.000001 and annual residual below 0.0001 in energy units. Storage residual is below 0.00001. Roof checks exercise an infeasible roof and bounded sizing for both panel families.
- Controlled readiness tests include immediate, 30, 60 and 120 second responses, overlapping callers, cancellation, failure and recovery. The product journey passed 15 browser and width combinations, with a blocked health check, a saved demonstration, recovery and unchanged recommendations. At 390 px it also exercises a local worker, stale-result protection and cancellation.
- Live campus tests initially exposed a stale settings cancellation handler that stopped submission. Clearing it after configuration loaded restored the submit action. A separate run hit the shared test server's 32-handle retention limit. A fresh process resolved this without changing limits. Both widths passed in each browser, including CSV validation and export privacy.
- Chromium, Firefox and WebKit passed v41, v42, release, campus, plant, v45, evidence, guide47, navigation47 and product471. The separate Chromium finance journey passed 27 checks. Workspace keyboard and overflow checks covered 375, 390, 768, 820, 1024, 1366 and 1440 px. Route checks included history, invalid hashes, Financial Lab refresh, campus audit restoration and legacy demo query strings. Runtime mirrors and JavaScript syntax passed.
- Accessibility observations cover keyboard navigation, focus, labels, text status, reduced motion and overflow. No human screen-reader trial, formal accessibility certification, physical hardware check or production latency measurement was conducted. Docker was unavailable locally. The existing non-root container check remains in CI.

### Change history and release boundary

| Local commit | Scope |
| --- | --- |
| `71f26da` | Shared workspace, navigation, overview and original screenshots |
| `a5c0175` | Campus stages, saved comparisons and browser worker |
| `e0208ac` | Shared climate summary and catalogue context |
| `90a57c3` | On-demand engineering workspace and compatibility routes |
| `753c3a2` | Readiness manager, route recovery and responsive journey checks |
| `4.7.1/6` | Live form fix, wider layout tests, final measurements and this report |

Use `git log --oneline 5279eb1..HEAD` to resolve the last checkpoint. No release action has been taken. Retain the current production baseline pending review and successful container validation. A separate clean baseline for comparison can be opened with `git worktree add --detach ../geosmart-baseline-471 5279eb1`. This leaves the candidate branch and any local work intact.
