# Claim audit • baseline 2724050

Classes 1 institution, 2 government/regulator, 3 peer-reviewed, 4 manufacturer, 5 historical reanalysis, 6 calculation, 7 simulation, 8 user input, 9 illustrative and 10 unsupported. A method citation does not transfer its authority to model parameters. Scope includes tracked source, mirrored pages, configs, local grid, model summaries, archives and private paper narrative. This is a targeted review, not certification of every historic sentence.

|Claim and locator|Class|Evidence and permitted interpretation|
|---|---|---|
|01_fetch_weather, data/weather, cities.json|5/10|11 archive points 2023–25. Provider model unspecified. No universal ERA5 or national spatial coverage claim.|
|campus_weather|5|Explicit ERA5 request, separate Gandhinagar 2025 file. Grid weather differs from rooftop measurements.|
|03_physics_twin.compute_hourly_pv_kw|3/6/9|pvlib isotropic transposition, SAPM and PVWatts. South orientation, gain, soiling and inverter sizing assumed.|
|hardware_catalog, stress_curve|9/10|RTE, DoD, resistance, thermal mass, thresholds and PCM offsets are design hypotheses. No matched SKU or class 4 test evidence.|
|estimate_pack_life|6/9|Mean-temperature Arrhenius scaling, regional multipliers, additive calendar and cycle fade to 20%, capped at 15 years. No chamber validation.|
|02_load_synth, campus.PRESET, plant/data|7/9|Connected ratings and timed attendance, outages and flexible fractions synthetic. PG residency percentage unknown.|
|Campus meter upload|8|User attests scope. Parsing checks cannot establish provenance or controllable circuits.|
|04_build_dataset, 05_train_surrogate, artifacts|7/6|Sector LightGBM quantiles fit simulated outcomes. Seed 42 city-stratified split. Held-out savings R² .9921/.9887, coverage .8517/.8455 home/industry. No campus or field inference. LOCO is separate.|
|tariffs_2026_11, discom_rules, finance_api|9|Dated scenarios, no entitlement or verified historical billing. Demand depends on assumed PF.|
|finance_utils, finance_v4, campus|6/9|Discounting and replacements depend on assumed prices, lifetime and horizon. Negative NPV remains admissible.|
|Campus CO₂|6/2 pending review|Imports × 0.727 kg/kWh historical average proxy. No marginal displacement credit.|
|CAMPUS.md, plant_catalogue|1/9|IITGN disclosures describe aggregate totals and PV. Directory membership cannot establish demand, electrical ownership or sharing. DU college PV requires site-specific records.|
|Legacy FoT and private pilot|10/7|Nine buildings including residences are a historical hypothetical. Exclude hostels from the proposed new building.|
|plant/engine, design, distribution|7/9|Synthetic accounts, transfer cap, radial impedances and transformer ratings. No surveyed circuit.|
|dispatch_milp, predictive, investigation|6/7|Short-horizon perfect information bound under its own constraints. Forecast scheduling cannot guarantee that result.|
|reports/v4_4, private peak narrative|7|IITGN B and D share the same peak and direct sharing. Legacy D has reverse flow in 155 hours and DU 2195 account-hours under independent AC replay. No demonstrated incremental peak benefit there.|
|reports/finance_*, step28, v4_1 through v4_5|6/7|Regression and workload evidence applies to those revisions. Hardware, partnerships, operational savings and optimal AC dispatch remain unsupported.|
