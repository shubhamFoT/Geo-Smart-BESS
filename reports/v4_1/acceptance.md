# 27.17 · Local operating envelope

Run in the repository environment on Linux, with the server in its own
terminal. Use the actual PID printed at startup. Recreate the HTTP results
on a fresh server before other jobs consume its handle budget.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 taskset -c 0,1 python -m uvicorn src.server:app --host 127.0.0.1 --port 8077
# Second terminal
python scripts/load_v41.py <server_pid>
python scripts/finance_smoke.py /tmp/v41ref.json
npm install --prefix /tmp/lab-browser --no-save playwright@1.56.1
/tmp/lab-browser/node_modules/.bin/playwright install --with-deps chromium firefox webkit
export NODE_PATH=/tmp/lab-browser/node_modules LAB_SHOTS=/tmp/study-shots
node scripts/finance_browser.cjs
for browser in chromium firefox webkit; do BROWSER="$browser" node scripts/v41_browser.cjs; done
```

### Loopback measurements

Python 3.12 on WSL with the server pinned to logical CPUs 0 and 1. Each row
is a single batch on the same process using default economics and different
seeds, except the shared case. Health probes use separate HTTP requests
about 100 ms apart plus request time. Completion includes status polling
every 200 ms, download and JSON decoding. Queue time comes from the server.
Submission includes HTTP 429. CPU counts user and system ticks for the
server, with 100% equal to one logical CPU. RSS samples use /proc at each
health probe. All pairs give p50 / p95, interpolated within the batch.
The small sample sizes describe this run only. See [raw data](load.json).

| Clients | Completed | HTTP 429 | Submit ms | Queue s | Completion s | Health ms | CPU % | Sampled peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 53 / 53 | .001 / .001 | 3.68 / 3.68 | 35 / 874 | 92.7 | 347.7 |
| 3 | 3 | 0 | 19 / 19 | 3.81 / 7.14 | 7.65 / 11.00 | 31 / 887 | 95.9 | 369.8 |
| 6 | 4 | 2 | 27 / 32 | 5.57 / 10.61 | 9.40 / 14.32 | 34 / 941 | 95.7 | 371.9 |
| 3 identical | 3 | 0 | 19 / 21 | .002 / .002 | 3.59 / 3.60 | 32 / 883 | 90.8 | 371.9 |

Eleven accepted handles completed with no execution failures. Two of
thirteen submissions were refused at capacity. Three identical requests
used one worker execution. Health checks succeeded, with material tail
latency during computation. A previous attempt lost its independently
started server process. The recorded run used a server managed for the
entire test lifetime. The script targets loopback only. No production
stress test was performed.

The 23 local HTTP reference cases completed in 12.2 s. Financial service
attribution took 3.329 s, followed by 0.096 s for economics with the same
physics. Their response fields matched the previous release reference
within 1e-6 absolute or 1e-9 relative tolerance after excluding changing
model identity, revision and scoring time. The Jaipur incremental NPV
remained −₹20,374.78. These HTTP measurements include local request
overhead and use a different CPU allocation from the engine profile.

### Browser checks

The existing Chromium test passed 27 checks in 19.036 s. The new 17
checks passed in Chromium (17.172 s), Firefox (19.201 s) and WebKit
(42.875 s). They cover study submission, a delayed response after
cancellation, HTTP 503 recovery, the 96 default AC solutions, selected
bus and hour, voltage chart, table values, CSV download, controller
comparison, contract sizing, separate customer accounts, stress scenarios,
input invalidation and uncaught exceptions. Only local error and delay
paths are intercepted. Production omits those two checks.

These are desktop browsers with 1440 × 1024, 820 × 1060 and 390 × 844
viewports. Tables and topology scroll within their panels. WSL required
additional Ubuntu runtime libraries for WebKit. Local execution used a
temporary launcher pointing to those extracted libraries and the pinned
Playwright WebKit binary. CI uses Playwright's standard dependency install.
No physical mobile device or iPhone Safari coverage is claimed.

[Network](chromium-network.png) · [Service comparison](chromium-service.png) · [Mobile stress test](webkit-stress.png)

### Regression gate

The first pytest run overlapped browser work on the same CPU allocation.
One existing Geo-Planner scoring check measured 240.45 ms against its
150 ms gate (131 passed, 1 failed). Four isolated default scoring calls
took 34.24–44.53 ms. Limiting inference to one thread gave 49.20–69.07 ms
with identical output. The original inference configuration and threshold
were retained. Run latency-sensitive regression before browser tests.

The full isolated run passed 132 pytest cases in 146.63 s as reported by
pytest, with 19 pre-existing SourceFileLoader.load_module deprecation
warnings. Shell elapsed time including collection and startup was 212.535 s.
Telemetry (7), Twin API (10), VPP (52) and financial mathematics (36)
passed in 2.922, 19.213, 24.906 and 0.549 s respectively. Total shell
elapsed time was 260.188 s, 237 checks including the previous 219.
Python ran from the project virtual environment with the same packages
copied to the Linux temporary filesystem for import speed. The temporary
package tree is unnecessary on native Linux.
