# V4.5 scientific regression record

The complete Python suite passed on 29 December 2026 at application commit 0845f48. All 192 tests passed in 133.80 seconds with Python 3.12.3, OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=2. This includes the original 150 ms planner scoring test and four V4.5 tests covering Twin replay, VPP replay, equivalent booster predictions and private meter job identities. In earlier concurrent runs that timing check measured 567 ms and 241 ms. Its threshold and timing boundary were retained. These measurements describe local workloads.

## Historical comparisons completed on 28 December

| Reference | Verification | Result |
|---|---|---|
| V4.2.1 | Fresh study_v42 output compared by verify_study | All scientific sections, input settings and weather fingerprints matched the archived evidence. The verifier excludes execution timing, RSS and source-tree identity |
| V4.3.1 | campus_comparison across three profiles, three scales and four cases | All 36 annual rows matched the retained historical CSV byte for byte |
| V4.4 | plant_study, dispatch_milp, check_investigation, plant_ac and check_controller_ac, run against temporary report copies | Campus scenario results, short-horizon MILP outputs, economics, central AC and independent controller AC records matched the historical JSON byte for byte |
| Model holdout | Rescored the retained synthetic grid using the original partition | Residential R² 0.9921 on 472 examples, industry R² 0.9887 on 369. P10–P90 coverage was 85.17% and 84.55% respectively |

The independent AC replay reproduced the original D controller's reverse flow in 155 IIT Gandhinagar hours and 2,195 DU North account-hours. Keep that warning in demonstrations of the legacy controller. The revised design lab evaluates a separate physical-loss and account-settlement model. Financial outputs depend on assumed tariffs, discounting, capex, replacements and network permissions. The perfect-information MILP is a benchmark. Causal dispatch uses only its available forecast history. These comparisons validate software reproduction. Hardware performance, actual campus consumption, field network limits and realized investment returns require site evidence.

## Engineering and browser evidence

- The standalone telemetry, Twin API, VPP and finance suites passed. Telemetry checks include SOC bounds, simultaneous charge/discharge exclusion, battery and site energy conservation, and cold lockout consistency. VPP passed 52 checks and lifetime finance passed 36.
- Node passed seven plant and six design tests. The older dashboard, V4.1, V4.2, release, legacy campus and plant browser workflows completed in the previous session. The finance browser suite passed all 27 checks.
- The V4.5 browser suite exercised all eleven routes and the five saved demonstrations in Chromium, Firefox and WebKit at 1,366, 820 and 375 CSS pixels. During playback the harness blocked all requests outside static plant and CSS files. It checked playback, draft changes, mode selection and horizontal overflow. Visual review covered the 48 retained captures.
- A local HTTP smoke run exercised 23 API routes. Admission, expiry, cancellation, sharing and job capacity are covered by the Python suite and the separate load probe. A six-client burst completed four distinct jobs and returned two queue-full responses.
- The recovery session independently reproduced the benchmark table from the two raw streams, verified all manifest entries and checked the frontend and Pages mirror. Model files, weather, configurations and archived V4.2/V4.4 reports match the V4.4 baseline in Git.

## Reproduction

Use the pinned requirements and launch pytest with PYTHONPATH=. from the repository root. For the numerical study use python -m scripts.study_v42 followed by python -m scripts.verify_study on its JSON output. Run the V4.4 generators from a temporary copy of the reports tree so they write outside historical records. The browser matrix and non-root Docker smoke are defined in the existing GitHub Actions workflow. Local Docker execution and hosted rollout checks remain open.

[Historical campus record](../v4_4/README.md) · [V4.4 controller investigation](../v4_4/investigation/README.md) · [V4.2 evidence](../v4_2/evidence.json) · [Local performance measurements](performance.md)

The 29 December preset regression also passed in all three browser engines after restoring complete assumptions when switching saved planner examples. It exercised the normal UI with the metrics and recommendation endpoints blocked. The test also retained its existing live busy-retry and keyboard-navigation assertions.
