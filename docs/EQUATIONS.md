# Geo-Smart BESS — Physics Twin, Financial & ML Surrogate Equations

**Team Strategos** · BPCL × IIM Visakhapatnam NTMIL Ideathon 2026–27 (Theme 2)

## 1. Meteorological Data (`src/01_fetch_weather.py`)
* **Source:** 3 full years (2023–2025, ~26,304 hourly steps/city) of real ERA5 hourly irradiance, ambient temperature, and wind speed for **Jaipur** (hot-arid), **Kochi** (humid-monsoon), and **Pune** (moderate/C&I).
* **Grid Outages (`src/02_load_synth.py`):** Season-weighted stochastic outage mask calibrated to regional reliability profiles (elevated during monsoon months in coastal Kerala).

## 2. Solar PV Generation (`src/03_physics_twin.py`, `pvlib`)
* Plane-of-array irradiance ($G_{\text{POA}}$) is computed via `pvlib` solar position + transposition for south-facing latitude tilt.
* Cell temperature accounts for ambient temperature, irradiance, and wind cooling; DC output applies panel temperature coefficient ($\gamma$), system losses, and bifacial gain for **N-Type Bifacial TOPCon** vs **Mono PERC**.

## 3. Electro-Thermal BESS & Arrhenius Ageing (`src/03_physics_twin.py`)
* **Energy balance:** $E_{t+1} = E_t + \eta_c P_{c,t}\Delta t - \frac{P_{d,t}\Delta t}{\eta_d}$, constrained to $0 \le E_t \le E_{\text{usable}}$ with BMS temperature derating when $T_{\text{pack}}$ approaches the pack thermal ceiling.
* **Lumped thermal balance:** Pack heating scales with $I^2 R_{\text{int}}$ and dissipates via enclosure-specific thermal resistance (`Tropic-Max` forced-air + dust filter, `Climate-Flex` IP65 sealed LFP, `Climate-Flex` Na-Ion with PCM `[ASSUMPTION]`, vs generic passive NMC).
* **Arrhenius ageing acceleration:**
  $$\text{AF} = \exp\!\left[\frac{E_a}{R}\left(\frac{1}{T_{\text{ref}}} - \frac{1}{T_{\text{mean}}}\right)\right]$$
  with a `1.35x` coastal humidity/ingress ageing multiplier applied in `humid_monsoon` zones for non-IP65 enclosures.

## 4. 2026 Indian DISCOM Tariffs (`configs/tariffs_2026_11.json`)
* **Residential:** 1:1 Net Metering, ToD-only spread, and Net Billing across JVVNL (Jaipur), KSEB (Kochi), and MSEDCL (Pune), plus optional verified evening dispatch payment (`Rs 1.6/kWh`) and avoided lead-acid backup credit (`Rs 16,000`).
* **C&I Industry:** Energy charge + ToD surcharge + monthly peak demand charge (`Rs/kVA`) + avoided diesel generator (DG) outage fuel offset.

## 5. Valuation & Subsidies (`src/finance_utils.py`)
* **PM Surya Ghar PV CFA (Residential):** `Rs 30,000/kW` for first 2 kW + `Rs 18,000` for 3rd kW, capped at `Rs 78,000`.
* **Performance-Linked Battery Subsidy (Residential):** Configurable `0%` (baseline), `33%` (Team Strategos ask, ~`Rs 17.4k` on 5.12 kWh), or `50%` (Ember proposal).
* **11-Year NPV & IRR:** Discount rate `8%`, tariff escalation `3%/yr`, PV degradation `0.5%/yr`, O&M `1%` of gross CAPEX; IRR solved via bisection.
* **EMI Neutrality:** 10-year loan at `7%` p.a. on `90%` of net CAPEX compared directly against monthly savings (`annual_saving / 12`).

## 6. LightGBM + Split CQR Surrogate (`src/05_train_surrogate.py`, `sector-cqr-v2`)
* Sector-specific quantile gradient-boosted trees (`P10`, `P50`, `P90`) trained on 3,600 8,760-hour twin runs, calibrated with Split Conformalized Quantile Regression ($\hat{q}$) on held-out calibration splits:
  * **Residential:** $R^2 = 0.9899$, MAE `Rs 2,407/yr`, empirical P10–P90 coverage **79.6%** (target 80%), **2.48 ms** / 24 designs.
  * **Industry (C&I):** $R^2 = 0.9860$, MAE `Rs 38,925/yr`, empirical P10–P90 coverage **82.7%** (target 80%), **2.19 ms** / 24 designs.
* Top-ranked candidates are re-verified on the exact 3-year ERA5 physics twin before returning monthly and seasonal tables.
