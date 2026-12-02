"""Leave-one-city-out generalisation test across all 11 Indian climate zones.
Run: python src/07_loco_eval.py   -> artifacts/loco_report.json"""
import json
from importlib.machinery import SourceFileLoader
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import r2_score, mean_absolute_error

ROOT = Path(__file__).resolve().parents[1]
tr = SourceFileLoader("train_mod", str(ROOT / "src" / "05_train_surrogate.py")).load_module()
df = pd.read_parquet(ROOT / "artifacts" / "synthetic_grid.parquet")
out = {}
for sector in ("residential", "industry"):
    d = df[df["sector"] == sector].reset_index(drop=True)
    rows = []
    for city in sorted(d["city"].unique()):
        trn, tst = d[d["city"] != city], d[d["city"] == city]
        m = tr.fit_lgbm(tr.encode_features(trn), trn["annual_saving_inr"])
        p = m.predict(tr.encode_features(tst))
        rows.append(dict(
            city=city,
            n=int(len(tst)),
            r2=float(r2_score(tst["annual_saving_inr"], p)),
            mae=float(mean_absolute_error(tst["annual_saving_inr"], p)),
        ))
    out[sector] = dict(
        folds=rows,
        mean_r2=float(np.mean([r["r2"] for r in rows])),
        min_r2=float(np.min([r["r2"] for r in rows])),
    )
    print(f"{sector}: 11-city LOCO annual-saving R2: mean {out[sector]['mean_r2']:.3f}, worst city {out[sector]['min_r2']:.3f}")
(ROOT / "artifacts" / "loco_report.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
