
# Geo-Smart BESS — Physics Twin, Financial & ML Surrogate Equations

**Team Strategos** · BPCL × IIM Visakhapatnam Ideathon (Theme 2) · Release `sector-cqr-v3-pan-india`

## 1. Meteorological Data (`src/01_fetch_weather.py`)

* **Source:** 3 full years (2023–2025, `26,304` hourly steps/city) of real Open-Meteo ERA5 hourly irradiance (`GHI`, `DNI`, `DHI`), ambient temperature, wind speed, and cloud cover across **7 Indian climatic zones**: **Jaipur** (Hot Desert), **Leh** (Cold Desert), **Kochi** (Humid Monsoon West), **Pune** (Deccan Plateau), **Delhi NCR** (Composite Plains), **Guwahati** (North-East Humid), and **Chennai** (Warm-Humid East).
* **Grid Outages (`src/02_load_synth.py`):** Season-weighted stochastic 1–3 hour outage blocks preferentially timed to afternoon/evening load peaks (elevated in monsoon coastal/NE zones and winter Ladakh).

## 2. Solar PV Generation (`src/03_physics_twin.py`, `pvlib`)

* Plane-of-array irradiance ($G_{\text{POA}}$) via `pvlib` solar position + isotropic transposition at south-facing city latitude tilt.
* SAPM cell temperature accounts for ambient temperature, irradiance, and wind cooling; DC-to-AC conversion uses `pvwatts` with seasonal dust/soiling losses and rear-side bifacial gain (`+8%`) for **N-Type Bifacial TOPCon** vs **Mono PERC**.

## 3. Electro-Thermal BESS & Climate Ageing (`src/03_physics_twin.py`)

* **Energy balance:** $E_{t+1} = E_t + \eta_c P_{c,t}\Delta t - \frac{P_{d,t}\Delta t}{\eta_d}$, bounded by $E_{\min} \le E_t \le E_{\max}$ with `15%` monsoon SoC backup reserve and linear BMS thermal derating between $T_{\text{derate}}$ and $T_{\text{cutoff}}$.
* **Cold-charge lockout:** Charging halts when $T_{\text{amb}} < T_{\text{low,charge}}$ (`0°C` for Li-ion; `−20°C` for `Climate-Flex Na-Ion`).
* **Arrhenius ageing & regional stress multipliers:**

$$\text{AF} = \exp\!\left[\frac{E_a}{R}\left(\frac{1}{T_{\text{ref}}} - \frac{1}{T_{\text{mean}}}\right)\right]$$


* `1.35×` moisture-ingress ageing penalty for non-IP65 enclosures in `humid_monsoon`, `northeast_humid`, and `warm_humid_coastal`.
* `1.45×` sub-zero Li-plating / cold-lockout wear penalty for unheated Li-ion packs in `cold_desert` (Leh).



## 4. Load Archetypes & 2026 DISCOM Tariffs (`configs/tariffs_2026_11.json`)

* **Residential (`home_a`, `home_b` + optional EV):** `net_metering` (1:1), `tod_only` (`−20%` solar / `+15%` peak), and `net_billing`, plus verified evening dispatch payout (`₹1.40–1.80/kWh`, 60% homeowner share) and optional `₹16,000` avoided lead-acid backup credit.
* **Industry / C&I (`ci_bpcl_ev_hub`, `ci_cold_storage`, `ci_commercial_it`, `ci_1shift`, `ci_2shift`, `ci_continuous`):** ToD energy charges + monthly maximum demand charge (`₹/kVA`) + avoided diesel generator (DG) outage fuel offset (user-editable `₹/kWh`).

## 5. Valuation & Subsidies (`src/finance_utils.py`, `src/06_api.py`)

* **PM Surya Ghar PV CFA (Residential):** `₹30,000/kW` (first 2 kW) + `₹18,000` (3rd kW), capped at `₹78,000`.
* **Performance-Linked BESS Subsidy (Residential):** Configurable `0%`, `20%`, `33%` (Team Strategos ask), or `50%` (Ember proposal).
* **11-Year NPV & IRR:** `8%` discount rate, `3%/yr` tariff escalation, `0.5%/yr` PV degradation, `1%` O&M, and thermal battery replacement (at `4%/yr` pack cost decline when thermal life `< 11 yr`); IRR solved via pure-Python bisection.
* **EMI Neutrality:** 10-year loan at `7%` p.a. on `90%` of net CAPEX compared directly against `annual_saving_p50 / 12`.

## 6. LightGBM + Split CQR Surrogate (`src/05_train_surrogate.py`, `sector-cqr-v3-pan-india`)

* Sector-specific 500-tree LightGBM quantile models (`P10`, `P50`, `P90`) trained on **5,600** multi-year twin runs (70/15/15 city-stratified split) with Split Conformalized Quantile Regression ($\hat{q}$) calibrated to 80% coverage:
* **Residential (`n_test=461`):** $R^2 = 0.9916$, MAE `₹2,186/yr`, CQR coverage **83.1%**, **4.44 ms** / 24 designs.
* **Industry / C&I (`n_test=380`):** $R^2 = 0.9899$, MAE `₹32,943/yr`, CQR coverage **77.6%**, **5.49 ms** / 24 designs.


* Top-ranked design is re-verified on the exact 3-year (`2023–2025 × 6 seeds`) ERA5 physics twin before returning monthly and seasonal tables.

## 7. Peer-Reviewed References & Model-vs-Assumption Boundary

### Established Scientific & Industry Backbone
| Engine Layer | Model / Equation Used | Primary Citation |
| :--- | :--- | :--- |
| **Hourly Weather** | 2023–2025 hourly GHI, DNI, DHI, ambient temp, wind | Hersbach et al. (2020), *The ERA5 global reanalysis*, QJRMS 146:1999–2049 (via Open-Meteo Archive, CC BY 4.0) |
| **Solar Geometry & POA** | Solar position + isotropic plane-of-array transposition | Liu & Jordan (1960), *Solar Energy* 4(3):1–19; implemented via `pvlib-python` (Sandia National Labs) |
| **PV Cell Temperature** | `sapm_cell` thermal balance (irradiance, ambient, wind) | King, Boyson & Kratochvil (2004), *Photovoltaic Array Performance Model*, Sandia Report SAND2004-3535 |
| **PV DC & Inverter AC** | `pvwatts_dc` & `pvwatts` inverter efficiency curve | Dobos (2014), *PVWatts Version 5 Manual*, NREL/TP-6A20-62641 |
| **Battery Ageing** | Arrhenius thermal acceleration & cycle fade | Wang et al. (2011), *Cycle-life model for graphite-LiFePO4 cells*, Journal of Power Sources 196(8):3942–3948 |
| **ML Uncertainty Bands** | LightGBM Quantiles + Split Conformalized Quantile Regression | Ke et al. (2017), *LightGBM*, NeurIPS; Romano, Patterson & Candes (2019), *Conformalized Quantile Regression*, NeurIPS |
| **Project Finance** | 11-year DCF NPV, bisection IRR, 10-year amortizing EMI | Standard corporate finance DCF/annuity math + MNRE PM Surya Ghar CFA caps |

### Transparent L0 Simulation Proxies (Pending Bench & Chamber Validation)
* **Thermal & PCM offsets (`[MODEL]` / `[ASSUMPTION]`):** Enclosure temperature-rise slopes (`thermal_rise_per_c_rate_c`) and `Climate-Flex` PCM offset are L0 engineering targets pending Gate G1 (`4S1P` bench) and L2 (`45°C/50°C` environmental chamber) validation.
* **Regional stress multipliers (`1.35×` humid coastal / `1.45×` cold-desert):** Moisture-ingress corrosion and sub-zero Li-plating (`< 0°C`) are documented failure mechanisms; the exact multipliers are conservative L0 simulation proxies until chamber verification.
* **Load & outage templates:** Bottom-up cooling-degree-hour (CDH) and shift curves approximate site demand until field smart-meter telemetry is ingested.
* **Surrogate guarantee scope:** Split CQR's ~80% coverage guarantees calibration against the physics digital twin on exchangeable inputs, not against unmeasured field households.


## 8. v3.2 changes (11-zone edition, applied by `geosmart_fixes_11zone.py`)

* **Dynamic thermal state (replaces the static ambient + rise proxy).** Per 5.12 kWh module: $Q=(P_m\,1000/V)^2R_{int}$, $T_\infty=T_{eff}+Q\,R_{th}$, $T_{t+1}=T_\infty+(T_t-T_\infty)e^{-3600/(R_{th}C)}$ with $C=30{,}000$ J/K, $R_{int}=0.15\,\Omega$, $V=51.2$ V. $R_{th}$ is calibrated per cooling design so the uncurbed peak is 61.4 / 47.8 / 43.5 °C at 45 °C ambient. BMS derate $f=\mathrm{clip}\big((60-T)/(60-50),0,1\big)$ multiplies discharge power (the same rule as the pitch-deck twin); an hourly guard scales power so the end-of-hour temperature never exceeds 60 °C.
* **Battery life (11 zones preserved):** $\text{life}=\min\!\big(15,\;0.2/(\text{cycle fade}+\text{calendar fade})\big)$, both Arrhenius-accelerated by mean cell temperature (calendar fade 0.8–1.5 %/yr at 25 °C), retaining coastal/Konkan (`1.35×`), sub-Himalayan (`1.22×`), and cold-desert (`1.45×`) environmental ageing multipliers.
* **Critical load:** in an outage the system serves $c\cdot\text{load}$ from PV then battery; the remainder is shed. Industry baseline and new-case diesel both cover only the critical share.
* **Net metering:** surplus kWh are banked month to month; leftover credit at year end is paid at the export rate.
* **Supports:** DISCOM dispatch pay and the Rs 16,000 backup credit are opt-in (default off). ToD peak surcharge is +10 %, solar-hour discount −20 % across all 11 residential cities.
* **PV-only designs** (zero battery) are in the training set and the candidate grid; **PV capex** Rs 55,000/kWp (mono PERC) and Rs 59,400/kWp (TOPCon); **roof area** 8.6 / 8.0 m² per kWp.
* **Validation:** `src/07_loco_eval.py` reports 11-city leave-one-city-out accuracy next to the in-distribution split; monthly P10/P50/P90 use 3 weather years × 6 load/outage seeds (18 runs/month).
