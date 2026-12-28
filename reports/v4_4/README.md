# V4.4 • Campus energy sharing

The local candidate compares 2025 hourly plans. [Baseline audit](AUDIT.md) · [annual ledgers](results.json) · [AC replay](ac.json) · [timings](performance.json) · [legacy data boundaries](../../CAMPUS.md).

## Decision

| Simulated change | IIT Gandhinagar | DU North |
|---|---:|---:|
| A → C, PV expansion bill reduction ₹/yr | 14,585,791 | 8,123,214 |
| C → B, local storage ₹/yr | 26,173 | 385,545 |
| B → D, coordination ₹/yr | 39,413 | 58,257 |
| B → D, coincident peak reduction kW | 0 | 2.25 |
| B → D, imports avoided kWh | 5,630 | −110 |
| D → E, flexible tasks ₹/yr | 57,265 | 230,420 |
| E → I, idle recovery ₹/yr | 78,366 | 1,623,165 |
| A → I, complete bill reduction ₹/yr | 14,787,008 | 10,420,601 |
| B → D, incremental NPV ₹ | −1,861,411 | 308,753 |
| C → D, incremental NPV ₹ | −7,582,526 | −1,665,225 |

Subtract unrounded bills before rounding. The first five monetary steps telescope to A → I. C → K and C → S are alternate conservation and task ablations. Never add those standalone estimates to the chain. A already delivers 303.46 and 131.39 MWh between groups respectively. Direct sharing changes by zero from B to D. Only coordinated battery routing, charging access and timing change. The IITGN evening rule R costs just ₹77 more per year than D. No technical necessity for a complex controller follows. With the two reported IITGN solar components plus carport and no expansion, B → D saves zero.

The hypothetical DU common account combines billing diversity and physical transfers. Compare D bills across topologies directly. The separate-account D costs ₹55.832m annually versus ₹52.952m with one account. Assuming ₹10m extra capital, ₹0.1m/yr additional upkeep, no differential replacements and unchanged eligibility, the difference has ₹9.845m positive NPV. This is a counterfactual only. Each results.json NPV is relative to its own A. Subtracting those NPVs across topologies would change the baseline. No connection, tariff consolidation or investment is recommended without permission and a utility study.

FoT is an independent proposed pilot with nine equivalent buildings. Annual gross demand is 1.988 GWh. Coordination alone changes its simulated bill by just ₹16. Start with an authorized gross meter, a plug-load survey and a manual scheduling trial. Compare calendar-matched shadow operation over a term. Require preserved service, revenue-meter reconciliation, reviewed protection, manual override, battery warranty and installed prices before any commitment.

## Engineering contract

- Frontend and Node use the same engine. Each node is a group of equivalent buildings with common aggregate installed PV, inverter, pack and feeder. Count multiplies per-building circuit ratings only. Duplicate or split groups manually for heterogeneous assets. Integer accounts define disjoint star clusters. A single ID models one bus. Distinct IDs isolate each group. A hypothetical new connection requires a deliberate edit. Sharing represents an internal allocation. No legal settlement, power trades, cross-account banking, islanding, switching or field authorization is modelled.
- scripts/plant_data.py reads the V4.3.1 presets, historical weather and hourly twin PV per kWp. Reuse Delhi and Gandhinagar only. The 2025 timetable reproduces the three legacy gross demands. Open hours are half-open local intervals. Teaching weekend activity is 18%, vacations 12%, hostel term weekday 09–17 activity 45%, otherwise 100% before occupancy. Hostel vacations scale to 35%. Events override exams, which override normal activity. HVAC scales above 24°C and below 16°C. Inactive room losses use 2% at IITGN and 10% elsewhere. Recovery fractions are 15% and 60%. Lab and continuous critical circuits are protected. The last occupied hour holds a task of up to 20% of rated plugs times occupancy. Greedy scheduling moves it intact to the lowest account net demand in its window. No multi-day deadlines, process state or EV travel model.
- Hourly AC kW equals kWh. Each node balances PV + delivered receipts + grid + discharge against end use + export + sent + charge + spill. Serve local demand first, then route surplus by node order with 2% losses and a common 1,500 kW sending cap per account. Account order can affect results. Use local residue for B. R, D, F, E and I can additionally charge across the bus and supply peers from packs. Exports default off, receive zero credit and are capped per account when enabled. Grid is continuously available. Service is a constraint, not a resilience result.
- A uses existing PV, C expanded PV, B independent packs and R evening discharge from 18:00. D uses rolling energy-limited water filling from the VPP method. Minimise peak kW over forecast residuals subject to remaining AC energy, relaxing inverter and routing constraints for the level calculation. Bisect 28 times. Clip the current action against the actual fleet and allocate sequentially. No full-horizon optimality or savings bound. E adds flexible tasks and I idle recovery. F replaces future net load with yesterday's hourly weather, PV and occupancy outcome combined, with zero future on day one. Perfect-information D is a reference, not a mathematical upper bound. F still uses retrospective charge cancellation. No field forecast accuracy or autonomous controller is claimed.
- Balanced holds an additional quarter of usable hostel inventory until 18:00. Peak removes that hold. Cost uses peak control with demand charges and immediate service without them. Renewable prioritizes direct discharge, preserve halves usable inventory. These are heuristics. For the action plan compare feasible B/R/D by NPV, peak, bill, spill or throughput respectively. No weighted sum of incompatible units. Check full results because an objective can worsen another metric.
- Tropical LFP uses 5.12 kWh module equivalents, √0.93 charge and discharge efficiency, a 0.5 C maximum, 25% default reserve, fractional power availability and the twin's one-hour RC solution. Charge locks below 0°C. Linear derating spans 50–60°C and predicted heating clips power. Dynamic inventory and temperature persist through each day. Cancel unused charges latest first, undo matching transfers, then replay SOC and temperature. Daily closing inventory equals the opening reserve without a grid refill. No energy borrowing. Thermal history carries overnight. This boundary excludes seasonal storage and can suppress multiday value.
- Energy charge is ₹7/kWh plus ₹400 per monthly maximum hourly kVA per account at PF 0.95. Screening rates are uniform across sites. CO₂ uses the CEA average 0.727 kg per imported kWh from the historical study. No marginal emissions inference. PV costs ₹39,000/kWp, LFP ₹10,254 plus ₹2,000/kWh installed. No separate inverter quotation. Control capital is one allowance per study, ₹2m IITGN, ₹100k DU North and ₹450k FoT. Include 1% annual maintenance. Temperature-accelerated calendar and equivalent-cycle fade determine life to 80%, capped at 15 years. Replace at rounded-up life intervals before year 11. No differential replacements in the central B/D comparison. Repeat first-year operation at constant real prices over 11 years discounted at 8%. No progressive capacity fade in the hourly run, tax, financing or residual proceeds.
- Central D annual IITGN direct receipts are 831.291 MWh, charge 10.111, discharge 9.403 and network loss 17.167. DU North gives 324.652, 56.196, 52.263 and 6.688 MWh. Peak temperatures are 45.39°C and 45.77°C. The proxy flags any hour with transformer apparent flow above 5 MVA, a group above 3 MVA or linear 4% rated drop outside 0.95–1.05 pu. Congestion beyond the transfer cap is assessed after dispatch. A flag invalidates investment screening.
- Independent AC replay uses src.distribution.solve. Replace scheduled transfer penalties with physical losses on one hypothetical 5 MVA transformer (0.01 + j0.05 pu on its own base) per account and 11 kV radial branches (0.08 + j0.06 Ω, 3 MVA). Gross load PF 0.95 lagging, inverters unity. All 175,200 D/E account-hours converge with no voltage or loading violations. D minima are 0.97867 and 0.99605 pu. Maximum loading is 74.61% and 16.85%. AC losses of 32.95 and 3.98 MWh replace the proxy in this diagnostic only. Slack reversal occurs in 155 and 2,195 account-hours despite zero scheduled exports. E has 154 and 2,184 reversals. The scheduled zero-export constraint is **not AC-certified**. Require feedback curtailment and re-optimisation before assuming the bills are attainable. Do not add AC losses to the proxy ledger.

## Reproduction and evidence

Use the pinned Python environment and Node 24. Supply Playwright 1.56.1 via NODE_PATH. Run commands from the repository root. Regeneration updates the candidate files. Copy regenerated plant files into docs/plant before release.

```sh
python -m scripts.plant_data
node scripts/plant_study.mjs
node tests/plant.test.mjs
python -m scripts.plant_ac
python -m scripts.study_v42 > /tmp/v42-replay.json
python -m scripts.verify_study /tmp/v42-replay.json
python -m pytest -q tests
python -m uvicorn src.server:app --host 127.0.0.1 --port 8077
# In a second shell
for b in chromium firefox webkit; do BROWSER=$b node scripts/plant_browser.cjs; done
```

Results use one-at-a-time stress cases. occupied raises hostel daytime activity to 100%, solar halves new PV, battery doubles both kWh and kW, tariff sets ₹4 and ₹100, bottleneck limits transfers to 50 kW, overload uses 400 kVA, noExpansion zeros added PV. connected merges North accounts synthetically. Overload flags 8,108 IITGN and 1,758 North D hours. No confidence intervals are inferred.

The directory uses [JoSAA's official institute table](https://josaa.admissions.nic.in/applicant/seatmatrix/instituteview.aspx) for 2026–27. Save the HTML and run `python scripts/plant_catalogue.py /path/to/instituteview.aspx`. Includes 23 IITs, 31 NITs, 25 IIIT institutions plus Vadodara's Diu site, IIEST and IISc. [Seven IISERs](https://www.iiseradmission.in/iisers) are listed separately. The categories follow admissions families and do not confer statutory status. DU remains separate. Generic entries use a labelled editable FoT example with Delhi weather. Check local schedules, feeder and weather before interpretation.

Checked 28 December 2026. See [institutional sources and periods](../../CAMPUS.md). [IITGN NIRF](https://iitgn.ac.in/assets/pdfs/nirf/nirf-2026/SDG_Institution_NIRF_2026.pdf) and [solar breakdown](https://csd.iitgn.ac.in/wp/practice3/) reconfirm 500 kWp. Reported 2024–25 consumption of 15.965 GWh and 626.5 MWh renewable output remain distinct from the 11.708 GWh and 812.5 MWh simulated in 2025. The legacy hostel page returned HTTP 403 on recheck. Treat its count as an unconfirmed inherited input. [Daulat Ram 2025–26 p. 75](https://dr.du.ac.in/sites/default/files/2026-03/DRC%20AR%2025-26.pdf#page=75) corroborates 333 kWdc. No load is extrapolated from acreage. Measured data require authorized user import. All site electrical connections and all expansions are synthetic. Thermal, weather-derived PV and life parameters are engineering estimates. All reported benefits are simulated outputs.


## Verification record

Local Linux/WSL, Node 24.24.0 and the repository Python environment, 28 December 2026. Two independent full study runs produced byte-identical results.json. Annual comparisons of ten cases took 2.40 and 1.12 s at IITGN, 6.86 and 3.66 s for North and 2.94 and 1.68 s at FoT. Single D first-day kernels took 0.38–6.28 ms, excluding browser startup and preceding-day state reconstruction. Study process peak RSS was 253 MiB. These are local Node timings, not hosted capacity guarantees. The worker runs one comparison at a time and is terminated on edits. No new server simulation workload.

- 188 Python regression cases passed on the mounted app in 72.28 seconds. Telemetry 7, twin API 10, VPP 52 and finance 36 standalone checks passed. Seven Node tests pass, including an annual IITGN recomputation, storage boundaries, account connections, protected meter shocks, priority constraints and cash flows.
- scripts.verify_study matched the historical V4.2 scientific sections, inputs and weather fingerprints. The V4.3.1 comparison reproduced all 36 annual rows. No archived study was overwritten.
- Playwright 1.56.1 on Chromium, Firefox and WebKit passed the new and legacy campus suites at 1440 and 375 CSS pixels on local FastAPI. The final UI also passed the static-server matrix. Finance passed in Chromium and v41_browser, v42_browser and release_browser passed across all three engines. Temporary user-space WebKit libraries were required on this host. No physical-device test, production promotion, Docker verification or hosted CI run.
