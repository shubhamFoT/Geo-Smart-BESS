# Geo-Smart BESS V4.5 engineering report

Validated 28–29 December 2026 · local release candidate on `development/v4.5-performance-design` · based on `489d2e1`

[Recovery checkpoints](PROGRESS.md) · [Performance and methodology](performance.md) · [Scientific checks](science.md) · [Architecture](../../ARCHITECTURE.md) · [Deployment and rollback](../../RELEASE.md) · [Manifest](SHA256SUMS)

## Interface and workflow audit

The shared stylesheet uses the Twin's navy, amber, light canvas, card dimensions and control sizing. It supplies focus rings, reduced-motion handling, chart and table treatments and smaller heading sizes. The existing modules retain specialized controls and semantic error and financial colors. All routes were rendered with a dark OS preference. Browser-local campus and dashboard styles remain light. At narrow widths the sidebar becomes a keyboard-operable drawer. Wide numerical tables and network drawings scroll within their panels.

| Area | What changed or was verified |
|---|---|
| Overview | Five labeled demo links, user-initiated API check and lazy script loading with retry |
| Geo-Planner | Labeled controls, invalidation of saved and live outputs on draft edits, snapshot status, removal of slide-specific claims |
| Climate Intelligence | Static source, city selection, charts and shared typography |
| Digital Twin | Day, comparison and annual results, source indicators, abort and discard on edit |
| Grid and VPP | Source indicators, duplicate prevention and recovery after a busy response, expiry or restart |
| Financial Lab | Matched economics, charts, CSV, controls, recovery and stale-response checks |
| Campus annual study | Direct access to three examples, light workspace, managed cancellation, validation, CSV and private-meter isolation |
| Campus VPP | Light power map, keyboard-scrollable results, hourly playback, ten dispatch cases, feasibility, cost and design workflows. Account boundaries and evidence remain visible |
| Geo-Rating, Battery Passport, EV Energy Hub and Model Validation | Existing concept pages share the layout. No operational capability was added or claimed. The planner still has an EV charging site example |

## Demonstrations

Use the overview on a static HTTP server. The five files were generated from the V4.4 baseline on 28 December 2026. All sites use synthetic loads. Weather comes from the repository archives. The campus inputs include the translated public group inventories, PV yields and temperatures in `frontend/plant/data.json`. Private uploads are excluded. The stored numbers are simulations, with no hardware, metering or financial field validation.

| Case | Static path from site root | Content |
|---|---|---|
| IIT Gandhinagar | plant/?demo=iitgn | 11 January, Gandhinagar weather, one account |
| University of Delhi North Campus | plant/?demo=north | 11 January, Delhi weather, nine independent accounts |
| FoT pilot | plant/?demo=fot | 11 January, Delhi weather, single synthetic account |
| Residential Twin | plant/replay.html | 17 June, Jaipur, 510 kWh/month, 3 kWp, 5.12 kWh LFP, evening dispatch and annual system economics |
| Residential VPP | plant/replay.html?fleet | 17 June, Jaipur, 30,000 homes, 10,000 solar and storage homes, three dispatch traces and annual comparison |

All dates use 2025 IST. Hour and controller selection browse existing campus traces. The map distinguishes direct sharing, charging and discharging. A campus input edit hides the old study. Running again uses a local worker, including when the API is offline. The residential views have no editable model parameters. Their links open the live forms. Coverage is one trace day plus annual results per example. Static access requires the site files and HTTP. Offline after disconnecting the entire network is not guaranteed.

Regenerate with Python 3.12, pinned packages and Node 24 using `PYTHONPATH=. python scripts/build_demos.py`. Mirror generated files to docs/ and review any differences before updating a release. Run `sha256sum -c reports/v4_5/SHA256SUMS`. The two residential JSON files include the configuration and provenance. The three gzip files contain the site configuration and comparison object. A mismatched profile or failed gzip decoding falls back to a fresh browser calculation. Review the [scientific limitations](science.md) before interpreting any savings.

## Operations and limits

The [Render Free plan](https://render.com/docs/compute-plans) lists 0.1 CPU and 512 MB. [Free web service idle behavior](https://render.com/docs/free) includes spin-down after 15 idle minutes. Application optimization cannot eliminate wake-up. The actual deployed plan, image revision, current RAM usage and wake-up duration were not verified. No infrastructure was changed. The local container runtime was unavailable. The existing Docker CI smoke, deployed MIME and CORS checks and explicit approval remain promotion gates.

Docker uses one worker, OpenBLAS, MKL and NumExpr limits of one and an OpenMP ceiling of two. The predictor explicitly uses one thread. Keep the 64 KiB request limit, four-job cap, 32 subscriptions, 512,000-byte job result limit and five-minute terminal retention. Long-running jobs have real stage labels, queue wait and elapsed time. The native portion of work can finish after cancellation. Results and handles disappear on restart. Shared synthetic replay is bounded separately and does not cover private uploads, finance, jobs or hourly annual exports. See the [API](../../API.md).

## Screenshot index

Chromium captures show the inspected surfaces. Playback and layout checks also ran in Firefox and WebKit. Desktop, tablet and phone widths are 1,366, 820 and 375 CSS pixels. The tests cover keyboard focus, labels, route changes, playback and document overflow. They do not certify WCAG compliance, every assistive technology or every physical device.

| Workspace | Desktop | Tablet | Phone |
|---|---|---|---|
| bpcl | [1366](screenshots/bpcl-1366.jpg) | [820](screenshots/bpcl-820.jpg) | [375](screenshots/bpcl-375.jpg) |
| campus | [1366](screenshots/campus-1366.jpg) | [820](screenshots/campus-820.jpg) | [375](screenshots/campus-375.jpg) |
| climate | [1366](screenshots/climate-1366.jpg) | [820](screenshots/climate-820.jpg) | [375](screenshots/climate-375.jpg) |
| finance | [1366](screenshots/finance-1366.jpg) | [820](screenshots/finance-820.jpg) | [375](screenshots/finance-375.jpg) |
| fleet | [1366](screenshots/fleet-1366.jpg) | [820](screenshots/fleet-820.jpg) | [375](screenshots/fleet-375.jpg) |
| fot | [1366](screenshots/fot-1366.jpg) | [820](screenshots/fot-820.jpg) | [375](screenshots/fot-375.jpg) |
| home | [1366](screenshots/home-1366.jpg) | [820](screenshots/home-820.jpg) | [375](screenshots/home-375.jpg) |
| iitgn | [1366](screenshots/iitgn-1366.jpg) | [820](screenshots/iitgn-820.jpg) | [375](screenshots/iitgn-375.jpg) |
| north | [1366](screenshots/north-1366.jpg) | [820](screenshots/north-820.jpg) | [375](screenshots/north-375.jpg) |
| overview | [1366](screenshots/overview-1366.jpg) | [820](screenshots/overview-820.jpg) | [375](screenshots/overview-375.jpg) |
| passport | [1366](screenshots/passport-1366.jpg) | [820](screenshots/passport-820.jpg) | [375](screenshots/passport-375.jpg) |
| planner | [1366](screenshots/planner-1366.jpg) | [820](screenshots/planner-820.jpg) | [375](screenshots/planner-375.jpg) |
| rating | [1366](screenshots/rating-1366.jpg) | [820](screenshots/rating-820.jpg) | [375](screenshots/rating-375.jpg) |
| twin | [1366](screenshots/twin-1366.jpg) | [820](screenshots/twin-820.jpg) | [375](screenshots/twin-375.jpg) |
| validation | [1366](screenshots/validation-1366.jpg) | [820](screenshots/validation-820.jpg) | [375](screenshots/validation-375.jpg) |
| vpp | [1366](screenshots/vpp-1366.jpg) | [820](screenshots/vpp-820.jpg) | [375](screenshots/vpp-375.jpg) |
