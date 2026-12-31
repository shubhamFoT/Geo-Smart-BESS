# Reproduce the evidence

Use Linux Python 3.12.3 with requirements-test.txt (includes requirements.txt) and Node 24.24.0. Run at the revision under review. The original artifacts/synthetic_grid.parquet is distributed with the repository for reproducible holdout scoring. Verify its recorded digest before use. Regenerating the grid is a separate experiment.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 PYTHONPATH=.
sha256sum -c reports/v4_6/SHA256SUMS
python scripts/evidence.py
python scripts/tariffs46.py
node scripts/institutions.mjs
node scripts/sensitivity46.mjs
python -m pytest -q tests
python -m scripts.verify_holdout
python -m scripts.campus_comparison /tmp/comp46
tr -d "\r" </tmp/comp46/annual.csv | cmp - reports/v4_6/annual.csv
python -m scripts.study_v42 > /tmp/study46.json
python -m scripts.verify_study /tmp/study46.json
node tests/plant.test.mjs
node tests/design.test.mjs
diff -qr frontend docs
```

Only EQUATIONS.md and FINANCE.md are docs-only. The annual table uses reports/v4_4/results.json and NIRF transcriptions. The stress table uses frontend/plant/data.json. Both studies are deterministic without sampling. The holdout uses split seed 42. The V4.2 scenarios and seeds are in scripts/study_v42.py and reports/v4_2/evidence.json.

Run historical generators only in a disposable copy. Compare scientific JSON with the original. Exclude performance.json timing.

```sh
root="$PWD"
work=$(mktemp -d)
git archive HEAD | tar -xf - -C "$work"
cd "$work"
node scripts/plant_study.mjs
python -m scripts.plant_ac
python -m scripts.check_controller_ac
python -m scripts.dispatch_milp
python -m scripts.check_investigation
for f in results.json ac.json investigation/independent-ac.json investigation/milp.json investigation/economics.json
do cmp "reports/v4_4/$f" "$root/reports/v4_4/$f"
done
```

Use an activated environment before changing directories. For UI checks serve uvicorn src.server:app on loopback port 8077 and run BROWSER=chromium node scripts/v45_browser.cjs and scripts/evidence_browser.cjs with Playwright 1.56.1. Repeat with firefox and webkit.

## V4.6 checks

Run the following with the pinned Python environment activated. The registry test needs the local training grid. The thermal comparison uses one, then sixty, trapezoidal steps. The browser runner requires Playwright browsers and their OS libraries.

```sh
node scripts/thermal46.mjs
node tests/report46.test.mjs
python -m scripts.test_twin_telemetry
python -m scripts.test_twin_api
python -m scripts.test_vpp
python -m scripts.test_finance_v4
for browser in chromium firefox webkit
do
  BROWSER=$browser node scripts/v45_browser.cjs
  BROWSER=$browser node scripts/evidence_browser.cjs
done
```

For static-only evidence checks, serve docs on a local port and set LAB_URL to the root URL including its trailing slash. For the matched startup sample, keep the same Linux virtual environment and use the script from the current checkout in both trees.

```sh
root="$PWD"
for rev in 2724050 3514ed6
do
  tree=$(mktemp -d)
  git archive "$rev" | tar -xf - -C "$tree"
  (cd "$tree" && PYTHONPATH=. python "$root/scripts/benchmark46.py")
done
```

The model, study and weather fingerprints are listed in reports/v4_6/SHA256SUMS. Never regenerate expected hashes as a substitute for checking the retained inputs first.

The independent timing gate can be repeated in each checkout using `python -m pytest -q tests/test_physics.py::test_2_cqr_ordering_fast_latency_and_twin_delta`. This runs the actual recommendation path with the original 150 ms scoring limit.
