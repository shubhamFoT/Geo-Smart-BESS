# Campus Intelligence · V4.3.0 release candidate

Run the usual local server and open Campus Intelligence. The default nine buildings illustrate a Faculty of Technology, University of Delhi scenario. Every building, schedule, cost, solar and battery input is hypothetical. No campus partnership, measured performance or operational control is implied.

## Reproduce the study

From the project root, with test requirements installed, run the following commands. Browser tests expect Playwright and the local server on port 8077.

```sh
python -m pytest -q tests/test_campus.py
python -m scripts.campus_study /tmp/campus-results
node scripts/campus_browser.cjs
```

The study writes 23 runs with four cases each. JSON records assumptions, timing, annual balances, building totals and the selected day's task ledger. CSV files hold annual comparisons and the full default Delhi trace starting January 1, 00 IST. Timing varies. The web interface returns one audit day per run to bound result size.

## API and input contract

Read `GET /campus/config` for the exact preset. Submit `{"operation":"campus","inputs":{}}` to `POST /jobs`, poll the existing handle and read its result. A partial inputs object inherits defaults. Supply all five entries when replacing buildings. Calendar months and MM-DD holidays reduce activity. Opening and closing hours define a half-open local window within a day. Start with 0 and end with 24 for continuous operation. Select audit day 1–365 or 366 in 2024. Set both battery fields to zero to disable storage. With no PV the pack has no charging source.

The optional CSV must have a plain header and 8,760 or 8,784 ordered rows. The following excerpt illustrates the first two rows.

```csv
timestamp,kwh
2025-01-01T00:00,15.250
2025-01-01T01:00,18
```

Use gross hourly energy in IST before behind-the-meter supply, with up to three decimals and at most 100,000 kWh per hour. Local validation rejects missing, duplicate and malformed rows. The browser sends an ordered base64 string of little-endian uint32 Wh readings as `meter` to fit the 64 KiB request budget. Direct clients must verify the timestamps before encoding. The server checks encoding, record count and range. Use authorized anonymous data only. Inputs and job results can remain in server memory during the job retention period. Keep job handles private.

## What the model changes

- A sums building-level loads. Lab demand scales with activity and critical kW are continuous. Closed rooms leave 10% of weather-adjusted room load running. Weekend and vacation activity factors are explicit in `src/campus.py`.
- B removes only a specified fraction of this closed-room demand. Of the plug rating, 80% follows occupancy and 20% serves one daily task scaled by final-hour occupancy. Up to this 20% can move intact within opening hours. The greedy scheduler considers groups in preset order and minimizes remaining demand less potential PV after removing each eligible task. It preserves the original slot on a tie. It can increase individual peaks. Perfect foresight and eligible tasks require field verification.
- C applies the same B load with PV. D adds the existing tropical LFP twin, including its thermal and seasonal restrictions. The initial SOC is the discharge floor. Dispatch uses regional peak hours and the existing 82nd percentile threshold even with a flat billing override. All cases assume continuous grid supply. Meter mode protects every kWh and retains the control investment assumption for B–D, so B can be uneconomic.
- Bills use hourly regional industrial rates and monthly maximum hourly kW divided by power factor. No export credit, subsidy, taxes or outage valuation. Retained PV includes charge. Battery losses subtract discharged energy and the change in inventory from charge. Grid emissions use the Indian average including renewables for FY 2023–24 of 0.727 kg CO₂/kWh from the [CEA annual report, p. 28](https://www.cea.nic.in/api/dashboardReports/view-pdf/en/7c7eaae9-5250-481d-8663-1489e9c4d27e#page=28).
- NPV uses the shared project finance calculator with 11 years, 8% discounting, constant operating assumptions, 1% annual maintenance, and pack replacement using estimated life and catalogue pricing. Inverter kW limits dispatch. The installation allowance scales with kWh and does not independently quote the inverter. D minus C isolates the battery decision. Simple payback excludes discounting and replacement.

## Release gate

The research baseline remains v4.2.1. Hosted CI and the non-root Docker check must pass before promotion. Recheck reference bills, demand intervals, export treatment, safety exclusions and assumptions before any pilot. The WebKit, Firefox and Chromium checks use simulated viewports. No physical-device certification, field validation or deployment is implied.
