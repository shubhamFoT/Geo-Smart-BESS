# Step 27.19 · Network-aware dispatch and contract trials

The balanced dispatch improved the V4.1 predictive case on delivery, peak
and AC loading. Under the original payment terms it still left households
worse off than independent operation. It also increased network losses
slightly. The experiment exposes a trade-off and provides no firm offer.

## Reproduction and boundaries

From the project root with the pinned Python dependencies on Linux, run

```sh
OPENBLAS_NUM_THREADS=1 python -m scripts.study_v42 > /tmp/v42.json
python -m pytest tests/test_multi.py
```

[Archived results](evidence.json) contain model and weather digests, inputs,
solver diagnostics, constraint counts, forecast cases and financial ledgers.
Timings depend on hardware and cache order. [Equations](../../docs/EQUATIONS.md#multi-objective-dispatch)
and [job examples](../../docs/FINANCE.md#v42-dispatch-jobs) define the methods.
The original [service](../finance_27_6/README.md) and [V4.1 predictive](../v4_1/dispatch.md)
studies define the benchmarks. Historical weather comes from Open-Meteo.
All loads and the balanced six-bus circuit are synthetic.

The matched Jaipur 2025 run uses 30,000 homes, 10,000 with PV and batteries,
12 representative cohorts per populated group, 510 kWh/month, 3 kWp,
5.12 kWh LFP, 20% reserve, population seed 42 and forecast seed 23.
Independent operation starts at 18:00 and coordination at 17:00 IST.
The daily call requires **additional** import reduction of 10 MW each
hour from 20:00 to 22:00. Annual request is 7,300 MWh. Every called
hour is capped, so an event with less than 1e−7 kWh unmet is full.
The tolerance covers arithmetic noise. Zero commitment has no reliability
estimate. There is no minimum eligibility filter in this case.

### Dispatch and hourly AC verification

| Strategy | Delivered MWh | Energy % | Full / 365 | Short MWh | Residential peak MW | Min pu | Max line % | Max transformer % | Violation hours | Loss MWh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | 2826.59 | 38.72 | 0 | 4473.41 | 43.660 | 0.9615 | 92.93 | 80.29 | 0 | 882.56 |
| V4.1 predictive | 6628.08 | 90.80 | 74 | 671.92 | 51.958 | 0.9578 | 112.39 | 96.96 | 10 | 900.54 |
| Balanced | 6639.39 | 90.95 | 92 | 660.61 | 45.895 | 0.9601 | 98.80 | 86.16 | 0 | 900.98 |

The PV reference without storage peaked at 57.832 MW and independent
storage at 52.064 MW, with 115 and 16 AC violation hours respectively.
V4.1 reported 0.9674 pu at the original controller's residential peak.
The lower 0.9615 here spans **all hours**. Reactive demand depends on gross
load, and other loads need not coincide with that peak. Only line overloads
were observed for the predictive schedule. The balanced schedule completed
25.21% of all calls versus 20.27% under V4.1. It gained 11.31 MWh and
cut residential peak by 6.06 MW, still 2.24 MW above the original.

The balanced case solved 365 LPs (maximum 29 iterations). One day required
6.47 MWh of forecast bound relaxation. Planned delivery was 4,966.68 MWh.
After current-hour correction and electro-thermal replay, 832 hourly
setpoints differed, totalling 3,976.26 MWh of absolute revisions.
Maximum command-to-replay mismatch was 1.1e−11 kW. Only replay enters
settlement. Cyclic SOC and temperature tolerances are 1e−7 kWh and 1e−6 °C.
First-pass results with 50% opening SOC are archived separately.

All 8,760 balanced AC hours converged in at most 11 sweeps with maximum
complex residual 6.81e−11 MVA or smaller. Maximum linear voltage and
loading errors were 0.00405 pu and 3.80 percentage points. Grid import
including losses and nonresidential loads reached 51.016 MW. Maximum
absolute reactive flow was 20.32 MVAr. Reverse flow occurred in 92 hours
inside the allowed range. A 45 MW import limit, 0.97 pu minimum and
zero export yielded **276 violating hours** and 6,046.93 MWh. The
controller cannot correct uncontrollable loads, out-of-window overloads
or all effects of nonlinear flow and limited inventory.

## Sampled trade-offs

Each row is an evaluated annual replay. The selected default coincides with
balanced. Among AC-passing rows, minimize negative eligible energy,
shortfall, residential peak, negative owner NPV, total charge plus discharge,
negative flexibility magnitude, maximum absolute ramp and AC loss.
Dominance requires weak improvement on all eight and strict improvement on
at least one. Four distinct settings remain nondominated in this sample.
No interpolation or global frontier claim is made.

| Priority | Eligible MWh | Full / 365 | Short MWh | Peak MW | Voltage / line / transformer hours | Throughput MWh | Model life yr | AC loss MWh |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| Balanced | 6639.39 | 92 | 660.61 | 45.895 | 0 / 0 / 0 | 28414 | 8.63 | 900.98 |
| Delivery | 6601.65 | 67 | 698.35 | 45.895 | 0 / 0 / 0 | 28647 | 8.59 | 900.23 |
| Peak, excluded | 1746.86 | 0 | 5553.14 | 51.294 | 0 / 6 / 0 | 26847 | 8.98 | 897.99 |
| Household | 3270.11 | 0 | 4029.89 | 45.212 | 0 / 0 / 0 | 28501 | 8.64 | 885.06 |
| Longevity | 194.86 | 0 | 7105.14 | 46.047 | 0 / 0 / 0 | 5738 | 15.00 | 1033.52 |

A preference name describes the LP coefficients. It does not guarantee the
best realized score. Forecast errors, energy allocation and current-hour
corrections can reverse the expected order. Mean model life weights cohorts
by population and remains uncalibrated.

### Financial effects

Net billing, 15 years, 8% discount, 3% escalation, 4% annual pack cost
decline, ₹1.60 per eligible kWh with 75% participant share. All other
payment and avoided cost terms default to zero. These are residential
customers with no industrial demand charge. NPV figures below are aggregate
₹ million. Consolidation uses existing-owner participation. Purchase adds
the independent investment separately.

| Strategy | Existing owners | Aggregator | Utility | Consolidated | Buy and join |
|---|---:|---:|---:|---:|---:|
| Original | 9.958 | 9.678 | −19.636 | 0 | −222.692 |
| Predictive | −94.047 | 22.693 | 71.354 | 0 | −326.698 |
| Balanced | −93.745 | 22.732 | 71.013 | 0 | −326.396 |
| Delivery | −95.008 | 22.603 | 72.405 | 0 | −327.659 |
| Peak | −43.074 | 5.981 | 45.512 | 8.419 | −275.725 |
| Household | 4.754 | 11.196 | −15.950 | 0 | −227.897 |
| Longevity | −320.259 | 0.667 | 501.474 | 181.882 | −552.910 |
| Balanced with alternative prices | 30.096 | 63.920 | 135.650 | 229.667 | −202.554 |

Balanced owners lose ₹15.912 million annually on bills versus independent
operation and receive ₹7.967 million. Export effects are already in bills.
No default point gives all three parties nonnegative NPV at the specified
payment. A separate hypothetical replay with ₹6/kWh avoided procurement,
₹2/kWh rebound cost and ₹4.50/kWh service revenue delivered 6,638.04 MWh.
Its fixed-dispatch gross annual payment interval is ₹25.18–45.72 million.
All parties pass at the tested terms for existing owners. Purchasing remains
negative. Real procurement value and operating costs need independent evidence.

## Forecast sensitivity and contract trials

The combined case uses yesterday's same-hour demand and solar, multiplied
by seeded Gaussian perturbations with standard deviations 8% and 15%
and multipliers clipped to 0–2. It lags independent net discharge. The
first day starts at nominal average demand with zero PV and offset. Single
error cases give perfect information for the other series. Oracle inputs
include realized future data. Cyclic results are repeating-year diagnostics.
Only the fixed-start combined trials below are used for sizing.

| Balanced forecast | Delivered MWh | Full / 365 | Peak MW |
|---|---:|---:|---:|
| Oracle | 7123.57 | 332 | 45.820 |
| Demand error | 6642.09 | 92 | 45.895 |
| Solar error | 6645.58 | 95 | 45.895 |
| Combined | 6639.39 | 92 | 45.895 |
| Double perturbation | 6665.19 | 97 | 45.933 |
| Alternate seed 137 | 6648.57 | 91 | 45.895 |

All six passed the annual AC check. Doubling the hypothetical perturbation
improved this single realization. The scenario range is uncalibrated.

Re-optimize 1 and 3 MW separately for one and two hours beginning at 20:00.
Require ≥95% full calls **and** zero annual AC violations separately in 2024
and 2025. Select the largest passing candidate, then evaluate it on 2023.
If none pass, test the smallest for diagnosis only. The older 2023 year was
already examined in V4.1, so this is a retrospective selection holdout with
no prospective guarantee. Each commitment faces 731 development days and
only one diagnostic commitment per duration faces the 365 check days.

| Duration | MW | Year | Energy % | Full calls | AC violation h | Mean shortfall kWh/call |
|---|---:|---:|---:|---:|---:|---:|
| 2 h | 1 | 2024 | 99.38 | 357/366 | 2 | 12.35 |
| 2 h | 3 | 2024 | 97.85 | 320/366 | 3 | 128.80 |
| 2 h | 1 | 2025 | 98.01 | 343/365 | 1 | 39.83 |
| 2 h | 3 | 2025 | 95.56 | 285/365 | 1 | 266.68 |
| 2 h | 1 | 2023 | 99.13 | 353/365 | 0 | 17.36 |
| 1 h | 1 | 2024 | 100.00 | 366/366 | 2 | 0 |
| 1 h | 3 | 2024 | 99.99 | 365/366 | 3 | 0.15 |
| 1 h | 1 | 2025 | 99.45 | 363/365 | 1 | 5.48 |
| 1 h | 3 | 2025 | 99.32 | 362/365 | 1 | 20.37 |
| 1 h | 1 | 2023 | 100.00 | 365/365 | 0 | 0 |

**No candidate passed both development years.** The previous V4.1
two-hour ratings of 6.426, 3.767 and 3.301 MW (2023–25) screened the
unchanged dispatch without this joint AC gate. They answer a different
question. None of these smaller requests counts as improvement at 10 MW.

For 1 MW over two hours in 2025 the quarterly counts were 84/90, 87/91,
89/92 and 83/92. Minimum hourly and event delivery were zero. The p95
shortfall was 217.71 kWh and the maximum 2,000 kWh. A fixed-population
comparison gave 342 full events at 10,000 batteries and 253 at 5,000.
Separate 45% reserve, generic NMC and double-error cases gave 362, 253
and 297 full calls respectively, all with AC violations. Reserve changes
the independent comparator too. Three weather years and overlapping
synthetic scenarios cannot establish firm service.

## Performance and verification

One sequential WSL process, single OpenBLAS thread, recorded 10.77 s for
the initial comparison, 13.57 s for the subsequent sample reusing the
balanced point, 26.86 s for two-hour trials and 25.80 s for one-hour trials.
Peak process RSS was 344.32 MiB. An earlier run of the same calculations before a whitespace correction took 3.84, 5.12, 10.00 and 9.81 s respectively with peak RSS 351.55 MiB. Both runs gave identical scientific results. These measurements omit HTTP and startup
and are single observations. Use the offline script for the full matrix.
The interactive backend retains a single process-local execution slot.
Numerical checks compare scalar AC snapshots to the vector sweep, integrate
cohort SOC independently, count capped events, audit forecast chronology,
and reconcile stakeholder accounts. No hardware or field validation was performed.

### Local release checks

The full suite passed 146 pytest cases (68.44 s, 19 existing import
deprecation warnings) and 105 script checks (7 telemetry, 10 twin API,
52 VPP, 36 finance). The final loopback run recorded 23 successful HTTP responses
against the local application as a baseline in 7.59 s. The browser suite
passed 27 Financial Lab checks in Chromium plus 17 V4.1 and 21 V4.2
checks in each engine, 141 checks in total. New suite elapsed times
were 65.97 s Chromium, 14.10 s Firefox and 12.10 s WebKit in sequence
on a shared backend. Later engines reused cached studies. Viewport
automation does not establish physical-device behavior.

Use the [V4.1 local commands](../v4_1/acceptance.md) and run
`BROWSER=chromium node scripts/v42_browser.cjs` with the same server
and Playwright installation. Repeat for firefox and webkit. CI runs
the same three engines. Tests cover a rejected submission, cancellation
of a delayed response, exact CSV content, financial settlement, responsive
layout, active study cleanup and the annual KPIs above.
