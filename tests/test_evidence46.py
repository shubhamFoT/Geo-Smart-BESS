import hashlib
import json
from pathlib import Path

import numpy as np
import pvlib
import pandas as pd

from src.campus_weather import SITE, gandhinagar


def read(name):
    return json.loads(Path("frontend", "evidence", name+".json").read_text())


def test_pv_reconstruction():
    """Independent algebra with shared pvlib solar geometry, 1 kWp IITGN."""
    w = gandhinagar()
    times = pd.DatetimeIndex(w.timestamp).tz_localize("Asia/Kolkata")
    sun = pvlib.solarposition.get_solarposition(times, SITE["lat"], SITE["lon"], altitude=75)
    z = np.deg2rad(sun.apparent_zenith.to_numpy())
    az = np.deg2rad(sun.azimuth.to_numpy()-180)
    tilt = np.deg2rad(23)
    projection = np.cos(z)*np.cos(tilt)+np.sin(z)*np.sin(tilt)*np.cos(az)
    poa = w.dni*np.maximum(0, projection)+w.dhi*(1+np.cos(tilt))/2+w.ghi*.25*(1-np.cos(tilt))/2
    g = poa*(1-np.select([w.month.between(3,6),w.month.between(7,10)],[.06,.02],default=.04))
    t = w.temp_air + g*np.exp(-2.98-.0471*w.wind_speed)+g/1000
    dc = g*(1-.0038*(t-25))
    ratio = dc/1050
    ac = .965/.9637*(-.0162*ratio*dc-.0059*1050+.9858*dc)
    expected = json.loads(Path("frontend/plant/data.json").read_text())["weather"]["gandhinagar"]["pv"]
    np.testing.assert_allclose(np.clip(ac,0,.965*1050).clip(upper=1000)/1000,expected,atol=1e-9)


def test_registry():
    sources = read("sources")
    assert len({s["id"] for s in sources}) == len(sources)
    for s in sources:
        assert s.keys()==sources[0].keys() and s["url"].startswith("https://")
        if s["sha256"]:
            assert hashlib.sha256(Path(s["section"]).read_bytes()).hexdigest()==s["sha256"]
    for r in read("sensitivity"):
        assert abs(r["balance"])<1e-4
