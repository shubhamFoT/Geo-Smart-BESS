# Product usability • local V4.7.1

Baseline 5279eb11cb2b1a2f10e2295d0cc2838173e26861 on origin/main, production Pages run 53196824471 and CI 53196826863 green. V4.7 through 32.17. Open items 32.18–20 are shared readiness, nonblocking access and recovery tests. No production operations for this release.

Resume with git switch development/v4.7.1-product-simplification, git status -sb and git log --oneline 5279eb1..HEAD. Work in docs and mirror runtime files to frontend. Local temporary staging copy /tmp/work471, test venv /tmp/env471, Chromium before snapshots via scripts/ux471.cjs before against a clean archive on :8177. Continue from first missing milestone in order. 1 shell, 2 campus, 3 geography, 4 engineering, 5 recovery and mobile, 6 integration. Preserve all historical study outputs.

### 1 • Simplify navigation and overview around the three campus studies

docs/js/dashboard-v4.js docs/css/workspace.css docs/index.html scripts/ux471.cjs and corresponding runtime mirrors. Chromium tested 375, 390, 768, 1024, 1440. All 13 routes retained including added documentation. Three normalized sparklines use installed A grid loads, 10 Jan. Baseline screenshots and visible control counts captured. Next build guided workflow.

### 2 • Compare matched campus strategies in three stages

docs/plant/simple471.mjs docs/plant/strategy471.mjs docs/plant/worker471.mjs docs/plant/plan471-iitgn.json docs/plant/plan471-north.json docs/plant/plan471-building.json docs/js/campus.js docs/js/dashboard-v4.js docs/css/workspace.css scripts/strategy471.mjs scripts/ux471.cjs tests/product471.test.mjs and corresponding runtime mirrors. From 71f26da. Four product checks and 11 campus checks passed, Chromium desktop and mobile journey completed. Annual plans add six TOPCon comparisons per site using the existing model. No full rerun of archived scenarios. Next shared climate.

### 3 • Share climate and catalogue context across campus and site planning

docs/plant/climate471.mjs docs/plant/simple471.mjs docs/index.html docs/js/climate-v4.js docs/js/dashboard-v4.js docs/css/workspace.css and corresponding runtime mirrors. From a5c0175. Chromium selected Delhi, followed the Climate link and verified identical annual horizontal irradiation of 1,753 kWh/m² in the planner and DU profile. Only Gandhinagar is explicitly ERA5. Other sites use city proxies. Next engineering isolation.

### 4 • Open advanced engineering and historical live studies on demand

docs/js/campus.js docs/js/dashboard-v4.js docs/plant/simple471.mjs docs/plant/guide47.mjs scripts/guide47_browser.cjs scripts/campus_browser.cjs scripts/v45_browser.cjs and corresponding runtime mirrors. From e0208ac. Existing numeric links open the eight-step audit, /live opens the historical API tool. Existing tests follow the new entry points and keep their assertions. Chromium guide and navigation passed including isolated private uploads and finance fault. Next shared readiness, mobile and route tests.

### 5 • Share bounded cloud readiness and protect mobile and restored sessions

docs/js/cloud471.js docs/js/dashboard-v4.js docs/index.html docs/css/workspace.css docs/js/campus.js docs/js/finance-v4.js docs/js/twin-v4.js docs/js/studies-v41.js docs/js/vpp-v4.js docs/plant/simple471.mjs docs/plant/strategy471.mjs scripts/product471_browser.cjs scripts/ux471.cjs tests/cloud471.test.mjs .github/workflows/tests.yml and corresponding runtime mirrors. From 90a57c3. Seven controlled readiness tests cover 0/30/60/120 s, shared checks, abort, bounded outages and disconnect/recovery. Product journey passed Chromium, Firefox and WebKit at 375/390/768/1024/1440, simulated outage and recovery with unchanged strategy, 390 px worker replay and reset on refresh. Python full suite 194 passed. Next finish integration and documentation, no remote actions.

### 6 • Restore live submission after configuration and document browser and scientific checks

docs/js/campus.js scripts/v45_browser.cjs reports/v4_7_1/README.md and corresponding runtime mirrors. From 753c3a2. Regenerated after.json and the final screenshots using the fixed live form. The settings cancellation handler blocked submission and is now cleared on success. Live study tests passed in all engines after using a fresh test process for the retained jobs limit. No limits changed. All six milestones locally complete. Python 194 passed with two dependency warnings, JavaScript 36 passed, Twin, VPP, finance, historical checks, API contract and runtime sync passed. All ten browser suites passed across Chromium, Firefox and WebKit plus 27 Chromium finance checks. Product journey passed all 15 combinations, workspace layout passed seven widths per engine.

Recovery from a fresh shell in the repository

```bash
git switch development/v4.7.1-product-simplification
git status -sb
git log --oneline 5279eb1..HEAD
git diff --check 5279eb1 HEAD
diff -qr --exclude EQUATIONS.md --exclude FINANCE.md docs frontend
```

Milestones 1–5 are 71f26da, a5c0175, e0208ac, 90a57c3 and 753c3a2. Resolve milestone 6 with `git log -1 --oneline --grep='4.7.1/6'`. See [local review](README.md) for measured UX, 12 screenshots, model limitations, commands and browser setup. No temporary directory is required for recovery. Docker unavailable locally. Remaining release checks include the CI container test, human accessibility review and facilities verification before investment. Production latency unmeasured. Stop at local candidate pending approval. No push, merge, deployment or release tag.
