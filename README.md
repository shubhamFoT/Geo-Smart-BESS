# Geo-Smart BESS — Pan-India 11-Zone Climate-Tuned Solar + Storage Recommender

**V4.6 research branch** · [Evidence audit](reports/v4_6/evidence_audit.md) · [Methods](METHODOLOGY.md) · [Reproduce](REPRODUCIBILITY.md) · [Sources](DATA_SOURCES.md) · [Model](MODEL_CARD.md) · [Validation](VALIDATION.md) · [Assumptions](ASSUMPTIONS.md) · [Fields](DATA_DICTIONARY.md)


**Team Strategos** (`Shubham` · `Devansh Parashar`)  
An independent climate-aware energy intelligence and battery storage decision-support platform.

[![Live Web App](https://img.shields.io/badge/Live%20Web%20App-GitHub%20Pages-0284c7?style=flat-square)](https://shubhamfot.github.io/Geo-Smart-BESS/)
[![Live ML API](https://img.shields.io/badge/Live%20ML%20API-Render%20Docker-22c55e?style=flat-square)](https://geo-smart-bess.onrender.com/docs)
[![Model](https://img.shields.io/badge/Surrogate-LightGBM%20%2B%20Split%20CQR%20v3-f59e0b?style=flat-square)](artifacts/eval_report.json)
[![Tests](https://github.com/shubhamFoT/Geo-Smart-BESS/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/shubhamFoT/Geo-Smart-BESS/actions/workflows/tests.yml)

**V4.5 · Local release candidate** — Compare solar and storage designs, inspect simulated hourly behavior and test fleet contracts against a synthetic network. Software validation cannot establish hardware performance, investment returns or approval for grid operation.

[V4.5 engineering and validation report](reports/v4_5/README.md) · [Measurements](reports/v4_5/performance.md) · [Screenshots](reports/v4_5/screenshots/) · [Checksums](reports/v4_5/SHA256SUMS)

For an API-independent demonstration run `python -m http.server 8080 --bind 127.0.0.1 --directory docs` and open [the overview](http://127.0.0.1:8080/). Use the five **Precomputed demonstrations** links. The campus cases include editable browser simulations. Residential playback is fixed. Live studies require the [local API](#run-locally) or the configured Pages and Render deployment. This branch has no confirmed public deployment.

[Peak investigation and AC design lab](reports/v4_4/investigation/README.md) · [Legacy campus validation and benchmarks](reports/v4_4/README.md) · [Step 28 record](reports/step28/README.md) · [Architecture](ARCHITECTURE.md) · [HTTP API](API.md) · [Release notes and rollback](RELEASE.md)

The public links below describe the existing deployment. Check its `/version` and `/finance/config` before comparing it with this branch.

## Live Links

| Surface | URL | Notes |
| :--- | :--- | :--- |
| **Interactive Web Dashboard** | https://shubhamfot.github.io/Geo-Smart-BESS/ | 11 Pan-India climate zones, Homeowner & C&I modes, subsidy selector, state DISCOM info, 1-click presets |
| **FastAPI + Swagger Docs** | https://geo-smart-bess.onrender.com/docs | Live `POST /recommend`, `GET /cities`, `GET /metrics`, `GET /version`, `GET /health` *(free tier may take ~50s on cold start)* |
| **Physics & Finance Equations** | [`docs/EQUATIONS.md`](docs/EQUATIONS.md) | Full `pvlib`, thermal, Arrhenius ageing, tariff, NPV/IRR, and CQR documentation |

---

## Software scope

| Surface | Available capabilities |
| --- | --- |
| Local candidate | [Campus VPP](reports/v4_4/README.md) at /plant/ with hourly playback and [legacy campus studies](CAMPUS.md) |
| Public dashboard | Overview, Geo-Planner, Climate Intelligence, Digital Twin, Grid & VPP and Financial Lab |
| Public API | Recommendation, climate, policy, daily and annual twin, battery comparison, VPP, nine Financial Lab routes and managed simulations |
| Internal Python modules | Matched project economics, periodic battery operation, tariff and subsidy sensitivity, break-even analysis, coordinated flexibility and stakeholder cash flows |
| Future work | Geo-Rating, Battery Passport, EV Energy Hub and a standalone validation workspace |

Geo-Planner retains its existing 11-year valuation. The Financial Lab
uses a configurable horizon and separates the investment in solar, the addition
of storage and the decision to join a VPP with storage already installed.

### Multi-objective dispatch and historical contract trials

In **Grid & VPP** or **Financial Lab → VPP economics**, open **Multi-objective optimization**.
Compare five matched feeder profiles, change dispatch preferences or re-optimize separate commitments.
Use the CSV to inspect unrounded values, assumptions and diagnostics. See the
[study and limitations](reports/v4_2/README.md), [equations](docs/EQUATIONS.md#multi-objective-dispatch)
and [job examples](docs/FINANCE.md#v42-dispatch-jobs).

In a Jaipur replay, the balanced setting served 90.95% of requested energy
and completed only 92 of 365 calls. Residential peak was 45.90 MW.
All 8,760 synthetic AC snapshots passed, while existing participants lost
₹93.74 million in aggregate NPV under the illustrative terms. Neither
smaller commitment passed every development-year test.

### Distribution Grid and predictive dispatch

Open **Grid & VPP** to inspect a balanced, synthetic six-bus network
for 1–72 hours or compare the original peak-shaving controller with a
daily service LP. In **Financial Lab → VPP economics**, apply hypothetical
payment terms to the comparison or explore joint pack stress scenarios.
All seven managed operations run on the existing single-process backend.

For the Jaipur 2025 example the imperfect demand and solar forecast
raised energy delivery from 38.72% to 90.80%, but only 74 of 365 calls
were fully delivered. Peak import rose from 43.66 to 51.96 MW and
existing-owner NPV fell at the illustrative ₹1.60/kWh. This historical
simulation establishes neither firm service nor a viable contract.
The synthetic feeder is independent of any actual utility assets.

* [Reference trace and speed comparison](reports/v4_1/baseline.md)
* [Job API and operating budget](reports/v4_1/jobs.md) and [request examples](docs/FINANCE.md#v41-managed-studies)
* [Power flow](reports/v4_1/grid.md), [forecasts and settlement](reports/v4_1/dispatch.md) and [thermal uncertainty](reports/v4_1/uncertainty.md)
* [Test commands, screenshots and loopback load measurements](reports/v4_1/acceptance.md)

### Financial Lab

Open **Financial Lab** in the V4 sidebar. The default site is Jaipur 2025.
Use the scenario form to run a matched comparison. Lifetime cash flow,
sensitivity and financing share that site. VPP economics has its own fleet
configuration and runs on demand. The assumptions tab includes the actual
inputs, tariff and convergence record. Export the active annual ledger or
decision surface as CSV. API rate inputs are fractions, while the dashboard
shows percentages. A negative battery NPV can coexist with a profitable PV
project.

* [API reference, examples, deployment and operating limits](docs/FINANCE.md)
* [Equations and conventions](docs/EQUATIONS.md#9-financial-lab-through-step-2711)
* [Scientific audit and timings](reports/finance_27_8/README.md) and [browser evidence](reports/finance_27_10/README.md)
* Step 28 passed 156 pytest cases and 105 standalone engineering checks. The 141 existing browser checks and added navigation and recovery suite passed. See the [validation record](reports/step28/README.md) for scope and limitations.

### Reproducible research

* [Site-level financial scenarios](reports/finance_27_5/README.md) include four decision surfaces with 484 points. In the Jaipur 2025 net-billing case, a 3 kWp installation with a 5.12 kWh battery produced an incremental battery NPV of **−₹20,374.78** over 15 years at 8%, without support.
* [Fleet service and stakeholder accounts](reports/finance_27_6/README.md) include hourly, daily and event data. The simulated Jaipur peak fell from 52.064 MW with independent batteries to 43.660 MW under coordination. Positive service totaled 2,860.82 MWh, while signed annual service was **−1.42 MWh**. The daily 20:00–22:00 example delivered 38.72% of requested energy. No event met the full two-hour 10 MW commitment.

These are numerical studies of synthetic households using historical weather.
Payments, support and avoided costs are illustrative. Eligibility, actual utility
contracts and commercial returns remain unverified. Step 27.6 uses aggregate demand. Step 27.19 separately verifies the synthetic AC network. Bench, chamber and field validation remain pending.

## Pan-India 11-Climate-Zone Coverage (2023–2025)

The weather series use **hourly historical data** (2023–2025, `26,304` hours/city in IST via Open-Meteo Archive, CC BY 4.0) across **11 native anchor cities**, paired with `configs/tariffs_2026_11.json`, `configs/climate_zones_11.json`, and `configs/discom_rules_2026.json`:

| City | Climatic Zone | DISCOM | Key Climate Stress | Primary Hardware Match |
| :--- | :--- | :--- | :--- | :--- |
| **Jaipur** | Hot Desert (Thar) | JVVNL | 46.5°C summer heatwaves + dust | **Tropic-Max LFP** (Forced-Air + Dust Filter) |
| **Delhi NCR** | Upper Gangetic Composite Plains | BSES / TPDDL | 45.5°C summer swing + winter smog/cold | **Tropic-Max LFP** |
| **Patna** | Middle-Lower Gangetic Humid Plains | SBPDCL / NBPDCL | Humid heat + winter fog + outage backup | **Tropic-Max LFP** + BERC subsidy rules |
| **Bhopal** | Central Plateau Composite | MPMKVVCL | Central composite heat & monsoon balance | **Tropic-Max LFP** |
| **Mumbai** | West Coast Konkan Monsoon | MSEDCL / Adani / Tata | Heavy monsoon + severe marine salt mist | **Climate-Flex IP65 LFP** (Sealed enclosure) |
| **Pune** | Temperate Deccan Plateau | MSEDCL | Mild temperature + C&I ToD / kVA hub | **Tropic-Max LFP** + Bifacial TOPCon |
| **Chennai** | East Coast Warm-Humid & Cyclone | TANGEDCO | Coastal salt + cyclone/monsoon stress | **Climate-Flex IP65 LFP** |
| **Kochi** | Tropical Equatorial & Malabar | KSEB | Monsoon humidity & evening peak arbitrage | **Climate-Flex IP65 LFP** |
| **Guwahati** | North-East Extreme Rainfall | APDCL | Heavy rain streaks + frequent outages | **Climate-Flex IP65 LFP** |
| **Dehradun** | Sub-Himalayan Cold Foothills | UPCL | Cold winter nights + hill CFA eligibility | **Climate-Flex Na-Ion** (`−20°C` charge, cold guard) |
| **Leh** | Trans-Himalayan Extreme Cold | LPDD | Sub-zero nights (`< 0°C`), high solar yield | **Climate-Flex Na-Ion** (`−20°C` charge, no Li-plating) |

---

## Architecture: Hybrid Physics Twin + LightGBM CQR Surrogate

1. **Electro-Thermal Digital Twin (`src/03_physics_twin.py`):** Hourly `pvlib` POA transposition + SAPM cell temperature + seasonal soiling coupled with battery thermal derating, Arrhenius cycle ageing, humid/coastal moisture-ingress penalty (`1.35×` for non-IP65 in humid/monsoon zones), cold-foothill wear (`1.22×`), and sub-zero Li-plating wear (`1.45×` for unheated Li-ion in cold desert).
2. **8 Load Archetypes (`src/02_load_synth.py`):**
   * *Residential:* Average Home (MIG, `home_a`), Villa / Affluent Home (HIG, `home_b`), optional evening EV charging.
   * *Industry / C&I:* **Solarised Retail Outlet + EV Charging Hub** (`ci_bpcl_ev_hub`), Cold Storage (`ci_cold_storage`), IT Park / Commercial Complex (`ci_commercial_it`), 1-Shift, 2-Shift, and 24×7 Continuous manufacturing.
3. **Sector-Specific LightGBM + Split CQR (`src/05_train_surrogate.py`):** Uses **5,600** simulated annual cases, including leap years, split into 3,919 training, 840 calibration and 841 test cases (`artifacts/synthetic_grid.parquet`) across all 11 zones to score all feasible roof/budget/backup candidates in milliseconds with **80% target marginal coverage** for savings intervals.
4. **Exact 3-Year Verification + Financial Engine (`src/06_api.py`, `src/finance_utils.py`):** Re-simulates the #1 ranked hardware configuration across all 3 archived weather years (`2023–2025 × 6 seeds`) for monthly & seasonal P10/P50/P90 returns, and computes **PM Surya Ghar PV CFA**, **BESS subsidy / VGF**, **11-Year NPV (8% discount)**, **bisection IRR (%)**, and **10-Year 7% Loan EMI neutrality (90% LTV)**.

---

## Holdout Validation (`sector-cqr-v3-pan-india`)

*Note: $R^2$ and coverage measure how accurately the ML surrogate replicates the physics digital twin on held-out simulated scenarios. Gate G1 bench validation is pending.*

| Sector | Holdout Samples | Annual Saving $R^2$ (P50) | MAE (₹/yr) | CQR P10–P90 Coverage *(Target 80%)* | 11-Yr Profit $R^2$ | Derate Hours $R^2$ | Archived two-model timer (24 designs) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Residential (11 Zones)** | 472 | **0.9921** | ₹2,165 | **85.2%** | 0.9627 | 0.9543 | **4.85 ms** |
| **Industry / C&I (11 Zones)** | 369 | **0.9887** | ₹35,158 | **84.6%** | 0.9737 | 0.7711 | **6.26 ms** |

---

## Repository Structure

```text
Geo-Smart-BESS/
├── configs/
│   ├── cities.json                 # 11 climate anchor cities
│   ├── climate_zones_11.json       # 11 climatic zone profiles & hardware specs
│   ├── discom_rules_2026.json      # State SERC/DISCOM rules, caps & subsidies
│   ├── hardware_catalog.json       # Mono PERC, TOPCon, Generic NMC, Tropic-Max LFP, IP65, Na-Ion
│   └── tariffs_2026_11.json        # 2026 residential & C&I tariff templates across 11 cities
├── data/weather/                   # Historical 2023–2025 hourly Parquet files (11 cities)
├── src/
│   ├── 01_fetch_weather.py         # Open-Meteo historical downloader
│   ├── 02_load_synth.py            # Bottom-up residential & 6 C&I load/outage templates
│   ├── 03_physics_twin.py          # Coupled pvlib + electro-thermal BESS + tariff simulator
│   ├── 04_build_dataset.py         # Parallel 5,600-scenario dataset builder
│   ├── 05_train_surrogate.py       # Sector LightGBM + Split CQR trainer & evaluator
│   ├── finance_utils.py            # Pure-Python 11-yr NPV, bisection IRR, 10-yr EMI neutrality
│   └── 06_api.py                   # Planner and HTTP routes
├── frontend/                       # Local FastAPI dashboard & preset cache
├── docs/
│   ├── index.html                  # GitHub Pages frontend wired to Render API
│   ├── assets/                     # Climate data and preset cache
│   └── EQUATIONS.md                # Full physics, tariff, finance, and ML equations
├── artifacts/                      # Trained surrogate_bundle.joblib & eval_report.json
├── tests/                          # Physics, finance, network, dispatch, jobs and API checks
├── Dockerfile                      # Production container for Render deployment
└── requirements.txt
```

---

## Quickstart (Local & Docker)

### Run Locally

Use Python 3.12 on Linux with libgomp1. Run from the repository root. The committed bundle and weather files support offline simulations. Load only trusted joblib files. The combined dashboard uses a single server process.

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements-test.txt
python -m pip check

# Run the same five suites as GitHub Actions from the repository root
export PYTHONPATH="$PWD"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python -m pytest tests/ -q
python scripts/test_twin_telemetry.py
python scripts/test_twin_api.py
python -m scripts.test_vpp
python -m scripts.test_finance_v4

# Start the API + Dashboard on http://127.0.0.1:8000
python -m uvicorn src.server:app --host 127.0.0.1 --port 8000 --no-access-log
```

### Run the container locally

```bash
docker build -t geosmart:review .
docker run --rm -p 127.0.0.1:8000:7860 geosmart:review
```

Open <http://127.0.0.1:8000/> and <http://127.0.0.1:8000/docs>. For Playwright and the offline engineering study, see the [validation procedure](reports/step28/README.md).

### Rebuild Dataset & Retrain Surrogate (Optional)

Use a separate checkout. These commands write training data, weights and reports. The generated training Parquet is ignored by Git. Eight deterministic seed streams preserve sample counts independently of CPU count. This does not establish byte-identical retraining of historical artifacts. The weather acquisition query did not pin a particular reanalysis model, so use the committed files to reproduce published studies.

```bash
python src/01_fetch_weather.py      # Uses cached weather Parquet files if present
python src/04_build_dataset.py      # Generates 5,600 annual scenarios across 11 cities
python src/05_train_surrogate.py    # Replaces the model and evaluation report
python src/07_loco_eval.py          # Replaces the leave-one-city-out report
```

### Example API Call (`POST /recommend`)

```bash
curl -s -X POST "https://geo-smart-bess.onrender.com/recommend" \
  -H "Content-Type: application/json" \
  -d '{
    "city": "patna",
    "sector": "residential",
    "archetype": "home_a",
    "monthly_kwh": 540,
    "contract_kva": 5,
    "roof_area_m2": 55,
    "budget_inr": 260000,
    "min_backup_hrs": 3.0,
    "policy_regime": "net_billing",
    "subsidy_pct": 0.33
  }'
```

---

## Valuation Basis & Honest Limits

* **System vs. Battery-Only Economics:** The web app sizes a **combined Solar PV + BESS system** (net of PM Surya Ghar PV CFA, selectable BESS subsidy/VGF, and optional ₹16,000 avoided lead-acid inverter credit), so payback differs from **battery-only arbitrage** on an existing solar rooftop.
* **Validation Roadmap:** Current thermal and ageing curves are **uncalibrated engineering scenarios** (`[MODEL]`); `Climate-Flex` PCM offset is an explicit `[ASSUMPTION]`. Low-voltage `4S1P` bench testing (**Gate G1**) and 45°C/50°C chamber testing (**L2**) are gated ahead of any field pilot.
* **Tariff & Policy Note:** `configs/tariffs_2026_11.json` and `configs/discom_rules_2026.json` capture dated 2026 illustrative and regulatory parameters across Indian DISCOMs; commercial quotes require live SERC tariff orders and site-specific meter data.
