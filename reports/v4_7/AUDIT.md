# Recovery audit • 1 January 2027

Main e22a1825604f179dcc2e0d432e46064c3e9080b0, V4.6 research merge. GitHub Pages latest build matched, runs 53006380286 and 53006381932 succeeded. Render health timed out at 20 s, /version returned API 4.5.0, sector-cqr-v3-pan-india, dynamic-hourly-lumped, no revision. No failed head workflow to repair. Unrelated untracked file and ignored submission directories excluded.

## Ownership and boundaries

- src/01–07, configs/cities, climate zones, hardware catalog, stress curve, tariff and DISCOM JSON, weather parquet and artifacts own geography, synthetic demand, site twin, training, CQR ranking and holdout. Climate JS uses frozen summaries. Geo-Planner scores residential and industrial designs then replays. Policy-zone estimates are separate indicative rules.
- twin_api, simulation_cache and finance_physics share unit PV and thermal inputs. finance_api, finance_v4, boundary, sensitivity and break_even own discounted site studies. vpp_engine, services, finance, distribution, predictive, multi_dispatch/studies, uncertainty and grid_limits cover fleets, LP and AC. server, workload, HTTP limits and jobs manage requests. See ARCHITECTURE.md, API.md and docs/EQUATIONS.md.
- Dashboard shell loads climate, twin, vpp, finance, studies-v41, multi-v42, campus and evidence JS. Legacy src/campus and plant/engine use different sharing losses. plant_data exports 2025 twin PV. plant/design owns revised radial AC, monthly account peaks, storage aging and causal dispatch. Use only one loss model per comparison. Preserve pilot, worker, replay, report and historical data. Compare only matched weather, units, boundaries, controller, terminal energy and discount assumptions. No equivalence claimed for different scopes.
- Reviewed V4.2.1 evidence, CAMPUS reproduction contract, V4.4 investigation, V4.5 science, V4.6 comparison, registry, tariff extracts and release notes. Historical hashes and annual JS reconstruction are recovery gates. Historical annual CSV 'fot' has legacy scope.

## Findings to address

A/B Existing grid sharing and prior microgrid work belong in the baseline and evidence. C 120→1020 hostel plus 300 academic is speculative, 85 versus 531.2 kW cannot explain 722.1 without expansion. D use term weekday with weekend contrast. E/F preserve negative marginal storage (~−7.554/−2.768 million INR) and zero central peak benefit. G isolate 20× idle product with matched replays. H AY 15,964,751 vs calendar 11,708,366 kWh lacks matched perimeter. I 2 million vs 100,000 controls are unsupported scenarios. J separate roadmap and link validation to evidence.
