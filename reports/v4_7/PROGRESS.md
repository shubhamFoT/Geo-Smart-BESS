# V4.7 subsequent research • navigation release checkpoint

Base e22a1825604f179dcc2e0d432e46064c3e9080b0. Recover with git switch development/v4.7-campus-energy-intelligence, git status -sb and git log -5 --oneline. Resume at first missing phase. Never stage submissions or unrelated files. Deployment authorized subsequently for the phase 17 checkpoint only.

Plan in order • schema, geography, solar, roofs, tasks, matched recovery, chemistry, settlement, A–I, finance, provenance, UI, cases, exports, validation, report, routes, connection, nonblocking work, regression.

Baseline • green remote CI and Pages. sha256sum -c reports/v4_{5,6}/SHA256SUMS clean. Node plant/design/report46 passed 7+6+1. Python log /tmp/base47.
32.1 • Define a versioned campus adapter around the shared node and account schema. Legacy private meters remain in memory. Full regressions running in isolated checkout.
32.2 • Cache monthly weather and integrity metadata for twelve archive points. Generator passed all 8760-hour checks. City proxies differ from campus coordinates. Isolated API test passed outside sandbox.
32.3 • Generate six climate PV curves per location with shared SAPM and PVWatts. Six south PERC profiles exactly match prior twin. No rear gain. V4.4 plant replay matched byte for byte.
32.4 • Check per-group roof occupancy and equal comparison constraints. Node campus47 passed.
32.5 • Schedule bounded teaching loads without changing service. Node campus47 passed.
32.6 • Reproduce matched idle recovery and isolate private numeric overrides. Node campus47 passed. Original 11.20/225.05, matched low 11.20/11.25 and high 223.95/225.05 MWh.
32.7 • Adapt catalogue reserve, thermal offset and optional measured efficiency curves. Node campus47 passed. Constant catalogue RTE by default. No field curves.
32.8 • Separate hourly PV accounting from monthly account credit sensitivities. Node campus47 passed. V4.2 scientific sections and weather matched. No policy eligibility inferred.
32.9 • Match A–I AC studies and isolate controller effect with distributed J. Node campus47 passed. 194 baseline pytest passed in /tmp/ref47 outside sandbox. 36 CSV rows matched after LF normalization.
32.10 • Reconcile incremental discounted economics and average import emissions. Node campus47 passed. Run python -m scripts.verify47 after phase 13 generates demos.
32.11 • Document prior work, weather provenance and limits of institutional evidence. Checked registry syntax and four IITGN primary sources.
32.12 • Guide eight campus decisions and keep annual studies in a local worker. Node campus47 passed. Syntax checked. Demo assets next. Browser review pending.

Recovery index through phase 12

- 6d5b9d1 Record V4.7 recovery baseline and trace historical calculation boundaries
- 9b7d72d 32.1 Define a versioned campus adapter around the shared node and account schema
- 2041c3b 32.2 Cache monthly weather and integrity metadata for twelve archive points
- c8f0f6f 32.3 Generate six climate PV curves per location with shared SAPM and PVWatts
- a2eccb7 32.4 Check per-group roof occupancy and equal comparison constraints
- 2730a37 32.5 Schedule bounded teaching loads without changing service
- 2174fb1 32.6 Reproduce matched idle recovery and isolate private numeric overrides
- 3c95a6e 32.7 Adapt catalogue reserve, thermal offset and optional measured efficiency curves
- 7473de1 32.8 Separate hourly PV accounting from monthly account credit sensitivities
- f0e84d7 32.9 Match A–I AC studies and isolate controller effect with distributed J
- e455f20 32.10 Reconcile incremental discounted economics and average import emissions
- 57df517 32.11 Document prior work, weather provenance and limits of institutional evidence
- 4796b8d 32.12 Guide eight campus decisions and keep annual studies in a local worker
32.13 • Publish local weekday, seasonal and climate-only research fixtures. Node campus47 passed. Regenerate using node scripts/study47.mjs then python -m scripts.verify47. E to H −5.189m and −2.320m INR, both zero peak reduction. No pack in pilot.
32.14 • Export scoped research reports and document the private pilot boundary. Node campus47 passed. Private plan reports/v4_7/private/PILOT.md is ignored. No submitted material touched.
32.15 • Gate browser-local planning, redaction, financial and AC identities in CI. Guide passed Chromium, Firefox, WebKit × 1366/820/375. Integration 193/194, 162.2ms vs 150 scoring under load, unchanged isolated test passed. Standalone telemetry, Twin API, VPP 52, finance 36 and all four Node suites passed. Docker Desktop missing. Remaining browser and AC replays in flight. See README.
32.16 • Record V4.7 decision report and separate rehearsal guide. See README for results, prior evidence, limitations and rollback. Next 17 routes, 18 shared readiness, 19 nonblocking integration, 20 controlled tests.

Integration follow-up • /tmp/ac47 matched V4.4 MILP, investment deltas, plant AC, all 38 independent controller records and V4.6 sensitivity. Chromium/Firefox historical campus, plant, V45 and evidence passed. WebKit needed a temporary browser wrapper to load libxslt and GStreamer (PLAYWRIGHT_BROWSERS_PATH=/tmp/wk47). Campus, plant, V45 passed. Fixed async dialog Escape teardown and reran evidence successfully on both WebKit widths. /tmp/env47 is the pinned Linux environment. Use NODE_PATH=$HOME/between-us/node_modules if still available. Docker Desktop symlink broken.
- eca94ab 32.13 Publish local weekday, seasonal and climate-only research fixtures
- 73e474a 32.14 Export scoped research reports and document the private pilot boundary
- 6ce8dfe 32.15 Gate browser-local planning, redaction, financial and AC identities in CI
- 8ffe0cc 32.16 Record V4.7 decision report and separate rehearsal guide

32.17 • Use native workspace hashes for back, forward and refresh. Campus study section and site in URL, only public catalogue IDs and orientation retained in session storage. Recalculate after preference changes. No meters, equipment schedules, site-specific quantities or results stored. Legacy demo query preserved. Navigation regression passed on Chromium, Firefox, WebKit with finance service fault injected. WebKit stalled after history traversal using pushState. Replaced with native hash navigation. Fixed dialogue dismissal on Escape. CI includes the new suites.

User subsequently requested deployment through this milestone. Release path is GitHub main /docs. Record deployment IDs externally after build. Resume only on request at 32.18 shared bounded health/readiness, 32.19 pending request handling and 32.20 delay/failure matrix. No cloud-manager behavior is claimed by this checkpoint. Release SHA via git log --oneline --grep='32.17 Restore'. Historical source and private pilot stay separate.
