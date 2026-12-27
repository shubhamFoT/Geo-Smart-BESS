"""Run with python -m scripts.campus_study OUTPUT_DIRECTORY."""

import csv, json, sys, time
from pathlib import Path
from src.campus import Campus, CITIES, study


def run(out):
    out.mkdir(exist_ok=True, parents=True)
    runs = {city: Campus(city=city) for city in CITIES}
    for key, values in dict(
        year=[2023, 2024],
        recovery=[0, 0.3, 0.9],
        flexible=[0, 0.1],
        pv_kwp=[300, 900],
        energy_rate=[6, 12],
        control_cost=[900000],
    ).items():
        for v in values:
            runs[f"delhi-{key}-{v}"] = Campus(**{key: v})
    rows = []
    data = {}
    for name, c in runs.items():
        start = time.perf_counter()
        d = study(c, full=name == "delhi")
        elapsed = time.perf_counter() - start
        print(name, round(elapsed, 3), d["cases"]["D"]["npv_inr"], flush=True)
        if name == "delhi":
            with (out / "delhi_hourly.csv").open("w") as f:
                writer = csv.writer(f)
                writer.writerow(["hour_ist_from_jan1", *d["hourly"]])
                writer.writerows(
                    (i, *r)
                    for i, r in enumerate(zip(*d["hourly"].values(), strict=True))
                )
        del d["hourly"]
        data[name] = dict(inputs=c.model_dump(), seconds=elapsed, **d)
        for case, row in d["cases"].items():
            rows.append(dict(run=name, case=case, **row))
    (out / "study.json").write_text(json.dumps(data, allow_nan=False, indent=2))
    with (out / "annual.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
