# Geo-Smart BESS engineering architecture

## Entry points and data flow

The dashboard is static HTML, CSS and JavaScript. GitHub Pages serves `docs/` and sends studies to Render. FastAPI serves `frontend/` and handles same-origin studies. Edit the Pages files, copy corresponding runtime files into `frontend/`, then run the mirror check below. Only EQUATIONS.md and FINANCE.md belong exclusively in docs. The climate generator updates both copies. Saved planner examples are illustrative snapshots. Their numeric contents are independent of live API changes.

```text
Open-Meteo archive → weather Parquet ─┬→ climate summary → static dashboard
                                    ├→ PV + load + outage → site twin → bill → lifetime DCF
                                    └→ population cohorts → fleet replay → AC checks + settlement
site twin → simulation dataset → sector models + CQR → rank candidates → replay winner and PV-only
dashboard → src.server:app → validation → synchronous calculation or managed study → JSON / CSV in browser
```

* The numbered Python files preserve the original offline workflow. Only load trusted joblib artifacts. The ASGI entry point imports the planner once. The planner shares the site's weather reader and passes a fixed one-kWp profile to both annual runs for each seed. Direct twin callers compute PV from their own weather. The dataset builder uses the same explicit profile input in worker processes.
* `twin_api` validates site, sector, date and weather continuity. `03_physics_twin` uses hourly IST steps, local generation, battery state, thermal guard and outage rules. A selected day inherits earlier hours. `finance_physics` uses matched inputs and checks periodic closure. See [equations](docs/EQUATIONS.md) for which studies use fixed initial conditions.
* `vpp_engine` implements historical dispatch and retains the scalar reference for equivalence tests. `vpp_services` measures eligible service relative to independent operation. `vpp_finance` reconciles accounts. `distribution` solves snapshots. `predictive` and `multi_dispatch` plan with linear programs. `multi_studies` scores realized dispatch using `grid_limits`. Forecast feasibility alone cannot establish electrical compliance. `uncertainty` changes assumed pack properties and replays settlement.
* `finance_api` coordinates cached studies. `finance_v4` discounts annual flows and replacements. `finance_sensitivity` and `finance_break_even` reuse physical runs for appropriate pricing changes. The policy estimator is a separate rule-based screen using nominal roof area and simple payback. A panel count is indicative and requires a layout check.

## Resource ownership

One Uvicorn process owns the job records, caches and simulation lock. A FIFO worker serializes managed studies with synchronous fleet and financial runs. The planner, site twin and lightweight reads do not take that lock. A client disconnect does not guarantee that a synchronous calculation stops. Native solves can outlast a cooperative cancellation request. Do not add workers or replicas without shared job storage, ownership and admission control.

| Data | Retention within one process |
| --- | --- |
| Validated weather and unit PV | Separate 16-entry LRU caches. PV arrays are read-only |
| Site scenarios and fleets | Eight sites and one fleet, 600 s |
| Financial results | 16 entries, 120 s |
| Multi-objective summaries and sizing | 18 summaries and two sizing results, 300 s |
| Job subscriptions | 32 total, four distinct active jobs, 300 s after terminal state |

Model digests cover Python source and JSON configuration. Weather hashes identify the city files. Use identical files and dependency versions when comparing deployments. Restart after replacing any input. An empty cache shifts computation to the first request for a given site. The health route indicates process readiness only. Verify simulation endpoints as well.

## Verification and release boundaries

```sh
diff -qr --exclude EQUATIONS.md --exclude FINANCE.md docs frontend
git diff --check
python -m pip check
python -m compileall -q src scripts tests
for file in docs/js/*.js scripts/*browser.cjs; do node --check "$file"; done
```

[API contracts](API.md) · [Step 28 results and rollout](reports/step28/README.md) · [Detailed studies](reports/v4_2/README.md)

## V4.4 browser-local campus model

scripts/plant_data.py freezes public PV yield and temperature from the twin and translates legacy presets into group inventories. scripts/plant_catalogue.py extracts directory names separately. Campus Intelligence links to plant/ on both FastAPI and Pages. app.mjs owns a transient draft, private CSV ingestion, playback, annual views and plain-text plan export. worker.mjs loads only local data and uses engine.mjs to group by account, construct hourly service, route PV, dispatch thermal packs, enforce terminal conditions and price each case. Changing inputs discards the previous run. No job handles or server caches are shared with the existing campus module.

scripts/plant_study.mjs runs the same code under Node. scripts/plant_ac.py consumes the public injection stream through the existing balanced AC solver. Its alternate physical-loss estimate remains outside settlement and indicates a need for reverse-flow control. See [V4.4 methods](reports/v4_4/README.md).

## Controller investigation

The legacy playback keeps the fixed transfer-loss boundary to preserve earlier results. The design lab uses a separate worker with the same data, profile, thermal and service functions. Its star-network solver iterates branch current, transformer current and squared bus voltages. The independent Python solver rechecks signed injections and reconstructs bills from slack imports. Causal policies only observe current or historical demand, PV and temperature. A prospective dark-hour reserve trajectory replaces charge cancellation for those policies. Future-aware daily scheduling and the SciPy mixed-integer program are separate references. No server optimization queue is required. See [controller comparison](reports/v4_4/investigation/README.md).
