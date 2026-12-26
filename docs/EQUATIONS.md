
# Geo-Smart BESS — Physics Twin, Financial & ML Surrogate Equations

**Team Strategos** · BPCL × IIM Visakhapatnam Ideathon (Theme 2) · Release `sector-cqr-v3-pan-india`

## 1. Meteorological Data (`src/01_fetch_weather.py`)

* **Weather source** — Open-Meteo Historical Weather API, 2023–2025. Each of 11 Indian anchors has 26,304 hourly records in IST. The acquisition query requests irradiance, temperature, wind speed and cloud cover without specifying a reanalysis model.
* **Grid Outages (`src/02_load_synth.py`):** Season-weighted stochastic 1–3 hour outage blocks preferentially timed to afternoon/evening load peaks (elevated in monsoon coastal/NE zones and winter Ladakh).

## 2. Solar PV Generation (`src/03_physics_twin.py`, `pvlib`)

* Plane-of-array irradiance ($G_{\text{POA}}$) via `pvlib` solar position + isotropic transposition at south-facing configured city tilt.
* SAPM cell temperature accounts for ambient temperature, irradiance, and wind cooling; DC-to-AC conversion uses `pvwatts` with seasonal dust/soiling losses and rear-side bifacial gain (`+8%`) for **N-Type Bifacial TOPCon** vs **Mono PERC**.

## 3. Electro-Thermal BESS & Climate Ageing (`src/03_physics_twin.py`)

* **Energy balance:** $E_{t+1} = E_t + \eta_c P_{c,t}\Delta t - \frac{P_{d,t}\Delta t}{\eta_d}$, bounded by $E_{\min} \le E_t \le E_{\max}$ with an additional monsoon reserve of 15% of usable capacity above the depth-of-discharge floor and linear BMS thermal derating between $T_{\text{derate}}$ and $T_{\text{cutoff}}$.
* **Cold-charge lockout:** Charging halts when $T_{\text{amb}} < T_{\text{low,charge}}$ (`0°C` for Li-ion; `−20°C` for `Climate-Flex Na-Ion`).
* **Arrhenius ageing & regional stress multipliers:**

$$\text{AF} = \exp\!\left[\frac{E_a}{R}\left(\frac{1}{T_{\text{ref}}} - \frac{1}{T_{\text{mean}}}\right)\right]$$


* `1.35×` moisture-ingress ageing penalty for non-IP65 enclosures in `humid_monsoon`, `northeast_humid`, `warm_humid_coastal`, and `west_coast_monsoon`.
* `1.45×` sub-zero Li-plating / cold-lockout wear penalty for unheated Li-ion packs in `cold_desert` (Leh).



## 4. Load Archetypes & 2026 DISCOM Tariffs (`configs/tariffs_2026_11.json`)

* **Residential** — The model supports net metering, net billing and time-of-day settlement with a 20% solar-hour discount and 10% peak surcharge. Evening dispatch payouts and the ₹16,000 avoided backup credit are hypothetical opt-ins.
* **Industry / C&I (`ci_bpcl_ev_hub`, `ci_cold_storage`, `ci_commercial_it`, `ci_1shift`, `ci_2shift`, `ci_continuous`):** ToD energy charges + monthly maximum demand charge (`₹/kVA`) + avoided diesel generator (DG) outage fuel offset (user-editable `₹/kWh`).

## 5. Valuation & Subsidies (`src/finance_utils.py`, `src/06_api.py`)

* **PM Surya Ghar PV CFA (Residential):** `₹30,000/kW` (first 2 kW) + `₹18,000` (3rd kW), capped at `₹78,000`.
* **Battery support scenarios** — The planner can model hypothetical pack subsidies. All grants and credits require separate customer eligibility checks.
* **11-Year NPV & IRR:** `8%` discount rate, `3%/yr` tariff escalation, `0.5%/yr` PV degradation, `1%` O&M, and thermal battery replacement (at `4%/yr` pack cost decline when thermal life `< 11 yr`); IRR solved via pure-Python bisection.
* **EMI Neutrality:** 10-year loan at `7%` p.a. on `90%` of net CAPEX compared directly against `annual_saving_p50 / 12`.

## 6. LightGBM + Split CQR Surrogate (`src/05_train_surrogate.py`, `sector-cqr-v3-pan-india`)

The city-stratified split uses 3,919 training, 840 calibration and 841 held-out simulated cases. For nominal 80% coverage the trainer estimates the quantile of $\max(\hat y_{10}-y,y-\hat y_{90})$ at $\min(1,\lceil0.8(n+1)\rceil/n)$ using the higher sample quantile on each sector's calibration set. It expands the lower and upper endpoints by that margin and includes the median prediction.

| Sector | Test cases | Annual savings R² | MAE (INR/year) | Empirical coverage |
| --- | ---: | ---: | ---: | ---: |
| Residential | 472 | 0.9921 | 2,165.1 | 85.17% |
| Industry | 369 | 0.9887 | 35,157.5 | 84.55% |

These values refer to the [saved surrogate](../artifacts/eval_report.json). Its historical 24-design timer covers two model calls. The planner scores six outputs and calculates discounted value. The full request additionally performs annual simulations. Neither timing establishes hosted response latency.

* Top-ranked design is re-verified on the exact 3-year (`2023–2025 × 6 seeds`) historical weather physics twin before returning monthly and seasonal tables.

## 7. Peer-Reviewed References & Model-vs-Assumption Boundary

### Established Scientific & Industry Backbone
| Engine Layer | Model / Equation Used | Primary Citation |
| :--- | :--- | :--- |
| **Hourly Weather** | 2023–2025 hourly GHI, DNI, DHI, ambient temperature and wind | Open-Meteo Archive, CC BY 4.0. See `src/01_fetch_weather.py`. |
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
* **Surrogate coverage** — Split CQR targets 80% marginal coverage for exchangeable simulated inputs. Field performance remains unverified.


## 8. Dynamic thermal model and site assumptions

* **Dynamic thermal state (replaces the static ambient + rise proxy).** Per 5.12 kWh module: $Q=(P_m\,1000/V)^2R_{int}$, $T_\infty=T_{eff}+Q\,R_{th}$, $T_{t+1}=T_\infty+(T_t-T_\infty)e^{-3600/(R_{th}C)}$ with $C=30{,}000$ J/K, $R_{int}=0.15\,\Omega$, $V=51.2$ V. $R_{th}$ is set per cooling scenario so the uncurbed peak is 61.4 / 47.8 / 43.5 °C at 45 °C ambient. BMS derate $f=\mathrm{clip}\big((60-T)/(60-50),0,1\big)$ multiplies discharge power (the same rule as the pitch-deck twin); an hourly guard reduces power to target 60 °C. Passive heating alone can exceed that threshold. These parameters describe a lumped model with no measured calibration.
* **Battery life (11 zones preserved):** $\text{life}=\min\!\big(15,\;0.2/(\text{cycle fade}+\text{calendar fade})\big)$, both Arrhenius-accelerated by mean cell temperature (calendar fade 0.8–1.5 %/yr at 25 °C), retaining coastal/Konkan (`1.35×`), sub-Himalayan (`1.22×`), and cold-desert (`1.45×`) environmental ageing multipliers.
* **Critical load:** in an outage the system serves $c\cdot\text{load}$ from PV then battery; the remainder is shed. Industry baseline and new-case diesel both cover only the critical share.
* **Net metering:** surplus kWh are banked month to month; leftover credit at year end is paid at the export rate.
* **Supports:** DISCOM dispatch pay and the Rs 16,000 backup credit are opt-in (default off). ToD peak surcharge is +10 %, solar-hour discount −20 % across all 11 residential cities.
* **PV-only designs** (zero battery) are in the training set and the candidate grid; **PV capex** Rs 55,000/kWp (mono PERC) and Rs 59,400/kWp (TOPCon); **roof area** 8.6 / 8.0 m² per kWp.
* **Validation:** `src/07_loco_eval.py` reports 11-city leave-one-city-out accuracy next to the in-distribution split; monthly P10/P50/P90 use 3 weather years × 6 load/outage seeds (18 runs/month).

The site twin splits round-trip efficiency equally between the two directions using its square root. Hourly kW multiplied by one hour gives kWh. Charging is limited by surplus, available capacity, power and temperature. A grid-connected discharge respects the larger of the seasonal floor and any configured reserve. During outages the critical load may draw down to the depth-of-discharge floor. A reserve restricts discharging and does not add energy. The planner stress illustration uses a separate piecewise curve. Agreement with a presentation target is not a measurement.

## 9. Financial Lab through Step 27.11

The public planner keeps the valuation in section 5. Financial Lab studies compare
matched grid, solar and solar-plus-storage cases. They use full-precision bills
and check that incremental battery NPV equals combined NPV minus solar NPV.
Export opportunity cost enters LCOS only, since the simulated bill already
accounts for lost exports. The sensitivity engine repeats the archived year
until stored energy and pack temperature close to within 1e-7 kWh and 1e-6 °C.

The VPP study applies the same tolerances separately to every battery cohort
under each dispatch strategy. Hourly additional service equals independent
feeder demand minus coordinated demand. Sum signed values for net energy.
Only eligible delivery in the union of called hours earns energy fees.
Participant payments, utility fees, penalties and retail bill transfers cancel
in the consolidated account. Battery purchase and participation NPVs use
different references. Fleet payments cannot be assigned to a single site.

The research protocols and downloadable results are in the repository under
[site studies](https://github.com/shubhamFoT/Geo-Smart-BESS/tree/main/reports/finance_27_5)
and [fleet studies](https://github.com/shubhamFoT/Geo-Smart-BESS/tree/main/reports/finance_27_6).

### Site ledger

Let G, S and B be the grid, PV and combined annual bills settled on matched
hourly traces. Industrial bills include diesel and monthly demand. Year-zero
PV outlay is installed PV less conditional PV support. Incremental storage
outlay K is pack plus installation less the hypothetical pack subsidy.
For years t = 1 through H, define q = ceil(modelled battery life),
age = (t − 1) mod q and f = (1 − battery benefit degradation)^age.

* PV cash flow equals (G − S) times (1 + tariff escalation)^(t−1) times
  (1 − PV degradation)^(t−1), less escalated PV maintenance.
* Battery cash flow equals f times [(S − B) times (1 + tariff escalation)^(t−1)
  plus eligible year-one dispatch receipts], less escalated maintenance
  including subscription, less pack replacement. Receipts have no price escalation.
* Replacement occurs at positive multiples of q strictly below H. The initial
  replacement quote is multiplied by (1 − cost decline)^t. Installation
  and initial support are excluded. Age resets even for a free replacement.
* Combined cash flow is the sum at every date. Project NPV sums cash flow
  divided by (1 + discount rate)^t including the negative initial outlay.
  IRR requires one sign change and a bracketed root. Sustained payback
  interpolates across the last negative cumulative balance. Discounted payback
  uses discounted balances. The API omits payback on zero outlay.
* LCOS divides K plus discounted storage maintenance, replacement and
  charging opportunity cost by discounted delivered kWh. The latter cost
  rebills PV imports using combined exports. Energy and opportunity cost
  scale with f, and opportunity cost also follows tariff escalation.
* Minimum extra support is the positive NPV deficit when it fits within K.
  The peak payment threshold solves the same deficit with existing dispatch
  income removed, divided by discounted eligible kWh. Zero eligible energy
  cannot remedy a deficit. Tariff thresholds account for monthly floors and
  possible disconnected viable regions. See the intervals in the API.
* For principal P, monthly interest i and n monthly payments, EMI is
  P i / (1 − (1 + i)^−n), or P/n at zero interest. Equity cash flow starts
  at minus down payment and deducts 12 EMIs per loan year from project flow.
  A short horizon can truncate the displayed debt schedule.

### Service settlement

Count only positive import reductions in called hours unless exports are
opted in. Multiply by availability and cap at the smaller of contracted
power and the optional cap. A passing event requires positive service
and the stated minimum fraction of requested energy. Shortfall uses actual
capped delivery before the eligibility test. Utility procurement savings
use physical event import reductions and rebound charges cover all extra
imports. Availability payments use called-hour headroom, not delivered energy.

The feasibility interval tests existing owners, aggregator and utility at a
fixed revenue share. In annual equivalents, households need their bill and
wear deficit covered by fixed plus shared revenue. The aggregator must cover
those transfers, expenses, penalties and annualized infrastructure. The
utility sets the ceiling after avoided costs, rebound, retail transfers,
penalties and programme costs. New purchase value adds independent battery
investment NPV to participation NPV. The purchase deficit is reported separately.

See [Financial Lab operation](FINANCE.md) for request formats and limitations.

## 10. V4.1 service and network studies

The historical reference dispatch remains available as
`src.vpp_engine.reference_dispatch`. The optimized implementation uses the
same hourly recurrence. At AC charge c and discharge d, with η = √RTE,
stored energy changes by ηc − d/η kWh per hour. Usable discharge respects
the larger of the reserve and the inaccessible energy below the DoD
floor. The charge and discharge product is zero for each cohort. Two
different cohorts can legitimately exchange energy in opposite directions.
Annual cyclic runs require each cohort to close within 1e-7 kWh and 1e-6 °C.

### Optional service dispatch

At dispatch start each day the planner uses an hourly LP with energy and
power budgets, predicted net demand and independent operation. The
service target is additional relief on top of forecast autonomous discharge.
Actual local PV surplus supplies charging. A predicted dispatch request
is clipped in the hourly simulator to realized demand, headroom, SOC and
thermal limits. Only replayed injections are used for the service ledger.
The default combined forecast uses previous-day values and seeded stress
errors. Perfect and single-input oracle cases are diagnostic. The historical
controller is also an oracle comparator.

For requested duration H, let mᵢ be the minimum additional available
power over the first H called hours of event i after nonnegative clipping,
availability and any cap. For N events and target p, the historical rating
is the ceil(pN)-th largest mᵢ. A nonpositive rating is undefined. This
screen uses fixed initialization and the tested schedule. It is distinct
from delivered energy divided by requested energy and from a guaranteed
firm commitment. See [LP weights, forecasts and replay](../reports/v4_1/dispatch.md).

### Distribution Grid

On a balanced 100 MVA base, bus load current is conjugate(S/V). Sum
downstream currents toward the slack and update child voltage by
V_child = V_parent − Z I_branch. Complex branch loss is |I|² Z. Grid
power minus loads and losses must have magnitude at most 1e-6 MVA.
The solver reports failed snapshots explicitly. Transformer and line
loading use current relative to nominal voltage ratings. The model omits
unbalance, shunts, protection, islanding and active voltage controls.
[Topology and numerical checks](../reports/v4_1/grid.md) specify all
synthetic parameters and comparison modes.

### Uncertainty

Module ohmic heating is I²R. A first-order lumped thermal model approaches
ambient minus assumed PCM offset plus I²R Rθ exponentially with time
constant Rθ C. Annual fade combines temperature-adjusted calendar and
equivalent-cycle losses. [Thermal equations, parameter table and
scenario results](../reports/v4_1/uncertainty.md) identify the pack
assumptions and their limitations. Joint stress cases use no calibrated
probability distribution. No physical validation is implied.

## Multi-objective dispatch

Step 27.19 uses a daily HiGHS LP in MW, MWh and one-hour steps. The
decision is discharge only. Local PV charging remains in the cohort
simulator. For each dispatch hour let N be forecast residential net demand,
A forecast independent discharge less charging, O estimated demand behind
participating meters and T the lesser of contract and service cap divided
by availability. Zero availability disables the delivery target.

For nonnegative discharge D, the LP bounds total energy by the presently
available AC inventory above reserve. Individual hours are bounded by
nameplate power and positive net demand after respecting the forecast lower
network limit. A lower bound on D covers forecast net demand above the
upper network limit. Clip this lower bound to the attainable hourly maximum
and scale it down proportionally if it exceeds the available inventory.
Count these relaxations separately. Reducing the forecast requirement can
leave actual network violations. Physical battery limits always apply.

The following slacks enter with nonnegative coefficients.

* U covers max(0, A + T − D) in active calls. Set its coefficient to zero without a target.
* X covers max(0, D − O), a proxy for exported discharge.
* B covers max(0, A − D). R covers each absolute change in N − D over adjacent hours within the window.
* P covers the maximum positive N − D.

Normalize the five nonnegative priorities by their sum. Let C be nameplate
fleet MWh, H the nominal average residential MW and K the base tariff times C.
K and price times MWh are in thousands of rupees. For n hours, m called
hours, availability a, participant payment per kWh p, shortfall charge f,
import tariff b and export credit s, minimize

```
w_service  × [Σcall U / max(mT, 0.001) + af Σcall U / K]
+ w_peak   × P / H
+ w_owner  × [Σ(−b D + max(b−s, 0) X) + ap Σcall U] / K
+ w_wear   × ΣD / C
+ w_return × [ΣB / C + ΣR / (nH)]
```

H has a 0.001 MW floor. Throughput and opportunity cost are proxies. Wear
and ramp have no separate cash charge. An annual peak cap alone could
obscure single-hour network overloads. The LP therefore bounds forecast
network flows before trading economic objectives. A lexicographic dispatch
would require successive solves and a fixed ordering. The bounded sample
instead exposes the effect of user preferences, with final AC compliance
as a separate acceptance criterion.

At replay the peak-majority mode targets forecast residual demand and
customer-majority mode limits discharge to aggregate local use before
service and network corrections. Service tracking scales by
min(1, 3 w_service), preserves forecast energy for later calls and
apportions scarce energy across remaining event hours. The controller
clips the current command to observed network headroom and available
cohort power. It serves local demand first. Each cohort applies thermal
guard, cold lock, reserve and charge exclusion. The replay accounts for
energy as ΔSOC_kWh = η charge_kWh − discharge_kWh / η, η = √RTE.
No future recharge is promised. Repeating-year economics close the initial
and terminal pack states numerically. Contract tests use the initial
forward pass to avoid a future-dependent starting inventory.

### Radial network check

Use the V4.1 six-bus topology, unity-PF storage and PV, and constant
load power factors. Nominal downstream branch power is P₀ + αp + jQ₀
where p is residential import and α is 1, 1, 0.4, 0 or 0 along the five
branches. Intersect the limits on |P₀ + αp + jQ₀|, grid import/export and
the LinDistFlow voltage 1 − Σpath(rP + xQ) / Sbase. The default 5% planning
margin reduces import and apparent-power limits to allow for loss and
current error. Reactive demand is fixed. Losses enter final comparison
through AC verification. For every hour compute branch currents from
conjugate constant-power injections, sweep back to the source, then
propagate Vchild = Vparent − ZI. Stop within 80 sweeps at voltage change
below 1e−11 pu, with complex balance error at most 1e−6 MVA. Failed solves
invalidate a schedule and suppress annual loss totals. This procedure
does not solve AC optimal power flow.

See the [experiment and assumptions](../reports/v4_2/README.md).
