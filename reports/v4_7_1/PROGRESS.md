# Product usability • local V4.7.1

Baseline 5279eb11cb2b1a2f10e2295d0cc2838173e26861 on origin/main, production Pages run 53196824471 and CI 53196826863 green. V4.7 through 32.17. Open items 32.18–20 are shared readiness, nonblocking access and recovery tests. No production operations for this release.

Resume with git switch development/v4.7.1-product-simplification, git status -sb and git log --oneline 5279eb1..HEAD. Work in docs and mirror runtime files to frontend. Local temporary staging copy /tmp/work471, test venv /tmp/env471, Chromium before snapshots via scripts/ux471.cjs before against a clean archive on :8177. Continue from first missing milestone in order. 1 shell, 2 campus, 3 geography, 4 engineering, 5 recovery and mobile, 6 integration. Preserve all historical study outputs.

### 1 • Simplify navigation and overview around the three campus studies

docs/js/dashboard-v4.js docs/css/workspace.css docs/index.html scripts/ux471.cjs and corresponding runtime mirrors. Chromium tested 375, 390, 768, 1024, 1440. All 13 routes retained including added documentation. Three normalized sparklines use installed A grid loads, 10 Jan. Baseline screenshots and visible control counts captured. Next build guided workflow.
