"""Freeze public weather/PV and legacy assumptions for local-only playback."""
import json
from pathlib import Path
import numpy as np
from src.campus import (
    presets, twin, CITIES, SITE, gandhinagar, load_weather, PANEL, PACK, CATALOG,
)


def build():
    data = {"pack": CATALOG["batteries"][PACK], "sites": {}, "weather": {}}
    for key, c in presets().items():
        if key == "custom":
            continue
        if c.city not in data["weather"]:
            w, site = ((gandhinagar(), SITE) if key == "iitgn"
                       else (load_weather(c.city, 2025), CITIES[c.city]))
            pv = twin.compute_hourly_pv_kw(w, site, PANEL, 1.)
            assert len(w) == 8760 and np.isfinite(pv).all()
            data["weather"][c.city] = dict(temp=w.temp_air.tolist(), pv=pv.tolist())
        nodes = []
        for i, a in enumerate(c.accounts or [c]):
            for kind, b in a.buildings.items():
                name = f"{a.name} / {kind}" if c.accounts else kind
                existing = ({"Academic": 190, "Hostels": 120}.get(kind, 0)
                            if key == "iitgn" else a.existing_kwp if kind == "Academic" else 0)
                extra = ({"Hostels": 900, "Academic": 300}.get(kind, 0)
                         if key == "iitgn" else 240 if kind == "Academic" else 0)
                capacity = ({"Hostels": 300, "Academic": 150}.get(kind, 0)
                            if key == "iitgn" else 90 if kind == "Academic" else 0)
                nodes.append(dict(name=name, kind=kind, account=i+1, **b.model_dump(),
                                  existing=existing, extra=extra, capacity=capacity,
                                  power=capacity*.4, reserve=.25, available=1,
                                  etaIn=.93**.5, etaOut=.93**.5, feeder=3000))
        if key == "iitgn":
            nodes.append(dict(nodes[0], name="Carport", count=0, existing=190,
                              extra=0, capacity=0, power=0))
        data["sites"][key] = dict(nodes=nodes, city=c.city, vacation=c.vacation,
            holidays=c.holidays, recovery=c.recovery, flexible=c.flexible,
            idle=.02 if key == "iitgn" else .10, controls=c.control_cost,
            rate=7, demand=400, transformer=5000, transfer=1500, loss=.02,
            daytime=.45, exportLimit=0, networkCost=0, priority="balanced",
            exams=[], events=[])
    Path("frontend/plant/data.json").write_text(json.dumps(data, allow_nan=False, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    build()
