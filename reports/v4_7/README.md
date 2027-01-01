# Integrated campus research • V4.7 subsequent study

[Audit](AUDIT.md) · [Checkpoint ledger](PROGRESS.md). Historical submissions remain separate.

## Decision record • 1 January 2027

This study is a subsequent planning exercise. No field telemetry, remote actuation, promised returns or investment authorization. Measure idle circuits and verify accounts first. Survey solar sites before treating any expansion as feasible. Defer the proposed batteries under these inputs.

|Before|V4.7 comparison|
|---|---|
|Saturday 11 January saved example|10 January teaching Friday, Saturday, 15 May, 6 August and 2 November 2025. Term calendar assumed. Samples in demo47 files|
|IITGN hostel surplus spotlight|A already shares 500 kWp. Only the proposed 900 hostel and 300 academic kWp explain the expanded example|
|Annual conservation depended on site assumptions|Show both matched idle products and a zero case. Conservation excludes every shifted kWh|
|₹2m vs ₹0.1m assumed controls|₹0.1m common trial price, never a quotation. B breaks even near ₹525k at each large site, ₹48k in the pilot. Test zero through ₹2m by subtracting 1.07139 times the change from NPV|
|Historical implicit geometry|Per-group gross area, clearance, occupancy, packing and structural status. Reject excess|
|Separate research and command screens|Eight steps, existing demo links, roadmap and evidence. Browser-local worker runs only on request|

### Matched calendar 2025 outcomes

|Case|A imports MWh|E imports MWh|E NPV ₹m|F NPV ₹m|H minus E ₹m|E avoided import t CO₂|
|---|---:|---:|---:|---:|---:|---:|
|IITGN|10941|9000|55.171|55.656|−5.189|1411|
|DU North|7379|6322|18.057|18.529|−2.320|768|
|FoT proposal|502|426|2.279|2.243|0 (no pack)|55|

A installed, B conservation, C shift, D both. E hypothetical expanded PV, F adds both demand measures. G independent packs, H central per account, I central plus both, J coordinated distributed. J minus G holds distributed hardware fixed and includes extra controls, approximately +₹13,667 and +₹322,678. This does not justify buying packs. No field-owned packs assumed. H relative to E adds storage and controls. I relative to F already includes controls on both sides. Network upgrade cost defaults to zero pending engineering review.

**Audit E–F.** [Historical AC investigation](../v4_4/investigation/README.md) C→P surplus dispatch retains −₹7.554m and −₹2.768m. New H uses causal precharge, equal control price and matched idle input. H and E tie at annual peak on both large campuses. Hour indices 3257 and 3569 (16 and 29 May at 17 IST) have zero discharge and under 0.0001 kWh aggregate usable energy. Neither 180 nor 144 kW inverter headroom can supply missing energy. No forcing perfect-forecast results into the ranking. Four thermal designs all have negative H minus E, from −₹8.57m to −₹5.19m and −₹3.45m to −₹2.32m. Only hypothetical assets are evaluated.

**Audit G–I.** Original 2% × 15% vs 10% × 60% gives 11.20 and 225.05 MWh. Same low pair gives 11.20 and 11.25, high gives 223.95 and 225.05. Same central 5% × 30% gives 55.99 and 56.26. The synthetic idle component changes DU gross demand from 8.128 to 7.828 GWh. One noncritical 1 kWh academic service moves on 215 days. This saves zero end-use kWh. Monthly bills can still change. [Source and scope audit](AUDIT.md) covers A–D, H and I. DU groups use nine separate modelled accounts, without verified meter-to-building assignments. FoT has three synthetic zones in one hypothetical building.

### Solar and climate

A south-facing 1,200 kWp addition in Gandhinagar produces 1.950 GWh Mono PERC vs 2.092 GWh TOPCon. Same layout allows 1,290 kWp TOPCon and 2.249 GWh. Equal capital favors PERC over 1.897 GWh TOPCon. Delhi 960 kWp TOPCon produces 1.554 GWh vs 1.461 PERC, yet PERC leads on NPV ₹18.06m vs ₹16.35m. Generation and value vary with hourly demand, account isolation, clipping and costs. [Identical building across five climates](climate.json) includes weather-driven HVAC. No claim about local institutions.

At 70% usable, 80% additional packing, no extra clearance and 8.6 m²/kWp PERC layout allowance, the IITGN hostel needs ≥15,296 gross m² with the existing estimate and academic roofs ≥6,942 m². No survey. Existing footprint defaults to 8.6 m²/kWp. These are layout allowances, not module efficiencies. Assume the shared twin's isotropic transposition, SAPM mounting, seasonal soiling, linear PVWatts DC, 96.5% nominal inverter and clipping. Compare east, south and west. No rear gain without geometry. Missing verified module dimensions, efficiency, itemized BOS and local bids preclude manufacturer rankings. No unsupported HJT, poly or thin-film curves. Catalogue degradation is metadata only in repeated-year DCF.

### Accounting and limits

Shared plant/design radial star, 5 MVA transformer, 11 kV branches, 3 MVA per group, 0.95 lagging demand, no cross-account transfer. Loss and reverse-flow checks are screening only. PV allocation serves local load, then account peers, packs and losses. Battery charge can include grid energy. Per-hour AC tolerance 1e−6 kWh, annual AC 1e−4 and storage 1e−5. Thermal derating and ageing are synthetic, default RTE constant. Optional supplied temperature curves require field validation. Cycles and Arrhenius calendar fade estimate pack replacement at 20% fade. Repeated-year dispatch ignores capacity fade between replacements.

Shared design price uses 11 years, real 8% and 1% annual O&M. Python finance_v4.npv checks all 30 streams. Zero-export defaults. Separately allow 500 kW/account at ₹2/kWh illustratively. E exports 21.06 and 458.65 MWh and earns ₹42,130 and ₹917,291. E NPV without/with credits for that same cap is ₹55.173m/55.474m and ₹18.058m/23.841m. Confirm contract and settlement first.

### Verification and recovery

Use Python 3.12, requirements-test.txt, Node 24 and Playwright 1.56.1. From the repository root run

```sh
export PYTHONPATH="$PWD" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m scripts.geography47
python -m scripts.solar47
node scripts/study47.mjs
python -m scripts.verify47
node tests/campus47.test.mjs
python -m pytest tests -q
diff -qr --exclude EQUATIONS.md --exclude FINANCE.md docs frontend
```

See [workflow](../../.github/workflows/tests.yml) for API, Node, browser, mirror and container checks. At phase 14, Node study plus export trial took 10.8, 36.1 and 5.0 s respectively, cumulative sampled RSS up to 177 MiB. Initial shell 41,730 gzip bytes, one local import 3.92 s and 179 MiB. These are loaded workstation observations. Precomputed studies use static cached files. Unit PV caching and job retention remain as documented in ARCHITECTURE.md. Docker Desktop unavailable. See [test log](PROGRESS.md) for timing variability and final checks.

[Mobile](guide-375-0.jpg) · [Solar](guide-1366-4.jpg) · [Economics](guide-820-6.jpg) from phase 15, before navigation and cloud work.

The phase 16 review preceded the subsequent deployment request. Review diffs from e22a182, verify full CI, Docker and production revision pairing before separate release authorization. For local comparison use git worktree add --detach /tmp/geosmart-original e22a182 in a fresh path. Rollback after any future approved rollout requires restoring the previous known Pages commit and recorded Render image together and rechecking health and live endpoints. The Render commit remains unknown.
