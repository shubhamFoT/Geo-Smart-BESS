"""Run the three public scenarios and rating sensitivities into a local directory."""

import csv, json, sys
from pathlib import Path
from src.campus import presets, study, Campus


def run(path):
    path.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in ("fot", "north", "iitgn"):
        for scale in (1, 0.7, 1.4):
            c = presets()[name]
            for scope in c.accounts or [c]:
                for b in scope.buildings.values():
                    for field in (
                        "lighting",
                        "fans",
                        "hvac",
                        "plugs",
                        "lab",
                        "critical",
                    ):
                        setattr(b, field, getattr(b, field) * scale)
            d = study(Campus.model_validate(c.model_dump()))
            print(name, scale, d["cases"]["A"]["load_kwh"], flush=True)
            (path / f"{name}-{scale}.json").write_text(
                json.dumps(dict(inputs=c.model_dump(), **d), allow_nan=False, indent=2)
            )
            for case, row in d["cases"].items():
                rows.append(dict(profile=name, scale=scale, case=case, **row))
    with (path / "annual.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
