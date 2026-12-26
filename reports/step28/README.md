# Step 28 · Engineering validation and release review

**Decision** — Ready for review as a simulated engineering research prototype. No operational grid certification, hardware qualification or investment recommendation. No production change was made. Review [release notes, approval gates and rollback](../../RELEASE.md) before promotion.

## Baseline and scope

The initial development tree had no tracked changes. The pre-existing untracked submission directory was excluded. Local and remote main and feature/geosmart-v4 pointed to a69d278. GitHub reported successful main tests (50660818904) and Pages deployment (51757703596). No later Step 28 specification was found in the tracked project or commit messages. The prior reports through Step 27.19 were used as hypotheses and regression fixtures. The remaining project work was bounded to correctness, reproducibility, resource usage, usability and release safety.

### What the replay established

The [complete offline study](../../scripts/study_v42.py) was regenerated. [Comparison](../../scripts/verify_study.py) found exact JSON equality with [the archived evidence](../v4_2/evidence.json) across matched strategies, sampled frontier, scenarios, one- and two-hour sizing, and sensitivity. Only elapsed times, Linux peak RSS and the source/config digest were excluded. This comparison retains the actual weather hashes, inputs, dispatch metrics, diagnostics and monetary values. The final inference-thread change affects the planner alone.

| Jaipur 2025 balanced case | Recomputed result |
| --- | ---: |
| Requested service, 10 MW for two hours per day | 7,300 MWh |
| Eligible energy | 6,639.39 MWh (90.95%) |
| Fully delivered events | 92/365 (25.21%) |
| Residential peak | 45.895 MW |
| Synthetic balanced AC snapshots | 8,760 |
| Failed solves / hours violating limits | 0 / 0 |
| Minimum voltage / maximum line loading | 0.96012 pu / 98.798% |
| Aggregate participation NPV, existing owners | −₹93.745 million |
| Aggregate purchase-and-join NPV | −₹326.396 million |

The reported peak is residential demand. The synthetic upstream grid peak including losses and other demand was 51.016 MW. The solver recorded 92 hours of reverse flow, allowed under the selected limits. That count is independent of the 92 complete calls. An energy fraction can hide missed hourly targets. Under the original payments, the aggregator and utility NPVs of ₹22.732 million and ₹71.013 million offset the aggregate household loss. No prices or acceptance limits were changed to make this result attractive.

Neither 1 nor 3 MW satisfied at least 95% complete events **and** zero AC violations in each of 2024 and 2025 for either duration. For example, 1 MW over one hour delivered every call in 2024 but violated network limits in two hours. Both sizing studies returned `no_validated_candidate`. The smaller 2023 replay is a retrospective diagnostic. It cannot establish prospective firm service.

### Independent checks and assumptions

* [Telemetry](../../scripts/test_twin_telemetry.py) checks hourly battery energy and site balance, SOC bounds, simultaneous charging and discharging, cold lockout and agreement with the original KPI path. [Twin API checks](../../scripts/test_twin_api.py) include continuity, leap day and comparisons.
* [Pack tests](../../tests/test_uncertainty.py) compare the RC update against the closed form and exercise stress assumptions and periodic closure. [Dispatch equivalence](../../tests/test_dispatch_equivalence.py) and [multi-objective tests](../../tests/test_multi.py) independently check cohort energy, temperatures, chronology, event caps, AC limits and infeasible cases.
* [Financial audit](../../tests/test_finance_audit.py) and [lifetime tests](../../scripts/test_finance_v4.py) cover discounted cash flows, replacements, zero storage, incremental value and financing. The default local site returned incremental NPV of −₹20,374.78. The [equations](../../docs/EQUATIONS.md) distinguish the 11-year planner from the configurable Financial Lab.
* The saved model was rescored using the local generated grid with SHA-256 `580e919500b0ba0fed9629e7644b185cd1b141659193b9e241ca2c9c18dbdf77`. Residential and industrial annual savings R² were 0.9921 and 0.9887. The respective 472 and 369 held-out cases gave 85.17% and 84.55% interval coverage. These are simulated holdouts drawn from the same cities, with no external field observations. The existing weights were retained. Two sample training simulations were exercised separately without overwriting the dataset.

## Software and deployment evidence

The final local run passed **261 engineering checks**. Pytest passed 156 cases in 193.48 seconds. The standalone checks comprised 7 telemetry, 10 twin API, 52 VPP and 36 finance checks. The original suite contained 146 pytest cases. The ten additions cover PV cache equivalence, six API families with invalid input, streamed body limits and handle privacy, small roofs and blank cities, and deterministic training partitions. The browser matrix exercised the final dashboard before the planner-only thread bound. All five engineering suites and the 23 local API cases were rerun with that bound.

* The existing Chromium dashboard checks passed 27/27. Chromium, Firefox and WebKit each passed 17 managed-study and 21 dispatch checks, 141 existing browser checks overall. The added suite passed on all three engines at mobile and desktop widths. It checks keyboard focus, Escape, breakpoint behavior, retry guidance, stale export prevention and inert HTML error strings. One initial Chromium assertion ran before the viewport change event. The test now waits for the actual sidebar state. Tests used Playwright 1.56.1, with WebKit libraries staged under /tmp. No physical-device or assistive-technology certification is implied.
* Production was checked against the **original** revision. Render reported a69d278. All 23 API comparisons passed within the existing smoke tolerances, as did nine byte-level Pages comparisons. Live Chromium passed 24 dashboard, 15 managed-study and 19 dispatch checks. An initial dashboard attempt encountered a busy VPP slot during concurrent API checks. The separate retry passed. Production stress testing was excluded.
* The first public health request took 56.42 s. A concurrent configuration request took 38.13 s. These observations include network, scheduling and possible hosting wake-up. They do not isolate Render boot time. No Render instance metrics were available.
* Local dependency checks, Python compilation, OpenAPI generation (27 paths), JavaScript syntax, mirror and whitespace checks passed. A temporary directory containing the Docker COPY inputs served the expected app entry point, returned a recommendation and produced 24 hourly rows. Docker and Podman were unavailable locally. The actual non-root image build, container HTTP smoke and new hosted CI remain release gates.

## Before and after performance

[Raw observations](benchmarks.json) include all three loopback runs and the separate process measurements. The original server ran at a69d278. The intermediate server ran at 7916684. The final server used the Step 28 tree with bounded LightGBM prediction threads. Uvicorn ran locally on Linux/WSL with Python 3.12, one worker, OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=2. Wall times are seconds. Peak memory is process RSS in MiB.

| Loopback measurement | Original | Intermediate | Final |
| --- | ---: | ---: | ---: |
| Process launch to first health response | 26.147 | 41.540 | 36.553 |
| Cold economics job completion | 1.984 | 4.332 | 4.776 |
| Three distinct clients, median completion | 3.589 | 7.076 | 8.112 |
| Six distinct clients, median among four accepted | 4.035 | 8.771 | 10.000 |
| Three identical clients, median completion | 1.762 | 3.515 | 4.186 |
| Repeat of first cached job | 0.010 | 0.025 | 0.025 |
| Peak sampled RSS during job batches | 360.98 | 335.32 | 337.00 |
| Default recommendation including exact simulations | 1.127 | 3.288 | 2.773 |
| 23-request local smoke | 5.83 | 13.10 | 13.75 |

Each run used a fresh server, one batch per row, distinct seeds for 1/3/6 clients, then three identical submissions and a repeat of the first seed. All 11 accepted initial subscriptions completed. Two of six distinct submissions received the expected 429 each time. Three identical clients shared one computation. The repeat also completed. The highest within-batch p95 health latency reached 989 ms in the final run. Completion includes polling every 200 ms, result download and decoding. RSS samples follow health probes approximately every 100 ms and can miss short peaks. The repeated result can already be ready on the first poll.

Peak observed job memory fell about 6.6%. End-to-end latency was materially worse in the later runs, including unchanged fleet code. These small sequential batches on a shared machine with other verification work do not establish causation or a service-level guarantee. Hosting delay is absent from loopback. Treat contention and tail latency as release limitations.

A separate process comparison pinned CPUs 0 and 1, alternating original, intermediate, intermediate, original against Git archives on the Linux filesystem. Mean application import fell from 42.51 to 35.78 s, including Python library loading. Maximum process high-water RSS across the two runs fell from 387.05 to 307.62 MiB. Direct mean economics time rose from 3.84 to 4.67 s. Mean repeat took 0.245 and 0.205 ms respectively. Mean first planner time rose from 2.40 to 3.29 s. Deferring unrequested PV profiles reduces startup work and shifts some work into first use. The planner recalculates annual outcomes even on a warm request.

Under concurrent verification an intermediate test measured 156.96 ms for the scoring stage against a 150 ms limit. Prediction now explicitly uses two threads instead of inheriting the saved all-core training setting. The unchanged test passed on rerun. Three additional default runs measured 48.12, 79.68 and 45.72 ms for scoring. Their numerical outputs matched the baseline. This is only a portion of request time. Across all 23 original and final API fixtures, differences were confined to explanatory text, API version, code digests and scoring time.

## Reproduce

Use the [README environment and five suites](../../README.md#run-locally) first. The full study is offline. Run the benchmark in a fresh process. The optional holdout check needs the original generated training grid and row order. A fresh clone contains the model, evaluation report and weather files but omits that ignored grid.

```sh
export PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python -m scripts.study_v42 > /tmp/gs-study.json
python scripts/verify_study.py /tmp/gs-study.json
taskset -c 0,1 python scripts/release_benchmark.py
# Only with matching local dataset
python -m scripts.verify_holdout
```

For a historical checkout use the release benchmark script by absolute path and set PYTHONPATH to the target checkout. For HTTP tests, start a fresh `python -m uvicorn src.server:app --host 127.0.0.1 --port 8077 --no-access-log`. In another terminal with the same environment, set SERVER_PID to the PID printed by Uvicorn.

```sh
python scripts/load_v41.py "$SERVER_PID"
python -c 'from scripts.load_v41 import measure; import sys; print(measure(int(sys.argv[1]), 1))' "$SERVER_PID"
python scripts/finance_smoke.py /tmp/gs-reference.json
```

Restart the local server before browser verification to reset subscriptions. Use a supported Linux environment with the browser dependencies installed.

```sh
npm install --prefix /tmp/gs-browser --no-save playwright@1.56.1
/tmp/gs-browser/node_modules/.bin/playwright install --with-deps chromium firefox webkit
export NODE_PATH=/tmp/gs-browser/node_modules
node scripts/finance_browser.cjs
for browser in chromium firefox webkit; do
  for suite in v41 v42 release; do
    BROWSER="$browser" node "scripts/${suite}_browser.cjs"
  done
done
```

## Unresolved experimental limits

Archived weather, synthetic consumption and outages, representative cohorts, lumped thermal dynamics and repeated-year financial assumptions limit generalization. The solar archive request did not specify a single source model. Real utility topology, measured customer baselines, field reliability, protection, communications, approved contracts and tariff eligibility remain unverified. Pack resistance, heat capacity, PCM behavior, charge lockout, efficiency and ageing require independent bench and chamber calibration followed by out-of-sample validation. No physical work or field deployment is represented here.
