# Geo-Smart BESS — Pan-India Climate-Tuned Solar + Storage Recommender

**Team Strategos** (`Shubham` · `Devansh Parashar`)  
Faculty of Technology, University of Delhi · **BPCL × IIM Visakhapatnam Ideathon (Theme 2: Energy Storage & Grid Resilience)**

[![Live Web App](https://img.shields.io/badge/Live%20Web%20App-GitHub%20Pages-0284c7?style=flat-square)](https://shubhamfot.github.io/Geo-Smart-BESS/)
[![Live ML API](https://img.shields.io/badge/Live%20ML%20API-Render%20Docker-22c55e?style=flat-square)](https://geo-smart-bess.onrender.com/docs)
[![Model](https://img.shields.io/badge/Surrogate-LightGBM%20%2B%20Split%20CQR%20v3-f59e0b?style=flat-square)](artifacts/eval_report.json)
[![Tests](https://img.shields.io/badge/Physics%20%26%20Finance%20Tests-6%2F6%20Passing-16a34a?style=flat-square)](tests/test_physics.py)

> *"India put solar panels on 65 lakh rooftops that make cheap power at noon, but the grid runs short after sunset. Geo-Smart BESS pairs climate-tuned home & C&I batteries with a physics-informed ML twin and an open verification rail so homeowners, DISCOMs, lenders, installers, and BPCL outlets can price evening peak relief."*

---

## Live Links

| Surface | URL | Notes |
| :--- | :--- | :--- |
| **Interactive Web Dashboard** | https://shubhamfot.github.io/Geo-Smart-BESS/ | 7 Pan-India climate regions, Homeowner & C&I modes, Policy Lab, 1-click presets |
| **FastAPI + Swagger Docs** | https://geo-smart-bess.onrender.com/docs | Live `POST /recommend`, `GET /cities`, `GET /metrics`, `GET /health` *(free tier may take ~50s on cold start)* |
| **Physics & Finance Equations** | [`docs/EQUATIONS.md`](docs/EQUATIONS.md) | Full `pvlib`, thermal, Arrhenius ageing, tariff, NPV/IRR, and CQR documentation |

---

## Pan-India 7-Climate-Zone Coverage (Real 2023–2025 ERA5)

All weather series are **real hourly ERA5 observations** (2023–2025, `26,304` hours/city in IST via Open-Meteo Archive, CC BY 4.0) paired with 2026 residential and C&I tariff templates (`configs/tariffs_2026_11.json`):

| City | Climatic Region | DISCOM | Key Climate Stress | Primary Hardware Match |
| :--- | :--- | :--- | :--- | :--- |
| **Jaipur** | Hot Desert (Thar) | JVVNL | 45°C+ summer heatwaves | **Tropic-Max LFP** (Forced-Air + Dust Filter) |
| **Leh** | Cold Desert (Himalayan) | LPDD | Sub-zero nights (`< 0°C`), high GHI (`5.91 kWh/m²/d`) | **Climate-Flex Na-Ion** (`−20°C` charge, no Li-plating) |
| **Kochi** | Humid Monsoon (West Coast) | KSEB | SW monsoon humidity & outage spikes | **Climate-Flex IP65 LFP** (Sealed enclosure) |
| **Pune** | Deccan Plateau (Temperate) | MSEDCL | High solar yield + C&I ToD / kVA hub | **Tropic-Max LFP** + Bifacial TOPCon |
| **Delhi NCR** | Composite Plains (North) | BSES / TPDDL | 46.0°C summer peaks + winter fog | **Tropic-Max LFP** |
| **Guwahati** | North-East Humid Subtropical | APDCL | Heavy monsoon + frequent outages | **Climate-Flex IP65 LFP** |
| **Chennai** | Warm-Humid (East Coast) | TANGEDCO | Coastal salt-air + Oct–Dec NE monsoon | **Climate-Flex IP65 LFP** |

---

## Architecture: Hybrid Physics Twin + LightGBM CQR Surrogate

1. **Electro-Thermal Digital Twin (`src/03_physics_twin.py`):** Hourly `pvlib` POA transposition + SAPM cell temperature + seasonal soiling coupled with battery thermal derating, Arrhenius cycle ageing, coastal moisture-ingress penalty (`1.35×` for non-IP65 in humid zones), and sub-zero Li-plating wear (`1.45×` for unheated Li-ion in Leh).
2. **8 Load Archetypes (`src/02_load_synth.py`):**
   * *Residential:* Average Home (MIG, `home_a`), Villa / Affluent Home (HIG, `home_b`), optional evening EV charging.
   * *Industry / C&I:* **BPCL Solarised Retail Outlet + EV Charging Hub** (`ci_bpcl_ev_hub`), Cold Storage (`ci_cold_storage`), IT Park / Commercial Complex (`ci_commercial_it`), 1-Shift, 2-Shift, and 24×7 Continuous manufacturing.
3. **Sector-Specific LightGBM + Split CQR (`src/05_train_surrogate.py`):** Trained on **5,600** 8,760-hour multi-year twin runs (`artifacts/synthetic_grid.parquet`) to score all feasible roof/budget/backup candidates in milliseconds with calibrated **80% P10–P90** savings intervals.
4. **Exact 3-Year Verification + Financial Engine (`src/06_api.py`, `src/finance_utils.py`):** Re-simulates the #1 ranked hardware configuration across all 3 real ERA5 years (`2023–2025 × 2 seeds`) for monthly & seasonal P10/P50/P90 returns, and computes **PM Surya Ghar PV CFA**, **`0% / 20% / 33% / 50%` BESS subsidy**, **11-Year NPV (8% discount)**, **bisection IRR (%)**, and **10-Year 7% Loan EMI neutrality (90% LTV)**.

---

## Holdout Validation (`sector-cqr-v3-pan-india`)

*Note: $R^2$ and coverage measure how accurately the ML surrogate replicates the physics digital twin on held-out simulated scenarios, not field-metered homes (Gate G1 bench validation pending).*

| Sector | Holdout Samples | Annual Saving $R^2$ (P50) | MAE (₹/yr) | Raw → CQR P10–P90 Coverage *(Target 80%)* | 11-Yr Profit $R^2$ | Derate Hours $R^2$ | 24-Design Latency |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Residential (7 Zones)** | 461 | **0.9916** | ₹2,186 | 56.8% → **83.1%** | 0.9597 | 0.9966 | **4.44 ms** |
| **Industry / C&I (7 Zones)** | 380 | **0.9899** | ₹32,943 | 54.2% → **77.6%** | 0.9813 | 0.9928 | **5.49 ms** |

---

## Repository Structure

```text
Geo-Smart-BESS/
├── configs/
│   ├── cities.json                 # 7 Pan-India climate zones (coords, tilt, soiling, outages)
│   ├── hardware_catalog.json       # Mono PERC, TOPCon, Generic NMC, Tropic-Max LFP, IP65, Na-Ion
│   └── tariffs_2026_11.json        # 2026 residential & C&I tariff templates across 7 DISCOMs
├── data/weather/                   # Real 2023–2025 ERA5 hourly Parquet files (7 cities)
├── src/
│   ├── 01_fetch_weather.py         # Open-Meteo ERA5 historical downloader
│   ├── 02_load_synth.py            # Bottom-up residential & 6 C&I load/outage templates
│   ├── 03_physics_twin.py          # Coupled pvlib + electro-thermal BESS + tariff simulator
│   ├── 04_build_dataset.py         # Parallel 5,600-scenario dataset builder
│   ├── 05_train_surrogate.py       # Sector LightGBM + Split CQR trainer & evaluator
│   ├── finance_utils.py            # Pure-Python 11-yr NPV, bisection IRR, 10-yr EMI neutrality
│   └── 06_api.py                   # FastAPI production server
├── frontend/                       # Local FastAPI dashboard & extracted partner/college logos
├── docs/
│   ├── index.html                  # GitHub Pages frontend wired to Render API
│   ├── assets/                     # IIMV, BPCL, and FoT-DU logos
│   └── EQUATIONS.md                # Full physics, tariff, finance, and ML equations
├── artifacts/                      # Trained surrogate_bundle.joblib & eval_report.json
├── tests/test_physics.py           # 6 automated physics, climate, CQR, and finance invariants
├── Dockerfile                      # Production container for Render deployment
└── requirements.txt

```

---

## Quickstart (Local & Docker)

### Run Locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run the 6 automated physics, climate, CQR & finance invariant tests
python tests/test_physics.py

# Start the API + Dashboard on [http://127.0.0.1:8000](http://127.0.0.1:8000)
uvicorn src.06_api:app --host 0.0.0.0 --port 8000

```

### Rebuild Dataset & Retrain Surrogate (Optional)

```bash
python src/01_fetch_weather.py      # Uses cached ERA5 Parquet files if present
python src/04_build_dataset.py      # Generates 5,600 8,760-hr scenarios (~85s on 8 workers)
python src/05_train_surrogate.py    # Trains sector-cqr-v3-pan-india & updates eval_report.json

```

### Example API Call (`POST /recommend`)

```bash
curl -s -X POST "https://geo-smart-bess.onrender.com/recommend" \
  -H "Content-Type: application/json" \
  -d '{
    "city": "jaipur",
    "sector": "industry",
    "archetype": "ci_bpcl_ev_hub",
    "monthly_kwh": 14000,
    "contract_kva": 55,
    "roof_area_m2": 320,
    "budget_inr": 3800000,
    "min_backup_hrs": 2.0,
    "critical_load_pct": 60,
    "policy_regime": "ci_tod_kva"
  }'

```

---

## Valuation Basis & Honest Limits

* **System vs. Battery-Only Economics:** The web app sizes a **combined Solar PV + BESS system** (net of PM Surya Ghar PV CFA, selectable BESS subsidy, and optional ₹16,000 avoided lead-acid inverter credit), so payback is naturally shorter than our Pitch Deck Slide 5 analysis, which isolates **battery-only arbitrage** on an existing solar rooftop.
* **Validation Roadmap:** Current thermal and ageing curves are **L0 calibrated simulation outputs** (`[MODEL]`); `Climate-Flex` PCM offset is an explicit `[ASSUMPTION]`. Low-voltage `4S1P` bench testing (**Gate G1**) and 45°C/50°C chamber testing (**L2**) are gated ahead of any field pilot.
* **Tariff Note:** `configs/tariffs_2026_11.json` captures dated 2026 illustrative structures across 7 DISCOMs; commercial quotes require live SERC tariff orders and site-specific meter data.
