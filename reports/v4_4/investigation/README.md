# Why a campus with batteries still peaks at 17:00

Steps 29.15–29.22 • 2025 IST simulation • 28 December 2026 review

**At IIT Gandhinagar no eligible surplus existed on the peak day.** The original controller starts every day at reserve and accepts only unused PV. No redistribution of that empty usable inventory could reduce the peak. The same observation does not apply to every controller or campus. This report retains the old calculation and separately prices a revised AC study. Both are synthetic planning studies.

## 1. Root cause in the original model

[Hourly ledger, nodes, transfer links and monthly peaks](peaks.json) • [lagged forecasts](forecast.json)

Friday 16 May 2025, 17:00–18:00. Original IITGN cases C (expanded PV), B (local storage) and D (coordinated storage) all draw 3,430.713 kW. A, with only installed PV, draws 3,702.593 kW. E, with flexible tasks, draws 3,417.753 kW. The original D 17:00 balance follows in kW.

| Group | Demand | PV | Local PV | Received | Sent | Grid |
|---|---:|---:|---:|---:|---:|---:|
| Academic | 1219.680 | 111.018 | 111.018 | 42.187 | 0 | 1066.476 |
| Laboratories | 1155.200 | 0 | 0 | 0 | 0 | 1155.200 |
| Library and administration | 326.775 | 0 | 0 | 0 | 0 | 326.775 |
| Hostels | 834.480 | 231.098 | 231.098 | 0 | 0 | 603.382 |
| Common facilities | 278.880 | 0 | 0 | 0 | 0 | 278.880 |
| Carport | 0 | 43.048 | 0 | 0 | 43.048 | 0 |

Demand 3,815.015 minus PV 385.163 plus 0.861 transfer loss closes to the original import. The hostel operates at its evening activity level when the 09–17 weekday reduction ends. Teaching remains open until 18:00 with final-hour tasks. Both contribute to the peak.

- The campus generates 8,318.53 kWh that day. Its lowest hourly import is about 977 kW. All 24 charging and discharging entries are zero. Academic and hostel SOC open and close the peak hour at 37.5/150 and 75/300 kWh respectively. Output available above the floor is zero. Even removing the extra hostel hold would release nothing.
- Inverter capability is 60 + 120 kW. Pack temperature is 38.99°C at hour end, ambient 39°C. Neither pack derates. The busiest proxy feeder is at 40.53%, the 5 MVA proxy transformer at 72.23%, and transfers use 43.05 of 1,500 kW. Increasing inverter ratings alone has no effect.
- B and D both receive 831.29 MWh of direct shared PV over the year and C does too. A already receives 303.46 MWh. The expansion changes the resource. The coordination increment in this direct sharing metric is zero. D saves ₹39,413 relative to B by reducing annual imports 5.63 MWh. Their monthly demand fees coincide.
- At DU North on Thursday 29 May, 17:00, original B draws 2,898.510 kW versus D at 2,896.256. The science teaching pack opens at 24.837 kWh, with a 22.5 kWh floor, and supplies 2.253 kWh. The three other packs start at their respective floors. The nine independent accounts have no transfers between them. Total demand is 3,025.11 kW and PV 126.60 kW. Original D saves ₹58,257 while importing 110 kWh more over the year because monthly billing maxima fall. The other eight accounts cannot draw from the science pack.

## 2. Revised accounting and physical limits

[Independent AC replay](independent-ac.json) • [MILP benchmark](milp.json)

The original scheduling proxy loses 2% of each transfer. Replacing that assumption with the radial feeder losses while replaying the same decisions leaves excess generation in low-load hours. On D, reverse flow totals 1,524.73 kWh across 155 hours at IITGN (maximum 12.78 kW) and 3,905.18 kWh across 2,195 DU account-hours (maximum 4.14 kW). These violate a zero-export scenario. Actual permissions remain unknown.

The design lab schedules on a common bus per account with no fixed transfer haircut. It limits active transfers, bounds outward injection, curtails excess PV and settles the calculated AC slack. Zero export conservatively requires aggregate net consumption before line losses. Permitted exports have no cash credit. For the rolling controller, each charging trial checks the actual AC result and bisects the charge scale if necessary. Residual infeasible hours are recorded. This is limited corrective control. It does not solve AC optimal power flow, curtail essential loads or certify arbitrary topologies. In constrained cases it can reject a feasible alternative. Legacy policies are replayed on the revised bus and screened separately.

Assume a balanced 5 MVA transformer, 0.01 + j0.05 pu on its base, star branches at 11 kV of 0.08 + j0.06 Ω and 3 MVA, 0.95 lagging gross load and unity PF converters. The JS solver iterates squared current and voltage. An independent Python backward/forward complex-current sweep independently prices hourly grid power and monthly maxima from the injection stream. The implementation validates the network and settlement calculation, not the empirical accuracy of loads. Across 38 cases and 1,664,400 account-hours, maximum JS/Python slack disagreement was below 0.000001 kW and central annual bills agreed within ₹0.01. New central cases had zero excess exports, terminal inventory misses, overloads or voltage violations. With a 50 kW export allowance, G reversed in 118 and 5,408 account-hours respectively. Maximum exports were 49.79 and 49.99 kW. Neither exceeded the modeled allowance. An actual installation would need interval protection and an interconnection review.

## 3. Controller comparison

[IITGN annual](iitgn-annual.json) · [16 May trace](iitgn-days.json) · [DU annual](north-annual.json) · [29 May trace](north-days.json). JSON days contain 24 ordered campus totals starting at midnight. Annual hour indices start at zero. No changes were made to the original solar sizes, thermal pack catalogue, tariff assumptions or weather.

| Case | Control and information | IITGN peak kW | DU peak kW | IITGN bill ₹m | DU bill ₹m |
|---|---|---:|---:|---:|---:|
| A | Installed solar only | 3736.40 | 2996.17 | 90.884 | 64.434 |
| C | Expanded PV only | 3460.11 | 2901.97 | 76.132 | 56.294 |
| B | Legacy independent, retrospective | 3460.11 | 2901.97 | 76.104 | 55.907 |
| D | Legacy heuristic, retrospective | 3460.11 | 2899.71 | 76.062 | 55.847 |
| V | Causal, local surplus charging | 3460.11 | 2901.97 | 76.104 | 56.076 |
| P | Causal, coordinated surplus charging | 3460.11 | 2901.97 | 76.062 | 56.005 |
| J | Same surplus policy with current-day foresight | 3460.11 | 2899.71 | 76.062 | 55.989 |
| L | Import-backed, local pack routing | 3460.11 | 2901.97 | 76.033 | 56.037 |
| G | Import-backed, joint routing | 3460.11 | 2901.97 | 76.016 | 55.977 |
| U | Local routing with forecast margin | 3460.11 | 2901.43 | 75.857 | 56.014 |
| Q | Joint routing with forecast margin | 3460.11 | 2901.43 | 75.848 | 55.943 |
| O | Import-backed, perfect daily information | 3277.40 | 2775.16 | 75.345 | 55.614 |
| H | O with greedy flexible scheduling | 3264.22 | 2738.26 | 75.287 | 55.392 |

**Reading the comparisons.** V/P, L/G and U/Q each share the same information, loads, service, inverter and tariff boundaries and 25% daily start and end SOC. Local policies restrict pack access to the local service sink while shared PV continues flowing. Firm sink capacity differs accordingly. Compare V against P for the joint value of remote pack access and its larger eligible evening demand. G and Q additionally permit paying for imports earlier in the day. Comparing them to V changes more than coordination. The legacy F uses retrospective correction and remains a historical control only. S shifts tasks without storage and K recovers idle demand. H changes the task timing while conserving daily task energy.

**Prospective dispatch.** Forecast each future account net load from the same hour seven days earlier, falling back to yesterday in days 2–7 and zero on day one. Use current observations for the present action. The price of lost accuracy is material. The lag forecast MAE excluding day one is 147.09 kW at IITGN and 15.50 kW per DU account-hour. This combines weather, PV and activity errors. It is a single-year exploratory test.

The planner bisects a peak target until energy above it fits usable AC inventory. It clips current actions to available power, temperature-dependent RC limits, feeder and transfer room. It prefers local charging and discharge before sharing residual power. Market prices are screening inputs. In 08–14 IST precharge is considered if the forecast excess above the observed monthly billing peak, capped at fleet power, times ₹400/0.95 exceeds one inverter-hour of loss and cycle cost. The cost proxy uses pack price divided by rated cycles plus import price times (1/RTE − 1). G uses the forecast directly. Q adds one fleet power rating to the forecast risk margin and holds output below the prior monthly peak less this margin. These are heuristics. Peak priority bypasses the price hurdle. Charging may increase imports.

The hourly reserve rule limits usable stored energy to what can discharge across four dark hours against fixed critical loads, allowing peer support within account limits. Measured loads have no assumed guaranteed minimum. From 18:00 progressively serve remaining demand, spreading remaining inventory over hours 20–23. No future actual weather or loads enter V/P/L/G/U/Q decisions. If the sink or thermal capability disappears, carry the state forward and flag each missed terminal boundary. No retrospective correction or free disposal. V/P and U/Q start from identical reserve conditions. The conservative sink bound can strand usable capacity, especially at isolated DU sites. A prefix invariance test changes later temperature, solar and gross meter readings and checks the earlier actions exactly.

**Failure mechanism.** On 16 May, the IITGN G and Q lagged maximum was 2,921.02 kW before losses, versus actual 3,429.85. Prior May slack peak was 3,347.09. Even adding 180 kW to the forecast did not trigger precharge. O charged about 350 kWh in hours 8–9 and delivered 180 kW at 17:00. The AC peak fell by 182.71 kW because line losses also fell. The exploratory peak-priority policy also supplied 180 kW that hour but moved its annual maximum to 14 May 17:00 at 3,347.09 kW. Its local comparator peaked at 3,277.40 kW and cost ₹82,304 less per year. More coordination is not consistently advantageous. DU Q cuts 0.54 kW against C but exactly zero against U.

**Exact short benchmark.** SciPy HiGHS solves a 24-hour MILP per account on the original peak dates. Minimize import cost plus the monthly fee applied to that day's maximum and pack wear per DC kWh. This treats the day as setting the month, exaggerating incentives on nonbinding days. Nodal positive and negative flows balance at a shared bus subject to transfer, feeder and transformer limits. Binary pack decisions exclude simultaneous charge/discharge. SOC cycles to reserve. Worst daily ambient and equilibrium heating set a conservative power bound below derating. The task variant chooses one allowed hour per task using binary assignments. The surplus variant caps total charging by hourly surplus. Central export is zero. Gaps were below 1e−8. Only this linearized daily objective has a solver certificate. AC flow is checked afterwards. O has perfect forecasts but a restricted charge window and sink bound. Its annual performance is no upper bound.

| AC-checked daily maximum kW | Surplus only | Paid precharge | Paid precharge + tasks |
|---|---:|---:|---:|
| IITGN 16 May | 3460.11 | 3277.40 | 3264.22 |
| DU 29 May | 2899.71 | 2757.67 | 2712.22 |

## 4. Sensitivity and feasibility

[IITGN surface](iitgn-surface.json) · [DU surface](north-surface.json). Each row holds B, V, P, G and Q and a matched A boundary. The first 16 cells per site span 0, 50%, 100%, 150% of proposed additional PV and 0, 50%, 100%, 200% of proposed storage with proportional inverters. Installed PV remains 500 or 333 kWp. Central additions are 1,200 or 960 kWp. Central fleet sizes are 450 or 360 kWh at 0.4 C. Ranges bracket the base design, with no implied roof survey. The surface's Pareto label applies to G in the factorial subset only. The zero-storage G design still includes control cost. Use C for the passive PV investment.

Annual **V minus P bill** in ₹. Columns are additional PV fractions. Each cell compares identical equipment.

| Site / pack scale | 0 | 0.5 | 1 | 1.5 |
|---|---:|---:|---:|---:|
| Either / zero | 0 | 0 | 0 | 0 |
| IITGN / 0.5 | 0 | 1,085 | 23,287 | 52,525 |
| IITGN / 1 | 0 | 1,181 | 41,500 | 92,031 |
| IITGN / 2 | 0 | 1,181 | 71,321 | 214,211 |
| DU / 0.5 | 626 | 106 | 37 | 130 |
| DU / 1 | 36,478 | 45,509 | 71,704 | 94,903 |
| DU / 2 | 105,581 | 129,356 | 207,385 | 313,349 |

The design variations are analyst scenarios. Inverter-only scales of 0.5 and 1.25 span 0.2–0.5 C within catalogue limits. 10–45% reserves span the allowed floor and a stronger service reserve. Availability of 0, 50 and 100% represents outages and derating. Transfer budgets of 0, 50, 500 and 1,500 kW span isolation to the reference bus. The central alternative adds a storage feeder per account. Central storage has no local load, so the local-only comparator there strands the pack. Its large access advantage cannot establish a placement benefit. Compare the same controller between placements instead.

IITGN allocation of new PV entirely to teaching, equally or entirely to hostels yields V → P annual differences of ₹52,789, ₹40,742 and ₹41,497. These do not change total PV. No DU cross-account relocation is assumed. Full hostel daytime activity versus the normal 45% reduces the IITGN coordination difference to ₹39,095. Shifting academic hours one hour earlier or later produces IITGN G peaks of 2,756 and 3,763 kW. Weather and occupancy can change end use when hours move. This is a schedule sensitivity, not dispatch savings. Under 400 kVA transformer stress, G flags 8,381 IITGN hours with 119 terminal misses and 1,837 DU hours. Exclude these designs. No control benefit appears at zero transfer capacity or zero available power in the V/P pair.

## 5. Practical economics

[Incremental cash-flow checks](economics.json). Flat ₹7/kWh and ₹400/kVA-month at PF 0.95. Annual energy is priced at the AC slack. Demand fees sum monthly maxima per account. Simple annual real cash flows span 11 years at 8%, with 1% capital upkeep and temperature/cycle-dependent pack replacement. No separate inverter premium, salvage or progressive loss of capacity. Operational wear guides decisions, while the cash ledger prices replacements once. No asset price or tariff is a vendor quote.

| Annual reduction / incremental NPV | IITGN | DU North |
|---|---:|---:|
| Installed solar only, natural sharing already active | ₹0 before control cost | ₹0 before control cost |
| Hypothetical existing packs on installed PV, V → P | ₹0 / −₹2.143m | ₹36,478 / +₹0.153m |
| Additional PV only, A → C | ₹14.752m / +₹55.171m | ₹8.140m / +₹18.000m |
| Controls on expanded fixed fleet, V → P | ₹41,500 / −₹1.847m | ₹71,704 / +₹0.405m |
| Buy packs and controls, C → P | ₹69,625 / −₹7.554m | ₹289,346 / −₹2.768m |
| Buy packs and guarded dispatch, C → Q | ₹283,585 / −₹6.026m | ₹351,135 / −₹2.327m |
| Task scheduling on existing PV, no packs | ₹56,984 / −₹1.736m | ₹118,895 / +₹0.742m |
| Idle recovery on existing PV, no packs | ₹78,741 / −₹1.581m | ₹1.594m / +₹11.270m |

None of the pack inventories is institution-reported. Fixed-fleet comparisons cancel common capital and do not imply that the equipment is owned. For controls alone, the V → P maximum break-even capital after maintenance is ₹276,526 and ₹477,780 against ₹2m and ₹100k assumed. For storage and controls, C → P supports only ₹463,929 and ₹1.928m against ₹7.514m and ₹4.511m. The capital ceiling equals (annual bill saving × annuity factor − differential replacement PV) / (1 + 0.01 × annuity factor). Negative ceilings mean no positive upfront price is supported. DU C → O gives just +₹17,517 under perfect information and C → H adds flexible service. Those results cannot justify a forecast-based purchase.

A hypothetical DU single electrical account with ₹10m connection cost saves ₹2.964m annually under P versus the nine-account P case, +₹10.445m NPV but 16.58 kW higher peak. It combines tariff aggregation and physical transfers. There is no demonstrated right or verified infrastructure for this connection. Screen installation, protection and metering costs before any decision.

## 6. Reproduction

Run in the repository root with Node 24 and the existing Python environment. The browser lab bounds each worker to ten annual designs with a cancel control. It ranks screened candidates on AC peak reduction, NPV, PV utilization and worst pack annual fade. A blank budget imposes no limit. Infeasible designs are excluded. Generic inputs can cause solver failure. The laboratory does not change the legacy annual playback.

```sh
node scripts/peak_audit.mjs
node scripts/controller_study.mjs
node scripts/forecast_audit.mjs
python -m scripts.dispatch_milp
python -m scripts.check_controller_ac
python scripts/check_investigation.py
node tests/plant.test.mjs
node tests/design.test.mjs
python -m pytest -q tests
python -m scripts.study_v42 > /tmp/v42-audit.json
python -m scripts.verify_study /tmp/v42-audit.json
```

Passed locally with 188 Python tests, seven original campus tests and six new Node cases. The historical scientific record matches. Both campus browser suites passed on local FastAPI at 1440 and 375 CSS pixels in Chromium, Firefox and WebKit. The final static design lab passed the same three-engine matrix including zero budget, ranking, cancellation and mobile width. No hosted CI, physical measurement or hardware validation is implied.
