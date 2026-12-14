# Step 27.5 • Controlled financial scenarios

All amounts use INR. These simulations use illustrative tariffs and incentives.
They establish no subsidy eligibility, contract, customer return or hardware lifetime.

## Reproduction

From the repository root in the project virtual environment run

```bash
python -m scripts.finance_boundary_study
python -m scripts.finance_sensitivity_study reports/finance_27_5
python -m pytest tests/test_finance_sensitivity.py -q
```

The second command regenerates the four JSON files. Each contains axis names, inputs,
assumptions, setup run count, elapsed seconds and one record per point. Timing varies by host.
The four grids use the same Jaipur 2025 residential net-billing case and 11 evenly
spaced values per axis. Override the axes in Python for other ranges or resolutions.

```python
from src.finance_sensitivity import Sensitivity
from src.finance_break_even import break_even
from src.twin_api import TwinRequest

site = Sensitivity(TwinRequest())
policies = site.compare_policies()
result = site.evaluate(pack_subsidy=.25, horizon_yr=20, battery_om_inr_yr=500)
limits = break_even(site, discount_rate=.09)
points = site.surface("A", [0, .2, .4], [.8, 1, 1.2], policy="tod_only")
later_dispatch = site.with_design(dispatch_start_hr=19)
```

## Repeating a year

The sensitivity default solves for the beginning stored DC energy and pack temperature
that yield the same terminal values. It starts with the legacy initialization, replays
the complete year with the same seed and carries terminal state forward. After three
passes a slowly drifting SOC may use a midpoint between bounds updated by drift sign.
This accelerates convergence for large stores. A candidate must still pass a complete
year with absolute residuals at most 1e-7 kWh and 1e-6 °C. Failure after 40 passes raises
an error. Only the converged year's energy, bills and life enter valuation. This is a
periodic operating scenario. It does not model commissioning energy, changing weather,
long-term inventory drift or the cost of filling a replacement battery. A unique fixed
point is not guaranteed. No initial energy is credited as recurring income.

The Digital Twin and the original matched adapter keep their prior defaults.
Use evaluate_matched_finance(req, cyclic=True) for the equivalent periodic baseline,
or Sensitivity(req, cyclic=False) to reproduce the legacy baseline for diagnosis.

### Boundary study

Jaipur 2025, 510 kWh/month, seed 42, LFP. Positive excess means the legacy run
overstates annual bill savings relative to cyclic operation. The warm-up uses 2024
weather with the same synthetic load settings and carries SOC and temperature into 2025.
The alternative mark adds (end minus start) times sqrt(RTE) times 7.50 INR/kWh to
legacy savings. This represents the retail value of deliverable inventory and ignores
bill floors, export value and outages. It is an experiment only.

| Battery kWh | PV kWp | Legacy change kWh DC | Legacy excess INR | Warm excess INR | Marked excess INR | Cyclic passes | Seconds |
|---:|---:|---:|---:|---:|---:|---:|---:|
|5.12|3|−2.048|5.95|0|−8.87|2|0.465|
|512|0.1|−204.8|1464.27|0|−16.99|2|0.198|
|10000|0.1|−1939.257|13566.17|9108.46|−459.97|4|0.504|
|512|12|250.909|0|0|1814.76|2|0.204|

All four final cyclic residuals were zero at reported precision. The 10 MWh case
discharged 1870.15 kWh AC from initial inventory and zero in cyclic operation.
The 12 kWp case has zero net bill in both runs. Assigning full retail value to
stranded inventory therefore overstates realizable bill savings. Extreme ratios
are numerical stress tests, not proposed designs. Times cover battery runs only.

## Controlled changes

A model holds one matched grid, solar and solar-plus-storage comparison.
Import, export and demand multipliers scale their respective baseline charges
independently. Diesel is a delivered generator electricity cost in INR/kWh.
Residential policies share physical dispatch because the twin uses a fixed
clock window. Industrial peak hours and peak-shaving logic stay fixed. The engine
uses private monthly summaries of hourly telemetry, a copied tariff and local
parameter values. Changing a physical input requires with_design or a new instance.
A change to a dispatch rule or industrial peak window cannot be represented by
a financial multiplier. It would require new twin dispatch and a fresh simulation.

Net metering banks energy forward and settles remaining surplus in December.
Only surplus settlement responds to export_mult. Net billing and ToD apply the
monthly energy bill floor before demand and diesel. These floors can produce
non-monotonic incremental savings. As import prices rise from zero, the combined
bill can leave the zero floor before the solar bill because the battery diverts
exports. Once both pay for imports, avoided imports can dominate. High export
prices can also push both bills to zero. Changing import_mult alone keeps the
ToD export price fixed at its baseline times export_mult.

Annual incremental savings equal the solar bill minus combined bill plus dispatch
less subscription, before user O&M and replacements. Industrial demand and diesel
already enter the bills. Rebilling solar imports with combined exports estimates
lost export value for LCOS only. The lifetime engine scales all bill savings with
tariff escalation and the respective benefit degradation, including diesel and
demand. Maintenance escalation applies to both additional O&M and subscription.
A fixed share of grid-connected discharge in configured peak hours is eligible
for a hypothetical flat payment. It degrades with benefits and excludes outages.
It does not measure incremental delivery relative to autonomous dispatch.

Pack and PV multipliers apply to catalog prices. BOS stays fixed. Pack subsidy
is a fraction in [0,1] of adjusted pack cost only. Backup and PV support are
absolute INR. Support is limited to eligible costs. Explicit PV support is an
illustrative capital transfer in both solar cases. No automatic eligibility is
inferred. Replacement pack price follows adjusted pack price unless replacement_mult
is supplied as an independent multiple of the original catalog price.

## Reading results

| Grid | First axis | Second axis |
|---|---|---|
| A | Pack subsidy 0–100% | Import 0.5–1.5× |
| B | Pack price 0.5–1.5× | Export 0–2× |
| C | Discount 0–20% | Annual battery benefit degradation 0–10% |
| D | Hypothetical INR 0–4 per eligible kWh | Pack subsidy 0–100% |

Each grid permits 1–4096 points. Unqualified NPV, savings, IRR, LCOS and payback
fields refer to the incremental battery. Null indicates an unavailable result.
Viability requires storage and incremental NPV at least zero within 1e-6 INR.
First-year EMI neutrality compares monthly average first-year net cash flow with
loan EMI. Sustained payback must stay recovered through the horizon. The
before-replacement comparison is null when no replacement falls inside it.
Discounted recovery uses discounted flows. None is a guarantee of affordability.

Break-even uses unlevered incremental NPV. Upfront support and installed cost
reduction are additional year-zero INR with unchanged support amounts and future
costs. Both are capped by remaining customer investment. Pack subsidy is the
total required fraction. Maximum pack price is gross INR per rated kWh, accounting
for the retained pack fraction and all linked discounted replacement costs.
Minimum dispatch price divides the deficit without payment by discounted eligible
energy. Prices, rates and multipliers are absolute thresholds holding other
inputs fixed. The tariff solver partitions nonnegative multipliers at every
monthly bill-floor crossing and solves affine NPV on each interval, including
the infinite tail. It returns all viable intervals and their requested extreme.
Null upper bounds indicate infinity. Finite roots require absolute NPV residual
at most 0.0001 INR. Boundary optima already profitable at zero are flagged.
Infeasible, unbounded, absent storage and absent eligible energy are distinct.
These are mathematical thresholds under fixed dispatch, not policy recommendations.

## Local study results

The default 15-year valuation uses 8% discount, 3% tariff and maintenance escalation,
4% replacement cost decline, catalog PV degradation, zero annual battery benefit
degradation and no support. Additional maintenance is zero. Residential storage
pays the configured INR 600 annual subscription. All numbers below are incremental
to solar alone. A dash means no feasible threshold for that single change.

| Site and policy | Annual savings INR | NPV INR | LCOS INR/kWh | Minimum pack subsidy | Maximum pack INR/kWh | Minimum import × | Maximum export × | Minimum dispatch INR/kWh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Jaipur billing |5877.21|−20374.78|10.37|38.81%|7298.46|1.1834|0.5492|1.6352|
| Jaipur metering |−1576.62|−96234.46|16.36|—|—|—|—|7.7234|
| Jaipur ToD |1894.04|−60912.59|14.45|—|1418.11|1.4984|0.3710|4.8886|
| Mumbai BPCL |254968.69|677823.32|12.51|0%|14313.19|0.8059|1.6372|0|
| Leh ToD |900.07|−84302.58|13.95|—|—|1.9932|—|7.1447|
| Kochi metering |−999.25|−110841.24|11.46|—|—|—|—|8.7289|

The zero-storage reference has zero incremental savings and NPV, undefined LCOS
and no battery thresholds. Jaipur uses the same physical design across policies.
Other cities have distinct system configurations. See scripts/finance_sensitivity_study.py
for the complete requests. Across all seven cases the study needed 19 annual
simulations including warm-up. The four saved surfaces reused the four Jaipur
simulations. The 484 price evaluations took about 0.86 s total excluding export
during the regression run and 0.26 s in a separate run. No timing is guaranteed.
