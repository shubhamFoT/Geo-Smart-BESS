# Research and evidence • local V4.6 study

31 December 2026 · branch development/v4.6-research-evidence · baseline 2724050 (v4.5.0) · tested interface 94ce21d. No hosted rollout. [Ledger](PROGRESS.md) · [Audit](evidence_audit.md) · [Annual comparison](comparison.md) · [Registry](../../frontend/evidence/sources.json) · [Reproduction](../../REPRODUCIBILITY.md)

## What changed

The Research & Evidence workspace reads static files on demand, including when the API is unavailable. Five tabs cover institutions, methods, searchable provenance, software validation and unresolved assumptions. Source actions on major dashboard routes explain representative metrics. The campus VPP links the selected case’s import emissions to the national factor. The study exporter adds a version, model revision, input hash, weather fingerprint, ten annual cases, uncertainty context and references. CSV and JSON omit raw private series. The print dialog supports PDF through the browser.

Baseline data, configurations, trained model, experiments and saved demos are unchanged. Legacy Delhi playback retains its original key and inputs. Its nine-building scenario no longer serves as a proposed FoT inventory. The proposed building has three synthetic zones, no shared DU hostels or PG demand and no claimed installed generation. Catalogue entries distinguish limited PV evidence from directory-only templates. Marketing claims about regulatory certainty, planner geographic coverage and field accuracy were narrowed in visible surfaces. Archived narrative remains version-specific.

## Evidence and interpretation

The registry includes 25 external bibliography entries of differing scope, 29 local fingerprints and three inaccessible primary URLs. Review the status before relying on an entry. Original policy scan text was unavailable. Alternative tariff and carbon tables were read where the index failed. The publisher archive supplied the SAM technical report. No DOI has been assigned to this software.

* IITGN NIRF 2026 pp. 2–3 matches the twelve transcribed inputs. The institutional grid already receives PV. No credit is assigned for inventing an existing connection. In AY 2024–25 use increased 11.08% with unchanged built area. Derived intensity was 79.21 kWh/m², renewable generation 3.92% of consumption and conditional yield 1,253 kWh/kWp.
* Installed calendar 2025 case A remains 11.708 GWh synthetic demand at IITGN and 8.128 GWh for the selected DU North footprint. The annual gaps do not justify hourly calibration. The 12 stress cases in [sensitivity.json](../../frontend/evidence/sensitivity.json) have absolute annual balance residuals below 0.000001 kWh. Scaling PV to the reported yield changes G vs A NPV from ₹47.95m to ₹24.43m. The latter is constructed, with no independent validation.
* [Revised AC economics](../v4_4/investigation/economics.json) show that local to coordinated surplus dispatch (V to P) reduces the simulated IITGN bill by ₹41,500 per year with zero extra peak reduction and negative incremental NPV of ₹1.847m in magnitude. Expanded PV alone to coordinated storage (C to P) reduces NPV by ₹7.554m. These comparisons use different baselines. The legacy transfer model still has reverse-flow warnings under independent AC replay.
* [Tariff registry](../../frontend/evidence/tariffs.json) retains 24 illustrative configurations and three separate historical extracts. Delhi apparent energy charges cannot be treated as active energy charges. The CEA 0.727 kg/kWh FY 2023–24 average gives import accounting only. No tariff entitlement, marginal carbon benefit or field deployment follows.

## Tests and resource use

|Check|Outcome|
|---|---|
|Python 3.12.3, requirements-test, Linux checkout at 3514ed6|194 passed in 160.72 s. Two upstream deprecation warnings (OpenTelemetry logs and Starlette TestClient). Subsequent registry and UI changes checked separately.|
|Mounted workspace|Initial sandbox run stopped after blocking at 40 tests. Two runs with local sockets had 193 passes and one unchanged 150 ms scoring failure each (195.59 and 194.96 ms). Separate tests in matched native trees passed the same threshold at both 2724050 and 3514ed6. The isolated gate also passed in the mounted source tree using the clean virtual environment. Cause not isolated. Keep this performance risk open.|
|Standalone and JS|Telemetry, API, 52 VPP and 36 finance checks passed. JS syntax, seven plant, six design and one report privacy/fingerprint test passed.|
|Replay|V4.2 scientific sections matched. Nine annual campus runs produced [36 rows](annual.csv) with LF line endings. The fot key denotes legacy Delhi. No independent archived CSV found in tracked files. V4.4 results, central AC, controller AC, MILP and economics matched byte for byte in a scratch copy.|
|Model|Seed 42 holdout R² 0.9921 and 0.9887 on 472 and 369 synthetic rows. Corrected coverage 85.17% and 84.55%.|
|Data and physics|29 current and 14 V4.5 checksum entries passed. Independent PV algebra matched 8,760 samples after correcting the test’s SAPM mount and October assignment. Thermal integration differs by <0.001°C at one-minute steps. No SAM software execution.|
|Browser|Playwright 1.56.1 Chromium, Firefox and WebKit passed V4.5 routes and five API-independent demos at 1366, 820 and 375 px. Final static evidence matrix passed at 1366 and 375 px, including keyboard dialogs, CSV/JSON, FoT scope and print construction. Chromium produced a four-page sample PDF. WebKit used temporary OS libraries.|
|Mirror and packaging|All shared frontend and docs files match. EQUATIONS.md and FINANCE.md remain docs-only. Docker CLI unavailable. No container or hosted readiness check.|

Single fresh-process measurements on temporary Linux trees with the same dependencies, OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=2. The V4.6 sample predates the final UI labels and print changes. Gzip sizes are estimates for initial linked resources only.

|Revision|Import s|Peak MiB at import|Initial files|Raw bytes|Gzip bytes|
|---|---:|---:|---:|---:|---:|
|2724050|4.319|181.61|10|155643|40678|
|3514ed6|3.340|181.66|11|157578|41447|

These samples cannot establish a production speedup. The static evidence data is outside startup model loading. Heavy concurrent Render workloads and tail latency remain unmeasured here.

## Open gates and operations

Obtain matched bills, meter definitions, academic calendars, commissioned PV inventories, wiring and contractual tariff classes. Verify regional schedules by effective year before any historical rebilling or prospective recommendations. Review unsupported default hardware parameters and unexamined historical claims. Source panels are representative, not exhaustive. Measurement error, field transfer, further institutional profiles and quantitative operational novelty remain open.

For local preview run `python -m http.server 8080 --bind 127.0.0.1 --directory docs`. For local API testing run `python -m uvicorn src.server:app --host 127.0.0.1 --port 8077`. After separate authorization, rerun CI, non-root Docker readiness, checksum and browser checks. Review only tracked public files. Use the existing Pages docs publication and Render Docker service at the same approved revision. Verify health, version, evidence JSON, a saved demo and one live calculation.

If rollback is authorized, restore both deployments to 2724050 using the previous Pages artifact and Render revision. Verify the V4.5 manifest in that checkout, then health, API and demos. Preserve this branch and all historical data.
