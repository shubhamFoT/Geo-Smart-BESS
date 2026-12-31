# V4.5 · Local release candidate

This is a local branch from V4.4 commit `489d2e1`. The running production revision has not been established. See [evidence and limitations](reports/v4_5/README.md). Promotion requires explicit approval.

## Deployment checklist

1. Record the currently deployed Pages commit, Render image and commit, environment, plan, worker count and API responses from /version and /finance/config. Preserve the matched builds for rollback. Announce the loss of in-memory jobs on restart.
2. On a clean checkout run the GitHub Actions matrix, including the non-root Docker smoke test. Verify both mirrors and `sha256sum -c reports/v4_5/SHA256SUMS`. Review the public file list. The Docker allowlist and Pages source must exclude private submissions, logs, meter files and generated local grids.
3. After approval, use the existing Render Docker service with one process, the assigned PORT and /health. Check startup and first prediction separately, track service CPU and memory, inspect logs without job URLs, and verify busy/retry, cancellation, fresh and cached responses. No periodic keep-alive.
4. Publish only docs/ to the existing GitHub Pages site. Verify JS module MIME, static JSON, gzip handling, relative links, asset versions and CORS from Pages. Run the five demos with the Render origin blocked. Restore API access and repeat live checks. Verify scientific and financial smoke outputs against the reviewed local reference.
5. Stop rollout on mismatched results, privacy failures, sustained memory pressure, expired jobs during normal operation or broken playback. Free instances can sleep. A health response alone does not verify model loading or queue capacity.

## Rollback

Restore the recorded prior Render image and Pages build together, including their environment and asset URLs. Use the recorded production revision even if it differs from the development baseline. Confirm both identities, reload from a clean browser and check the planner, Twin, fleet, finance and available campus flows. Clear obsolete browser assets, verify CORS and invite users to resubmit lost jobs. There is no schema migration. Preserve the historical records and local branch.

---

# V4.4.0 • Local release candidate

Campus Intelligence adds a worker-based [campus command centre](reports/v4_4/README.md) at /plant/. The earlier campus module remains available. New features include editable account clusters, private building meters, direct and stored PV routing, controller comparisons, annual finance, implementation plans and the public institution directory. No public release has been made.

Promotion gates include code review, hosted tests, the non-root Docker readiness check, API /version, Pages worker MIME and cache checks, and explicit authorization. Keep the private submission out of every deployment. The [design lab](reports/v4_4/investigation/README.md) screens bounded candidates with AC slack settlement. Proxy playback retains its historical reverse-flow warning. The central revised AC cases respect scheduled export bounds in hourly simulation. This is planning software only.

For rollback after an authorized release, restore both API and static artifacts built from 6eb342b, invalidate cached dashboard assets and verify /version returns 4.3.1. Recheck the legacy campus job and mirror. Warn operators that in-memory jobs are lost on restart. No schema or database migration. Preserve branch history and the V4.2.1 and V4.3.1 records.

---

# V4.2.1 · Step 28 release review

**Scope** — Stabilize the research prototype following Step 27.19. No Step 28 specification surfaced in the tracked roadmap, reports or Git history. Geo-Rating, Battery Passport, EV Energy Hub and the separate validation workspace remain concepts. The release adds no tariff product, hosting service or live control path.

## Changes affecting users

* The planner loads weather and PV on demand. A first visit to a new city can take longer. Prediction uses two threads per request. Hardware rationales and weather labels now distinguish scenario assumptions from measurements.
* Small-roof policy screening rounds down at the nominal roof limit. The screen respects configured minimum array sizes for state incentives and rounds draft storage requirements up to whole modules. Verify actual panel fit and eligibility independently.
* Unknown JSON fields now fail validation. The API rejects requests over 64 KiB and returns bounded validation messages. Job responses opt out of caching. The container omits access logs to reduce exposure of job handles.
* Both dashboards provide keyboard-accessible mobile navigation, visible focus, clearer simulation status and recovery. Changing fleet inputs invalidates the prior simulation and CSV.
* The training generator handles remainder samples consistently across CPU counts. Existing model weights, tariffs, dispatch preferences and scientific acceptance thresholds are unchanged. Updated CI checks the dashboard mirror, browser behavior and Docker startup.

[API and compatibility](API.md) · [Architecture](ARCHITECTURE.md) · [Evidence and limitations](reports/step28/README.md)

## Approval and deployment

1. Review the development diff from `a69d278`. Record the approved SHA, running Render revision, Pages source, environment, last known-good image/deploy and current asset hashes. Confirm the actual Render branch and auto-deploy setting in the hosting dashboard. Treat a main-branch update as a possible production deployment. Obtain explicit approval before merge or deployment.
2. Require green CI including the Linux Docker build, container smoke and browser matrix on the reviewed revision. Verify the served bundle and city weather files in a disposable local container. Keep one Uvicorn worker, the existing Render service, dynamic PORT and Pages path. No database changes or paid resources are required.
3. Notify users of possible job loss before a restart. Once authorized, merge the reviewed revision. If staged separately, release the API first and Pages second. Verify the Pages build and Render health, API version, runtime SHA and frontend hashes. The updated dashboard tolerates the existing 503 response without an exposed retry header.
4. From a checkout of the deployed commit run the [local smoke baseline](reports/step28/README.md#reproduce), then `python scripts/finance_smoke.py /tmp/gs-reference.json --live`. Run the three live browser scripts sequentially with `LAB_URL=https://shubhamfot.github.io/Geo-Smart-BESS/`. Do not run synthetic load against production. Check negative economics, AC evidence, job completion, keyboard navigation and CSV. Record deploy IDs, timings, revisions and any errors.

## Rollback

Stop promotion for persistent failures, revision mismatch, missing assets, numerical drift, stale results or resource exhaustion. Restore the recorded working Render deployment and Pages revision. If deployments follow main, use a reviewed revert PR for the release changes and allow both hosts to rebuild. Avoid rewriting history. Preserve matching code, configs, data and model artifacts. Verify health, deployed SHA, smoke comparisons and sequential browser checks again against the restored revision. Clients must resubmit lost jobs. A rollback cannot recover process-local handles, caches or unfinished work.

## V4.6 research branch

Local development only. Follow [V4.6 acceptance and rollback](reports/v4_6/README.md). Keep V4.5.0 available. No archive DOI assigned.
