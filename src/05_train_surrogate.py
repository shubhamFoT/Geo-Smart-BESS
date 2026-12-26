"""
Module 05 (v2): Sector-Specific LightGBM Surrogates + Conformalized Quantile Regression (CQR)
Separates Residential and Industrial scales and calibrates P10-P90 to ~80% empirical coverage.
"""
import json
import time
from pathlib import Path
import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "artifacts" / "synthetic_grid.parquet"
MODEL_PATH = ROOT / "artifacts" / "surrogate_bundle.joblib"
EVAL_PATH = ROOT / "artifacts" / "eval_report.json"

CAT_COLS = ["city", "archetype", "panel", "battery", "policy"]
NUM_COLS = [
    "monthly_kwh",
    "contract_kva",
    "pv_kwp",
    "batt_kwh",
    "has_ev",
    "ev_daily_kwh",
    "dispatch_start_hr",
    "include_dispatch_pay",
    "include_backup_credit",
    "subsidy_pct",
    "critical_pct",
]
FEATURE_COLS = CAT_COLS + NUM_COLS

CATEGORY_MAPS = {
    "city": ["jaipur", "leh", "kochi", "pune", "delhi", "guwahati", "chennai", "patna", "bhopal", "mumbai", "dehradun"],
    "archetype": ["home_a", "home_b", "ci_cold_storage", "ci_1shift", "ci_2shift", "ci_continuous", "ci_bpcl_ev_hub", "ci_commercial_it"],
    "panel": ["mono_perc", "topcon_bifacial"],
    "battery": ["nmc_generic", "lfp_tropic_max", "climate_flex_ip65", "climate_flex_naion"],
    "policy": ["net_metering", "tod_only", "net_billing", "ci_tod_kva"],
}


def encode_features(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for col in CAT_COLS:
        mapping = {v: i for i, v in enumerate(CATEGORY_MAPS[col])}
        out[col] = df[col].map(mapping).fillna(-1).astype(int)
    for col in NUM_COLS:
        out[col] = df[col].astype(float)
    return out


def fit_lgbm(X_tr, y_tr, objective: str = "regression", alpha: float = 0.5):
    params = dict(
        n_estimators=500,
        learning_rate=0.05,
        num_leaves=31,
        min_child_samples=15,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=-1,
        verbose=-1,
    )
    if objective == "quantile":
        model = lgb.LGBMRegressor(objective="quantile", alpha=alpha, **params)
    else:
        model = lgb.LGBMRegressor(objective="regression", **params)
    model.fit(X_tr, y_tr, categorical_feature=CAT_COLS)
    return model


def train_sector(sdf: pd.DataFrame, sector_name: str) -> tuple[dict, dict, float]:
    sdf = sdf.reset_index(drop=True)
    X = encode_features(sdf)

    # 70% train / 15% calibration (for CQR) / 15% holdout test
    idx_all = np.arange(len(sdf))
    idx_tr, idx_tmp = train_test_split(idx_all, test_size=0.30, random_state=42, stratify=sdf["city"])
    idx_cal, idx_te = train_test_split(idx_tmp, test_size=0.50, random_state=42, stratify=sdf["city"].iloc[idx_tmp])

    X_tr, X_cal, X_te = X.iloc[idx_tr], X.iloc[idx_cal], X.iloc[idx_te]
    models = {}
    metrics = {}

    # 1. Quantile models + Split CQR calibration (target 80% coverage for P10-P90)
    for label, alpha in [("p10", 0.10), ("p50", 0.50), ("p90", 0.90)]:
        models[f"annual_saving_{label}"] = fit_lgbm(
            X_tr, sdf["annual_saving_inr"].iloc[idx_tr], objective="quantile", alpha=alpha
        )

    y_cal = sdf["annual_saving_inr"].iloc[idx_cal].to_numpy()
    p10_cal = models["annual_saving_p10"].predict(X_cal)
    p90_cal = models["annual_saving_p90"].predict(X_cal)
    scores = np.maximum(p10_cal - y_cal, y_cal - p90_cal)
    n_cal = len(scores)
    q_level = min(1.0, np.ceil((n_cal + 1) * 0.80) / n_cal)
    q_hat = float(np.quantile(scores, q_level, method="higher"))

    y_te = sdf["annual_saving_inr"].iloc[idx_te].to_numpy()
    p50_te = models["annual_saving_p50"].predict(X_te)
    raw_p10 = models["annual_saving_p10"].predict(X_te)
    raw_p90 = models["annual_saving_p90"].predict(X_te)
    cal_p10 = np.minimum(p50_te, raw_p10 - q_hat)
    cal_p90 = np.maximum(p50_te, raw_p90 + q_hat)

    metrics["annual_saving_inr"] = {
        "r2_p50": round(float(r2_score(y_te, p50_te)), 4),
        "mae_p50_inr": round(float(mean_absolute_error(y_te, p50_te)), 1),
        "raw_p10_p90_coverage": round(float(np.mean((y_te >= raw_p10) & (y_te <= raw_p90))), 4),
        "cqr_p10_p90_coverage": round(float(np.mean((y_te >= cal_p10) & (y_te <= cal_p90))), 4),
        "cqr_q_hat_inr": round(q_hat, 1),
        "target_coverage": 0.80,
    }

    # 2. Point surrogates for 11-yr profit, seasonal savings, battery life & thermal stress
    for target in [
        "net_profit_11yr_inr",
        "summer_saving_inr",
        "monsoon_saving_inr",
        "winter_saving_inr",
        "est_batt_life_yr",
        "derate_hours",
        "peak_pack_temp_c",
    ]:
        m = fit_lgbm(X_tr, sdf[target].iloc[idx_tr], objective="regression")
        models[target] = m
        pred = m.predict(X_te)
        yt = sdf[target].iloc[idx_te].to_numpy()
        metrics[target] = {
            "r2": round(float(r2_score(yt, pred)), 4),
            "mae": round(float(mean_absolute_error(yt, pred)), 2),
        }

    # Latency benchmark on 24 candidate designs
    sample_grid = X_te.iloc[:24]
    t0 = time.perf_counter()
    for _ in range(20):
        _ = models["annual_saving_p50"].predict(sample_grid)
        _ = models["net_profit_11yr_inr"].predict(sample_grid)
    grid_ms = (time.perf_counter() - t0) / 20.0 * 1000.0

    sector_bundle = {"models": models, "cqr_q_hat": q_hat}
    sector_report = {
        "n_train": int(len(idx_tr)),
        "n_cal": int(len(idx_cal)),
        "n_test": int(len(idx_te)),
        "score_24_designs_ms": round(grid_ms, 2),
        "metrics": metrics,
    }
    return sector_bundle, sector_report, grid_ms


def main():
    df = pd.read_parquet(DATA_PATH)
    sectors_bundle = {}
    sectors_report = {}

    for sec in ["residential", "industry"]:
        print(f"[train] Fitting sector={sec} LightGBM + CQR surrogate...")
        sb, sr, _ = train_sector(df[df["sector"] == sec], sec)
        sectors_bundle[sec] = sb
        sectors_report[sec] = sr

    eval_report = {
        "version": "sector-cqr-v3-pan-india",
        "weather_years": [2023, 2024, 2025],
        "cities": CATEGORY_MAPS["city"],
        "sectors": sectors_report,
        "disclaimer": "Physics-informed digital twin with sector-specific LightGBM + Split CQR quantile surrogates trained on archived weather and synthetic loads; L1 bench validation pending.",
    }

    joblib.dump(
        {"mode": "sector_cqr", "sectors": sectors_bundle, "category_maps": CATEGORY_MAPS, "feature_cols": FEATURE_COLS},
        MODEL_PATH,
    )
    EVAL_PATH.write_text(json.dumps(eval_report, indent=2))
    print(json.dumps(eval_report, indent=2))
    print(f"\n[saved] {MODEL_PATH}")


if __name__ == "__main__":
    main()
