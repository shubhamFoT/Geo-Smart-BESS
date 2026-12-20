# Financial Lab verification · 27.8

Run `python -m pytest tests/test_finance_audit.py tests/test_finance_api.py -qs`
from the project root. Run `python -m scripts.benchmark_finance` in a fresh process.
The tests exercise FastAPI with archived weather and actual dispatch. They do
not establish field accuracy or investment suitability.

## Repeat-year sites

The reference generator is `scripts.finance_sensitivity_study.sites`. Default
Jaipur uses home A, 510 kWh/month, 3 kWp mono PERC, 5.12 kWh LFP, 2025, seed 42,
15 years at 8%, 3% annual tariff and maintenance escalation and 4% pack cost
decline. No grants, dispatch fees or additional maintenance. The residential
subscription is included once. All table amounts are simulated INR.

| Case | Storage NPV | Combined NPV | Year one storage savings |
|---|---:|---:|---:|
| Jaipur net billing | −20,374.78 | 46,819.74 | 5,877.21 |
| Jaipur net metering | −96,234.46 | 91,410.06 | −1,576.62 |
| Jaipur ToD | −60,912.59 | 67,267.13 | 1,894.04 |
| Mumbai BPCL hub, 2024 leap year | 677,823.32 | 9,428,977.28 | 254,968.69 |
| Leh sodium-ion, 2023 ToD | −84,302.58 | 29,911.75 | 900.07 |
| Kochi 6 kWp, net metering | −110,841.24 | 74,961.66 | −999.25 |
| Jaipur zero battery | 0 | 67,194.52 | 0 |
| Delhi composite climate, NMC | −116,526.86 | −44,857.12 | 5,360.04 |

The first seven storage NPVs match the published amounts within half a paise.
The Delhi case adds composite climate coverage. The Mumbai profile uses 25,000
kWh/month, 120 kVA, 100 kWp TOPCon, 102.4 kWh LFP and seed 77. Leh adds 4 kWh
daily EV demand and 45% critical load. The four archived Jaipur grids supply
484 coordinate pairs for regression of both battery and combined NPV.

Each Jaipur break-even changes one assumption at a time. The base shortfall
is ₹20,374.78, equivalent to 38.808748% of pack cost, or a separate hypothetical
payment of ₹1.635205 per eligible kWh. Repricing at each rate gives an absolute
residual below ₹0.0001. Marginally smaller rates fail. The oversized 10 MWh
store with 0.1 kWp delivers zero cyclic energy, so LCOS and a compensation
threshold are undefined and upfront assistance alone is insufficient.

## Numerical controls

Independent sums reconstruct annual and cumulative discounted flows, sustained
crossings after the last deficit, LCOS, monthly outstanding debt at zero and
7% interest, replacement timing and cost, and year zero equity. The default
absolute tolerance of 1e-6 INR accommodates floating-point summation, with
1e-12 relative allowance at fleet scale. Hourly closure requires 1e-7 kWh
and 1e-6 °C per battery. Injected temperature drift must return 422 after 40
passes. The solver cannot certify uniqueness of a periodic state.

The old replacement count used positive expenditure. A free future pack
reset ageing but vanished from the count. Installed batteries now expose the
actual interval years strictly before the horizon, including free packs.
This changes event reporting only. Archived monetary results are unaffected.

## Fleet audit

The 27.6 Jaipur population and daily 20–22 IST, 10 MW call reproduce 57.831805,
52.063864 and 43.660197 MW peaks for baseline, independent and coordinated
dispatch. The additional reduction is 8.403667 MW. Gross positive and negative
shifts are 2,860.819 and −2,862.243 MWh. The signed −1.424 MWh also reconciles
to the difference in net grid exchanges. Of 7,300 MWh requested, 2,826.591 MWh
qualify at the default minimum (38.72% delivered). No call was fully delivered
in 365 days. Eligibility differs from full performance.

A zero-payment run and an illustration paying ₹1.60/kWh with a 75% household
share and ₹0.10/kWh shortfall charge give identical consolidated flows.
With zero external values and programme costs, the latter gives aggregate
existing-owner NPV ₹9.96 million, aggregator ₹5.85 million, utility −₹15.81
million and consolidated zero. Buying and joining versus PV alone yields
−₹222.69 million across the enrolled fleet. No simultaneous participation
interval exists at this share. This aggregate, perfect-forecast feeder
simulation provides no electrical power flow or contracted service guarantee.

## Execution evidence

40 audit and API cases passed in 62.45 s, with six existing loader deprecation
warnings. A concurrent local WSL run measured TestClient request time in seconds,
excluding process startup. These are individual observations, not service limits.

| Endpoint | Empty cache | Changed economics | Identical repeat |
|---|---:|---:|---:|
| evaluate | 1.3626 | 0.0139 | 0.0092 |
| vpp/economics | 22.4874 | 0.1311 | 0.0099 |

This verifies software accounting and numerical repeatability against archived
simulations. Synthetic loads, degradation, thermal response and lifetime need
independent measurement. No bench, field or certification evidence is implied.
