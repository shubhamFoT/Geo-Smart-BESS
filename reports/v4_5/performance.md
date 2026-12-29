# V4.5 local performance

[Baseline JSONL](before.jsonl) · [Candidate JSONL](after.jsonl) · [Harness](../../scripts/profile_v45.py)

Each cell in ms gives median / nearest-rank p95. For three observations p95 is simply the maximum. MiB is the median cumulative Linux Python process high-water mark at that stage. Child processes such as Node are excluded from memory. Stage times overlap for model loading. The process launch row times a child interpreter from the harness. Import covers the application, while first and warm time in-process FastAPI TestClient health requests after import. These measurements exclude network, image scheduling, internet and Render wake-up time.

| Stage | n | Before ms | MiB | After ms | MiB |
|---|---:|---:|---:|---:|---:|
| python | 3 | 92.233 / 114.423 | 12.1 | 96.201 / 104.149 | 11.8 |
| model | 3 | 15172.851 / 15253.388 | 242.2 | 8374.508 / 9898.861 | 308.8 |
| import | 3 | 36938.412 / 37011.841 | 249.8 | 26977.053 / 30045.155 | 171.6 |
| first | 3 | 375.505 / 381.853 | 251.8 | 363.444 / 385.333 | 174.0 |
| warm | 30 | 11.819 / 15.798 | 251.9 | 12.009 / 14.920 | 174.1 |
| weather | 3 | 543.007 / 857.646 | 288.4 | 369.079 / 481.387 | 207.0 |
| weather_repeat | 3 | 0.002 / 0.003 | 288.4 | 9.126 / 10.656 | 207.0 |
| simulate/day | 3 | 448.980 / 487.046 | 303.5 | 470.369 / 501.083 | 225.0 |
| simulate/day_repeat | 3 | 311.539 / 314.032 | 303.8 | 24.775 / 25.686 | 225.0 |
| simulate/year | 3 | 271.798 / 333.714 | 303.9 | 355.809 / 380.079 | 225.4 |
| simulate/year_repeat | 3 | 260.691 / 308.629 | 303.9 | 21.464 / 22.662 | 225.4 |
| vpp/simulate | 3 | 2048.174 / 2123.354 | 311.7 | 2516.689 / 2595.423 | 238.1 |
| vpp/simulate_repeat | 3 | 1970.612 / 2945.234 | 312.2 | 26.133 / 26.347 | 238.1 |
| recommend | 3 | 2763.318 / 3985.279 | 312.2 | 12790.568 / 15879.994 | 308.9 |
| recommend_repeat | 3 | 2270.841 / 2659.468 | 312.2 | 2739.493 / 2785.355 | 308.9 |
| four_daily | 3 | 1897.856 / 1930.300 | 344.8 | 84.893 / 86.446 | 308.9 |
| campus | 3 | 315.375 / 330.895 | 344.8 | 464.508 / 471.187 | 315.7 |
| campus_vpp | 3 | 3847.318 / 4093.029 | 344.8 | 5056.641 / 5783.574 | 315.7 |
| milp | 3 | 73.958 / 137.072 | 344.8 | 99.155 / 99.978 | 315.8 |

## Method and interpretation

Use Python 3.12.3, pinned requirements, Node 24.24, `PYTHONPATH=.`, `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=2`. Run `python scripts/profile_v45.py` in three fresh processes per checkout. Use the harness from b304854 for baseline 489d2e1. The harness times joblib.load through an import hook. Timings are local WSL observations on the mounted project and virtual environment. Background validation and host scheduling varied. Inputs, call order, thread budgets and process model were controlled. Small differences and tail estimates are noisy. No Render timing or production throughput is inferred.

The workload uses default requests and a first Jaipur 2025 weather read. Daily Twin runs the whole year for chronological state. A repeat immediately follows each endpoint. Four simultaneous identical daily requests follow the warm-up. The separate legacy campus study uses FoT. Campus VPP includes Node startup and ten IITGN annual comparisons. MILP times the IITGN flexible-task benchmark on 16 May with the SciPy import and input generation outside the timer.

The model previously loaded during import. Its cost moved to the first planner call, after other dependencies have already loaded. The model row therefore has different cumulative RSS and dependency costs. Import memory fell but the planner still needs the full bundle. The initial planner request is substantially slower and may wait for a sleeping service as well. The saved planner examples provide immediate access to fixed results. A new scenario must wait for computation.

Warm health, daily Twin, annual VPP and cached replies met the requested local targets. Only repeat hits and startup show clear benefits. The four-client result measures reuse of the same completed calculation. It is not four distinct simulations in parallel. Weather filtering avoids materializing unused years. Revalidating archive metadata costs more on this mounted filesystem than the previous in-memory lookup. First annual Twin, annual VPP and campus timings do not demonstrate faster solvers. No approximations or altered timesteps were introduced.

## Static assets

`python scripts/overview_bytes.py` counts the HTML, referenced stylesheets, startup scripts and baseline preset JSON. Initial static reads fell from 17 files and 402,743 bytes to 10 and 155,643 bytes. Separately gzipping each file estimates 102,351 versus 40,678 bytes. These are file counts and sizes, independent of actual Pages content encoding, request caching and round trips. The overview previously also started a metrics request. The five simulation artifacts total 341,829 bytes on disk, fetched individually on demand.

## Contention

[Loopback load results](load.json) came from `scripts/load_v41.py PID` on one local Uvicorn worker after the 23-route smoke run. RSS samples include the loaded planner. Six distinct economics jobs produced four completions and two deliberate HTTP 429 rejections. Three identical jobs produced three completions with two shared subscriptions. No accepted job failed. Peak sampled RSS reached 359.8 MiB. A Python process high-water mark does not bound a container's total memory, native allocations or a worst-case export.

Warm unloaded health met the 500 ms target. Under active work health p50 was 29–49 ms, but p95 ranged from 637 to 1,045 ms. Health bypasses the compute gate. Python dispatch, serialization and scheduling still share one process and CPU time. The tighter hosted CPU budget may increase contention. Use Retry-After, queue stages and the static mode during overload. The small load sample does not establish a sustained service level.

A separate instrumented default planner trace counted 36 annual simulation calls. Annual replay dominated the traced time. The sub-150 ms engineering test applies to surrogate scoring and financial ranking alone. Full recommendation latency includes exact replay, weather and possible lazy loading. A single feature matrix avoids repeated DataFrame conversion. Sequential state of charge, temperature and reserve updates rule out replacing the hourly loop with independent timesteps.
