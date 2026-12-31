# Campus Intelligence · V4.3.1

Choose a profile, edit its independent draft and run A–D. Campus comparison keeps the last completed results until the form changes or the module closes. No campus partnership, endorsement, live control or measured savings are implied. The original nine-building Delhi sensitivity study remains available separately.

## Study boundaries and source register

- **Legacy Delhi** (fot key) retains nine illustrative buildings for replay only. The new FoT pilot excludes shared DU hostels and private PG accommodation. Other weather anchors are counterfactuals. **Custom** starts as a separate copy. Its calendar, inventory, gross meter, supply and financial assumptions are editable.
- **DU North Campus** covers selected facilities around University Enclave and the two nearby college sites. The [DU description](https://www.du.ac.in/index.php?page=north-campus) guides geography. Arts and science represent teaching blocks, research covers separate university labs, and university hostels, central library, administration and sports/shared services each have their own boundary. Daulat Ram and Hansraj cover only their own academic and common loads. Exclude FoT pilot blocks, college residences, South Campus and other affiliated sites. No directory-wide extrapolation. The nine accounts are analytical partitions, with no implied utility topology.
- In [Daulat Ram 2024–25, PDF pp. 69–70](https://www.dr.du.ac.in/sites/default/files/2025-04/DRC%202024-25%20Annual%20Report%20_compressed.pdf) the 333 kWdc rooftop system is installed. Use its DC nameplate as 333 kWp for the whole model year. Do not infer consumption from reported expenses. The [12 July 2025 DU minutes, item 26-1-2.14](https://www.du.ac.in/uploads/new-web/12082025-ec-EC%20Minutes%20Original%20%2812.07.2025%29.pdf#page=19) describe a RESCO proposal. No proposed kW are assigned as existing. [Hansraj's AQAR](https://www.hansrajcollege.ac.in/files/AQAR_Hansraj_FINAL.pdf#page=70) indicates PV but reports kWh. No conversion to kWp is defensible from that figure. Its [green audit](https://www.hansrajcollege.ac.in/uploads/audit/Green%20Audit/Green%20Audit%20Report%20-%20Hansraj%20College.pdf) also mentions solar. Zero input excludes unquantified capacity and may overstate imports. No reconciled full-year gross kWh, floor area or unique occupancy was established for the selected footprint. Individual enrolments and directory totals would mix scopes.
- **IIT Gandhinagar** uses a single illustrative campus balance. The [campus overview](https://campus.iitgn.ac.in/) reports 399 acres. The [hostels page](https://campus.iitgn.ac.in/hostels.html) reports 12 hostels and 2,700 places. Land and bed capacity cannot normalize floor area and actual occupants. The [sustainability centre](https://csd.iitgn.ac.in/wp/practice3/) reports 500 kWp including about 190 academic, 120 hostel and 190 carport. These components sum to the baseline, with no second addition. [Research facilities](https://iitgn.ac.in/research/facilities) motivate protected labs. No existing battery quantity was established.
- [IITGN NIRF SDG 2026, PDF pp. 2–3](https://iitgn.ac.in/assets/pdfs/nirf/nirf-2026/SDG_Institution_NIRF_2026.pdf) distinguishes academic-year electricity and financial-year indicators. Neither exact electricity cutoffs nor import versus gross treatment and meter coverage are established. A teaching calendar cannot resolve meter cutoffs. Do not rescale January–December 2025 to an academic-year total. Use a gross meter import only when its year, timezone and scope match. Annual alignment alone cannot validate synthetic hourly schedules or circuits.

| Academic year | Consumption kWh | Renewable kWh | Installed kWp | Built area ft² |
|---|---:|---:|---:|---:|
| 2022–23 | 12,117,504 | 635,709 | 500 | 1,887,129 |
| 2023–24 | 14,372,559 | 650,159 | 500 | 2,169,552 |
| 2024–25 | 15,964,751 | 626,501 | 500 | 2,169,552 |

The latest area times 0.09290304 is a proxy denominator for 2025. Other denominators require in-scope inputs. The comparison divides A gross use by area or persons, A minus D peak and end use by the corresponding A quantity, D direct PV plus discharge by D end use, and A minus D bills by A end use. Missing denominators remain blank. There is no ranking.

### Local weather and tariffs

[Open-Meteo historical archive](https://open-meteo.com/en/docs/historical-weather-api) · ECMWF ERA5 via [exact request](https://archive-api.open-meteo.com/v1/archive?latitude=23.21&longitude=72.685&start_date=2025-01-01&end_date=2025-12-31&hourly=temperature_2m,wind_speed_10m,shortwave_radiation,direct_normal_irradiance,diffuse_radiation&wind_speed_unit=ms&timezone=Asia%2FKolkata&models=era5). The illustrative campus point is 23.210° N, 72.685° E. The returned grid point is 23.25° N, 72.75° E with 75 m elevation. The 8,760 local hourly labels run from 1 January 2025 00:00 through 31 December 23:00 Asia/Kolkata (UTC+05:30). Use returned timestamps without interpolation or sub-hour correction. Hourly radiation averages paired with labelled-hour solar geometry can introduce timing bias. Map 2 m °C, 10 m m/s and GHI, DNI, DHI in W/m² to engine fields. Reject gaps, non-finite values, duplicate or unordered hours. No imputation.

Run `python -m scripts.campus_weather` in a scratch checkout to rebuild and review changes. Raw response SHA-256 b4319481ba814366e25a040d5951429e0fed6206144c08a0fdbe820ff7f03c9c includes volatile request timing. Committed Parquet SHA-256 08838fd3494eb206b43fe56b5c7f1c15f610c98ef401e00fff8f85773863c8f1 is enforced at load. Use only the physics twin with assumed 23° tilt and summer/monsoon/winter soiling of 6/2/4%. The eleven-city training registry is unchanged. No Gandhinagar surrogate training or validation is claimed.

[GERC institutional HT provisions](https://www.gercin.org/wp-content/uploads/document/en_1304750473.pdf#page=190) identify government education and separate supply as considerations under historical HTP-II(B). Check the [UGVCL order](https://gercin.org/wp-content/uploads/2024/06/UGVCL-2321-2024-Tariff-Order-for-FY-2024-25-dtd.-01.06.2024.pdf#page=288) and [effective orders](https://gercin.org/orders/tariff_orders) against the actual distributor, eligibility, contracted demand, time bands, fuel adjustments and taxes before billing. No tariff classification was verified for this connection. ₹7/kWh and ₹400/kVA-month at PF 0.95 are flat, editable screening prices. The assumed dispatch window is 18–21 IST inclusive. Delhi also uses illustrative rates.

### Scenario design

A and B keep existing PV, C and D add only hypothetical expansion. D adds battery dispatch. The twin uses total PV, while investment uses incremental kWp only. An existing kWp value of zero is a greenfield assumption. Each North account gets the specified expansion, battery, inverter and controls independently. Override its rates locally or inherit common values. Duplicate registry entries, out-of-scope categories and superimposed campus loads or meters are rejected. Categories represent unique blocks within an account. Verify the real asset register before assigning physical counts. Dispatch and bill before summing. Peak is the maximum of coincident summed imports. No cross-account offsets. The aggregate battery temperature is omitted. Per-account lifetime, bills and NPV remain available.

All counts other than reported hostel count are illustrative equivalent blocks. IITGN assumes 55% of reference lighting ratings and 80% of HVAC ratings, no electric water heating increment, 2% closed-room residual, recovery of 15% of that residual and 5% flexible plug share. These assumptions represent pre-existing LEDs, sensors, solar water heaters and demand-controlled cooling described in NIRF. No savings are attributed to installing these measures. Stress tests multiply all circuit ratings by 0.7 and 1.4. They are analyst scenarios, without statistical coverage.

## Reproduce the study

From the project root, with test requirements installed, run the following commands. Browser tests expect Playwright and the local server on port 8077.

```sh
python -m pytest -q tests/test_campus.py tests/test_campus_refinement.py
python -m scripts.campus_comparison /tmp/comparison
python -m scripts.campus_study /tmp/campus-results
node scripts/campus_browser.cjs
```

The comparison exports 36 case rows and nine detailed JSON files. The legacy study writes 23 runs with four cases each. JSON records assumptions, timing, annual balances, building totals and the selected day's task ledger. CSV files hold annual comparisons and the full default Delhi trace starting January 1, 00 IST. Timing varies. Only synthetic runs return an audit day. Meter mode returns annual summaries only.

## API and input contract

Read `GET /campus/config` for the profiles map. Send the full edited profile as `inputs` with `operation` set to `campus` via `POST /jobs`, poll the returned handle and read its result. An empty inputs object runs the FoT example. A profile key alone does not load its settings. Supply all five categories for single-account profiles. North uses only the scoped account maps. Calendar months and MM-DD holidays reduce activity. Opening and closing hours define a half-open local window within a day. Start with 0 and end with 24 for continuous operation. Select audit day 1–365 or 366 in 2024. Set both battery fields to zero to disable storage. With no PV the pack has no charging source.

The optional CSV must have a plain header and 8,760 or 8,784 ordered rows. The following excerpt illustrates the first two rows.

```csv
timestamp,kwh
2025-01-01T00:00,15.250
2025-01-01T01:00,18
```

Use gross hourly energy in IST before behind-the-meter supply, with up to three decimals and at most 100,000 kWh per hour. Local validation rejects missing, duplicate and malformed rows. The browser sends an ordered base64 string of little-endian uint32 Wh readings as `meter` to fit the 64 KiB request budget. Direct clients must verify the timestamps before encoding. The server checks encoding, record count and range. Use authorized anonymous data only. Inputs and job results can remain in server memory during the job retention period. Keep job handles private.

## What the model changes

- A sums building-level loads. Lab demand scales with activity and critical kW are continuous. Outside IITGN, closed rooms leave 10% of weather-adjusted room load running. Weekend and vacation activity factors are explicit in `src/campus.py`.
- B removes only a specified fraction of this closed-room demand. Of the plug rating, 80% follows occupancy and 20% serves one daily task scaled by final-hour occupancy. Up to this 20% can move intact within opening hours. The greedy scheduler considers groups in preset order and minimizes remaining demand less potential PV after removing each eligible task. It preserves the original slot on a tie. It can increase individual peaks. Perfect foresight and eligible tasks require field verification.
- C applies the same B load with additional PV. D adds the existing tropical LFP twin, including its thermal and seasonal restrictions. The initial SOC is the discharge floor. Dispatch uses regional peak hours and the existing 82nd percentile threshold even with a flat billing override. All cases assume continuous grid supply. Meter mode protects every kWh and retains the control investment assumption for B–D, so B can be uneconomic.
- Bills use hourly regional industrial rates and monthly maximum hourly kW divided by power factor. No export credit, subsidy, taxes or outage valuation. Retained PV includes charge. Battery losses subtract discharged energy and the change in inventory from charge. Grid emissions use the Indian average including renewables for FY 2023–24 of 0.727 kg CO₂/kWh from the [CEA annual report, p. 28](https://www.cea.nic.in/api/dashboardReports/view-pdf/en/7c7eaae9-5250-481d-8663-1489e9c4d27e#page=28).
- NPV uses the shared project finance calculator with 11 years, 8% discounting, constant operating assumptions, 1% annual maintenance, and pack replacement using estimated life and catalogue pricing. Inverter kW limits dispatch. The installation allowance scales with kWh and does not independently quote the inverter. D minus C isolates the battery decision. Simple payback excludes discounting and replacement.

## Release gate

The research baseline remains v4.2.1. Hosted CI and the non-root Docker check must pass before promotion. Recheck reference bills, demand intervals, export treatment, safety exclusions and assumptions before any pilot. The WebKit, Firefox and Chromium checks use simulated viewports. No physical-device certification, field validation or deployment is implied.

### V4.6 FoT commissioning study

Choose the new building in Campus VPP. The [DU Executive Council project list, p. 22](https://www.du.ac.in/uploads/new-web/03102025-1278-Appendix-1.pdf#page=22) identifies the construction project. Current construction status comes from team input. Three synthetic circuit groups represent teaching, laboratories and administration inside one assumed account. The model borrows one of each legacy rating template, with no installed PV or storage credited. The 50 kWp expansion is a sizing trial only. Verify roof, sanctioned demand, distribution drawings, separate lab panels and occupancy after handover. Meter before shifting. DU residences require separate permissions and off-campus PGs are out of scope. No residential share is inferred. The legacy fot key remains frozen.
