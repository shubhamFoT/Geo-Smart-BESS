# 27.15 · Contract-aware dispatch

Reproduce strategy.json with `python -m scripts.strategy_study`. POST /jobs with
`{"operation":"predictive","inputs":{"forecast":"combined","reliability":0.95,"terms":{"energy_inr_kwh":1.6}}}`.
This uses the 27.6 population and 20–22 IST contract. The original controller
continues to set a daily perfect-forecast peak-shaving level. The alternative
solves one SciPy HiGHS LP each day at dispatch start through the configured end.
SciPy was already present through pvlib and scikit-learn. Pinning it avoids
introducing a separate solver runtime.

## Decision model

Use MW and hourly intervals. Forecast net demand N and independent discharge
less charging A. Choose aggregate discharge D bounded by positive forecast N
and fleet power, with sum at most current usable AC energy above reserve.
No future recharge is budgeted. Service shortfall slack covers the positive
part of A plus capped service divided by assumed availability minus D during
calls. Rebound slack covers positive A minus D. Ramp slack bounds both signs
of the inter-hour change in N minus D. Peak and optional feeder import excess
bound positive N minus D and the excess above import_limit_kw respectively.
Minimize 100 times total shortfall plus 0.4 times rebound, 0.15 times absolute
ramps, peak, twice maximum excess and 0.04 times throughput (assumed wear
0.08 less energy value 0.04). Weights are design preferences, separate from
financial terms. Aggregate energy, headroom and service are approximations.
Actual allocation clips to observed demand and divides across available
cohorts with SOC, efficiency, thermal guard, cold lock and local charge
exclusion. LP shortfall never determines settlement. The network screens
each controller's residential peak afterward. This is not AC optimal power flow.

Combined forecasts use previous-day same-hour demand and PV multiplied
by seeded unit-mean Gaussian perturbations (standard deviations 8% and
15%, clipped to multipliers 0–2), and previous-day autonomous net discharge.
Day one uses nominal average demand, zero PV and zero battery offset.
No random error distribution is empirically calibrated. Demand-only and
solar-only tests have an oracle for the other input. Both still lag the
autonomous offset. Perfect mode uses archived values including independent
operation. Weather and population generation are exogenous. Only the first
pass with fixed initialization in combined mode tests causal policies.
Cyclic runs carry terminal SOC and temperature across repeated years for
economic comparison and cannot establish out-of-sample forecast accuracy.

## Matched findings

In 2025 the original daily objective delivered 38.72% of requested energy
and zero full calls. Combined forecasts delivered 90.80% (6,628.08 MWh)
and 74 full calls. Perfect inputs reached 97.90% and 348. Demand-only
and solar-only delivered 90.83% and 90.80%. Higher delivery traded away
peak shaving, from 43.660 MW to 51.958 MW for combined. Minimum voltage
at the respective peak snapshots changed from 0.9674 to 0.9578 pu.

The default fleet has 25.6 MW nameplate discharge and mean opening usable
energy 37.85 MWh. A two-hour 10 MW request must exceed independent
operation, and mean energy does not ensure hourly headroom. Moving the
call to 19–21 cut combined delivery to 60.70%. Reducing PV to 2 kWp
gave 85.36%, raising reserve to 50% gave 95.74%, and 7.68 kWh packs gave
88.90%. The counterfactual changes too. NMC gave 60.44% with substantial
derating, unlike the default LFP case. These single changes are diagnostic,
not a unique causal decomposition. Hardware or reserve increases cannot
be ranked by additional delivery alone.

For each prefix duration, take the minimum additional deliverable power
per event after availability and cap. Sort and choose the largest level
met by at least ceil(target × days) events. Zero becomes null. Ratings
score the existing schedule at different commitments without redispatch.
At 95% the 2025 two-hour combined screen gave 3.301 MW, versus 3.767 MW
in 2024 and 6.426 MW in 2023. An earlier window gave no positive rating.
No historical level constitutes firm capacity.

With ₹1.60/kWh and 75% participant share, zero other prices, existing owner
NPV moved from ₹9.96 million to −₹94.05 million. More paid energy did not
cover the changed household bills. Aggregator and utility NPVs moved from
₹9.68 and −₹19.64 million to ₹22.69 and ₹71.35 million. The three accounts
sum to zero in each case. Neither share arrangement satisfies all parties.
