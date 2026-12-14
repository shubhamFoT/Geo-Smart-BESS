# Additional VPP flexibility and stakeholder accounts • Step 27.6

All delivery is simulated. All contracts, payments, avoided costs and programme
expenses here are hypothetical. No commercial tariff, procurement saving, network
deferral, equipment lifetime or feeder operation has been field verified.

## Reproduction

Run from the repository root with the project virtual environment active.

```bash
python -m scripts.vpp_service_study
python -m pytest tests/test_vpp_services.py -q
```

The study regenerates the JSON and CSV files in this folder. Durations depend on
local load. The physical inputs are the repository's 2025 historical weather,
illustrative tariff and hardware files, and seeded synthetic residential demand.
The service engine is Python-only. For example

```python
from src.vpp_services import Fleet, Service, Window, Contract
from src.vpp_finance import Terms
from src.finance_sensitivity import Sensitivity

fleet = Fleet()
call = Contract(windows=(Window(20, 22),), contracted_kw=10000)
s = Service(fleet, call)
r = Sensitivity.coordinated_service(s, Terms(energy_inr_kwh=1.60, share=.75))
```

Use Fleet(cfg, fixed=True) across an adoption sweep. The legacy population
generator advances a random stream as it visits nonempty technology groups.
Changing group sizes can therefore remap archetypes and random draws. The optional
mode draws the same underlying cohort templates once and splits their counts by
nested adoption. Keep seed, household count, cohort count, site and demand fixed.
The saved cases use the original population convention to match legacy Jaipur.
The zero-storage comparison tests the absence of service within its own population.

## Files and units

* annual.json records configurations, physical comparisons, event rules,
  thermal and reserve exposure, timing, annual service, inventory effects and timings.
  The constrained and early schedules reuse Jaipur's dispatch trajectories.
* hourly.csv holds feeder differences in kW and event status for Jaipur.
  daily.csv holds energy in kWh. Negative energy retains its sign.
* events.csv has one row per Jaipur call. Times are local IST with exclusive end.
* cohorts.json contains one row per representative battery home and controller.
  Multiply monetary and energy quantities by homes before aggregating. Replacement
  entries are year-end INR per represented home. Weight life and temperature by homes.
* finance_zero.json uses the main event schedule and no payments or avoided costs.
  finance_paid.json adds 1.60 INR per eligible kWh and a 75% participant pool.
  finance_illustration.json adds example operating costs and procurement prices.
  finance_infeasible.json retains those expenses but removes procurement benefits.
  finance_constrained.json uses the capped service and a shortfall charge.
  All financial values are fleet totals in INR. Limits are level INR/year except
  the dimensionless minimum share. The terms and rates appear in each file.

## Physical interpretation

One population feeds three annual runs. No storage is the solar investment
reference. Independent operation serves each household deficit during its local
window. Coordinated operation uses an ideal historical forecast to set a daily
peak-shaving target and can export from participating homes. Matching the two
clock windows does not make these control laws identical. This aggregate feeder
has no network power flow, outages, communications failure or forecast uncertainty.

For each policy the annual map starts at the same configured initial state.
Terminal per-cohort stored energy and temperature seed the next pass. Only a full
pass satisfying max absolute residuals of 1e-7 kWh per home and 1e-6 °C is used.
Failure after 40 passes raises an error. Periodic states can differ by controller.
First-pass quantities are diagnostics only and cannot be passed to settlement.
The annual model omits commissioning, replacement fill energy and interannual
weather variation. An 80% reserve limits discharge, without forcing grid recharge.

Service equals independent minus coordinated signed feeder demand. Two equivalent
decompositions are import reduction plus added export, and extra discharge plus
reduced charging. Never add the two decompositions. Positive and negative hours
are reported separately. Additional imports outside calls are a rebound proxy
and may precede an event. There is no causal assignment to individual calls.
Thermal-limit unit-hours include derating or a guard reducing potential power.
Reserve-floor counts measure occupancy, not unmet service caused by that limit.
Ramps are absolute changes ending in the indicated hour, including event entry.

## Event settlement

Contract() has no windows or commitment. The example calls 10 MW daily from
20:00 to 22:00. Window dates are ISO local dates. Weekdays run Monday 0 through
Sunday 6. Date and weekday selectors intersect. Split overnight calls at midnight.
Overlapping or adjacent hours are merged within each day before calculating
compliance and per-event fees. A call filters existing simulated operation and
does not instruct the peak controller to redispatch.

Positive import reduction qualifies by default. Enabling exports uses positive
signed service instead. Delivery is multiplied by the assumed availability
fraction, then capped at both contracted power and any lower eligible power limit.
Event performance equals total credited delivery before gating divided by
contracted energy. A pass requires positive delivery and meeting the chosen
minimum. Only passing events earn delivered-energy or event payments. A zero
minimum is deliberately permissive. Check full delivery and shortfall separately.
Penalties apply to undelivered contracted kWh, including any effect of a cap.
The constrained example uses 2 MW eligible power, 90% availability, 15% minimum
performance and INR 0.10/kWh shortfall. Availability payment uses mean capped
additional headroom over called hours in each month, summed once across months.
This is instantaneous potential with actual charging held fixed, not a guarantee
that identical power can be sustained throughout a call.

Energy, availability and event fees require explicit stacking permission to
combine. Optional performance weighting further scales energy and event fees
by event performance. Availability is separate. Penalties flow back to the
utility. Participants receive a share of gross fees plus any configured fixed
per-home payment. The aggregator bears penalties. The illustrative peak-hour
discharge payment from Step 27.5 is rejected in coordinated service mode.

## Stakeholder boundary

Rebill each cohort per month at household meters before weighting by count.
The default is residential net billing with bill floors. Coordinated home
exports can earn credit even when the whole feeder is importing. Export credit
changes are bill diagnostics, never a second deduction. The no-storage bill
for enrolled homes supplies the reference for battery investment. Purchase cost,
ordinary subscription and ordinary maintenance cancel from joining economics.
The cycle proxy uses AC discharge divided by rated kWh times usable depth in the
denominator. The twin's calendar, thermal, climate and cycle ageing approximation
sets each cohort's replacement years. Pack replacements use declining realisations
of catalog pack cost at ceiling-year intervals before the horizon. No additional
wear penalty is deducted. A small life change may leave replacement years unchanged.

Let B be independent minus coordinated bills, P the participant pool, R gross
utility payment, L shortfall penalty, M extra participant maintenance, D incremental
pack replacement expenditure, O aggregator operations, V gross avoided utility
cost, J additional procurement and G programme expense. Each year uses

* Household participation = B + P − M − D.
* Aggregator = R − L − P − O with infrastructure paid at year zero.
* Utility = V − J − R + L − G − B.
* Consolidated = V − J − G − O − M − D with the same initial infrastructure.

The utility is assumed to retain retail receipts. The accounts reconcile to
1e-5 INR per year. This is an aggregate participation test. No individual
distribution or guarantee for every cohort follows from a positive pooled NPV.
Independent battery investment NPV plus participation NPV equals coordinated
battery investment NPV relative to solar alone.

The illustration values gross event import reductions at INR 5/kWh and every
additional import at INR 3/kWh, including within calls. It assigns no value
to other import reductions or feeder exports. The default additional-import
rate follows the procurement rate unless separately set. Eligibility caps and
penalties affect payments, not physical procurement. Annual peak capacity and
demand valuations are mutually exclusive. An exogenous annual network value
requires an independent written basis. All three are zero in the study.

Lifetime projection repeats one cyclic year, escalating bills and household
maintenance separately. Payments, penalties, commercial programme costs and
avoided values are level. Nonzero battery benefit degradation is rejected until
dispatch is recomputed on a compatible declining-capability basis. The analysis
omits taxes, financing, residual value, telemetry failures and changing participation.

## Financial feasibility

Let A be the discounted annuity factor. Divide pre-transfer participant and
investment NPV deficits by A and floor at zero to get the two required payments.
Let H be the joining requirement, F fixed participant payments, s the gross
share, C operating cost plus penalties plus infrastructure/A, and U the utility
value ceiling including retail revenue changes. A sustainable gross annual R
must satisfy all three inequalities

* F + sR ≥ H
* (1 − s)R ≥ C + F
* R ≤ U

The solver handles zero and full shares directly and reports an empty interval
when the conditions conflict. With freely negotiated shares the minimum gross
payment is C + max(F,H). A single zero-margin solution is possible. Intervals
refer to level monetary transfers at unchanged physical service and do not
guarantee that a particular tariff product can implement them. They test joining
with installed batteries. New investment has its own, often much higher, hurdle.

## Interpretation of this run

Jaipur's 30,000 households include 10,000 solar and battery homes, 51.2 MWh
of nameplate storage. Independent peak was 52.064 MW and coordinated peak
43.660 MW. Across 8,760 hours gross reductions of 2,860.819 MWh coincided
with increases of 2,862.243 MWh in other hours. Signed service was −1.424 MWh.
The main call credited 2,826.591 MWh of 7,300 MWh requested. Although 364
events delivered something, none supplied all 20 MWh requested per day.
The largest outside-window import increase was 10.831 MW. The early schedule
illustrates the danger of reporting positive hours alone. Its 469.316 MWh
eligible coincided with −29.253 MWh signed service over all its called hours.

Both Jaipur controllers converged after two annual passes each. The initial
50% run depleted 15.342 MWh independently and 15.360 MWh under coordination.
Repeating that initialization would overstate annual signed service by
18.80 kWh and annual incremental participant bill savings by INR 52.64.
It did not affect eligible energy in the main window. The first pass was
excluded even where it happened to yield the same compensation.

The full illustrative case yields the following 15-year NPVs at 8% discount.
All are pooled, with no individual guarantee.

| Incremental decision | NPV (million INR) |
|---|---:|
| Join with existing batteries | 4.870 |
| Aggregator operation | 4.398 |
| Utility programme | 27.520 |
| Consolidated participation | 36.788 |
| Buy batteries and participate versus solar alone | −227.781 |

At a 75% share, the gross annual fee interval for joining is INR 3.764–7.738
million. Removing avoided procurement benefits eliminates the interval.
This conclusion depends on the illustrative price spread, retail receipts,
costs and delivery convention. A fully delivered 10 MW product would require
a different controller or contract and further simulation.
