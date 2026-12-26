"""Rescore the existing local simulated holdout without rebuilding or fitting models."""
from hashlib import sha256
from importlib import import_module
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

train = import_module("src.05_train_surrogate")


def verify():
    bundle = joblib.load(train.MODEL_PATH)
    data = pd.read_parquet(train.DATA_PATH)
    report = json.loads(train.EVAL_PATH.read_text())
    print("Grid SHA256", sha256(train.DATA_PATH.read_bytes()).hexdigest())
    for sector, group in bundle["sectors"].items():
        rows = data.loc[data.sector == sector].reset_index(drop=True)
        _, pool = train_test_split(np.arange(len(rows)), test_size=.30, random_state=42, stratify=rows.city)
        _, test = train_test_split(pool, test_size=.50, random_state=42, stratify=rows.city.iloc[pool])
        features = train.encode_features(rows.iloc[test])
        actual = rows.annual_saving_inr.iloc[test].to_numpy()
        low, mid, high = (group["models"][f"annual_saving_p{q}"].predict(features, num_threads=2)
                          for q in (10, 50, 90))
        margin = group["cqr_q_hat"]
        covered = (actual >= np.minimum(mid, low-margin)) & (actual <= np.maximum(mid, high+margin))
        values = dict(r2_p50=round(float(1-((actual-mid)**2).sum()/((actual-actual.mean())**2).sum()), 4),
                      mae_p50_inr=round(float(abs(actual-mid).mean()), 1),
                      cqr_p10_p90_coverage=round(float(covered.mean()), 4))
        print(sector, len(test), values)
        expected = report["sectors"][sector]
        if len(test) != expected["n_test"] or any(
                expected["metrics"]["annual_saving_inr"][k] != v for k, v in values.items()):
            raise ValueError("Holdout mismatch. Verify training rows, their order and model provenance.")


if __name__ == "__main__":
    verify()
