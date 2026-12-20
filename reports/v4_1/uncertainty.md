# 27.16 · Thermal and ageing stress tests

Recreate stress.json from the repository root with the pinned runtime.

```sh
python -c 'import json; from src.uncertainty import Stress, uncertainty; print(json.dumps(uncertainty(Stress(terms={"energy_inr_kwh":1.6})), indent=2, allow_nan=False))'
python -m pytest tests/test_uncertainty.py tests/test_dispatch_equivalence.py tests/test_strategy.py tests/test_distribution.py
```

All pack parameters are inherited engineering assumptions in
[hardware_catalog.json](../../configs/hardware_catalog.json). No pack
calibration or measured accuracy is established. [CALCE Battery Data](https://calce.umd.edu/battery-data)
includes A123 1.1 Ah LFP and INR18650-20R NMC cells. Neither supplies the
matching pack, enclosure, humidity and operating history needed to validate
these 51.2 V modules, or a sodium-ion calibration. No parameters were fitted.

| Catalogue entry | Rθ K/W | Rated cycles | Calendar loss/yr | Ea/R K | DoD | RTE |
|---|---:|---:|---:|---:|---:|---:|
| Generic NMC | .341 | 1200 | .015 | 2600 | .80 | .90 |
| Tropical LFP | .028 | 4000 | .008 | 1450 | .90 | .93 |
| IP65 | .039 | 3800 | .008 | 1500 | .88 | .92 |
| Sodium ion | .039 | 3800 | .010 | 1400 | .85 | .90 |

For each hourly constant-power interval use module power P in W after
division by module count and sqrt(RTE). Heat Q = (P/51.2)² × 0.15 W.
T∞ = ambient − PCM offset + Q Rθ. The offset is 5 K for IP65 and
sodium ion and zero otherwise. T' = T∞ + (T − T∞) exp(−3600/(30000 Rθ)).
The analytic step stays between its starting temperature and equilibrium.
The tests also compare 24 steps with the closed-form solution at −20, 25
and 50 °C. This does not test spatial gradients, PCM depletion, voltage
variation, transient hot spots or actual safe operation. The catalogue
charge floor is 0 °C (−20 °C for sodium ion), with hot derating at
50–60 °C. Model SOC spans the usable DoD above the inaccessible floor,
with discharge further limited by reserve. These control thresholds do
not establish an experimentally valid temperature or SOC domain.

Age acceleration is max(1, climate multiplier × exp[(Ea/R)(1/298.15 −
1/Tmean,K)]). Multipliers are 1.35 for specified humid climates except
IP65, 1.45 for cold desert and 1.22 for sub-Himalayan cold for packs
with a nonnegative charge floor, otherwise 1. Calendar fade is scaled
by acceleration. Cycle fade is 0.2 × annual equivalent cycles divided
by max(1, rated cycles / acceleration). Life is 0.2 divided by the sum
of annual fades, capped at 15 years. Average temperature masks extremes.
SOC dwell, cell imbalance, ageing feedback and changing duty are unresolved.

At severity 1 the harsher case adds 2 °C to pack ambient, 20% to both
resistances and 25% to calendar loss, reduces rated cycles by 20%, DoD by
6% relative and RTE by three percentage points. The milder case reverses
these changes. Smaller severity scales each shift linearly. These are joint
hypothetical perturbations without probabilities or confidence intervals.
Demand, PV and prices remain fixed. Both original dispatch modes are
replayed to periodic closure before service attribution and settlement.

| Jaipur 2025, ₹1.60/kWh | Peak °C | Max heat W | Life yr | Eligible MWh | Buy and join NPV ₹ million |
|---|---:|---:|---:|---:|---:|
| Milder | 42.58 | 148.15 | 11.12 | 2733.18 | −147.90 |
| Catalogue | 45.90 | 191.17 | 8.61 | 2826.59 | −222.69 |
| Harsher | 49.44 | 237.05 | 6.44 | 2924.21 | −393.32 |

Additional service depends on the independent counterfactual. A higher
delivery difference here coincides with worse purchase economics.
These scenarios do not bound all outcomes or establish commercial viability.
