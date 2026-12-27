import base64, json
import numpy as np
import pytest
from src.campus import CITIES, Campus, CATALOG, PACK, study, profiles, load_weather


@pytest.fixture(scope="module")
def annual():
    return study(Campus(), True)


@pytest.mark.parametrize(
    "bad",
    [
        dict(city="x"),
        dict(year=2022),
        dict(year=2025, day=366),
        dict(holidays=["02-29"]),
        dict(pv_kwp=-1),
        dict(inverter_kw=0),
        dict(meter="AAAA"),
        dict(meter="!"),
        dict(energy_rate=float("nan")),
        dict(control_cost=float("inf")),
        dict(flexible=0.3),
        dict(buildings={}),
        dict(typo=1),
    ],
)
def test_invalid(bad):
    with pytest.raises(ValueError):
        Campus(**bad)


def test_hourly(annual):
    h = {k: np.array(v) for k, v in annual["hourly"].items()}
    cases = annual["cases"]
    a, b, c, d = cases.values()
    assert len(h["grid"]) == 8760
    assert np.all(h["managed"] >= h["essential"] - 1e-9)
    assert np.allclose(
        h["grid"], np.maximum(0, h["managed"] + h["charge"] - h["pv"] - h["discharge"])
    )
    assert d["peak_kw"] == max(h["grid"])
    assert d["load_kwh"] == c["load_kwh"] == b["load_kwh"]
    assert a["load_kwh"] - b["load_kwh"] == pytest.approx(b["saved_kwh"])
    assert d["unserved_kwh"] == 0
    assert d["grid_kwh"] + d["pv_kwh"] == pytest.approx(
        d["load_kwh"] + d["export_kwh"] + d["loss_kwh"] + d["inventory_kwh"]
    )
    assert max(h["charge"]) <= 120 and max(h["discharge"]) <= 120
    pack = CATALOG["batteries"][PACK]
    floor = 300 * (1 - pack["dod"])
    assert min(h["soc"]) >= floor - 1e-7 and max(h["soc"]) <= 300 + 1e-7
    eta = pack["rte"] ** 0.5
    assert np.allclose(
        np.diff(h["soc"], prepend=floor), eta * h["charge"] - h["discharge"] / eta
    )
    assert d["co2_t"] == pytest.approx(d["grid_kwh"] * 0.000727)
    assert b["npv_inr"] == pytest.approx(
        -450000 + b["net_saving_inr"] * sum(1.08**-y for y in range(1, 12)), abs=0.51
    )
    assert d["net_saving_inr"] == pytest.approx(
        a["bill_inr"] - d["bill_inr"] - 0.01 * d["capex_inr"]
    )
    assert json.dumps(annual, allow_nan=False) == json.dumps(
        study(Campus(), True), allow_nan=False
    )


def test_calendar_and_tasks():
    c = Campus(recovery=0)
    w = load_weather(c.city, c.year).copy()
    w["temp_air"] = 32.0
    pv = np.tile([0] * 12 + [2000] + [0] * 11, 365)
    a, b, _, _, _, moved, tasks = profiles(c, w, pv)
    assert moved > 0
    assert np.allclose(a.reshape(-1, 24).sum(1), b.reshape(-1, 24).sum(1))
    for task in tasks:
        group = c.buildings[task["group"]]
        assert group.start <= task["destination"] < group.end
    assert a[12] > a[3 * 24 + 12] > a[167 * 24 + 12]
    assert np.array_equal(a, profiles(Campus(flexible=0), w, pv)[0])
    for temp in (-55, 62):
        w["temp_air"] = temp
        x, y, critical, *_ = profiles(c, w, pv)
        assert np.isfinite(y).all() and np.all(y >= critical - 1e-7)


def test_no_assets():
    d = study(
        Campus(pv_kwp=0, battery_kwh=0, inverter_kw=0, energy_rate=0, demand_rate=0)
    )
    a, b, c, last = d["cases"].values()
    assert b == c == last and last["npv_inr"] < 0 and last["payback_yr"] is None
    assert a["bill_inr"] == 0


def test_meter():
    meter = base64.b64encode(np.full(8784, 50000, dtype="<u4").tobytes()).decode()
    d = study(Campus(meter=meter, year=2024, day=366, demand_rate=10, energy_rate=2))
    a, b, *_ = d["cases"].values()
    assert a["load_kwh"] == b["load_kwh"] == 8784 * 50
    assert a["bill_inr"] == pytest.approx(2 * 8784 * 50 + 12 * 500 / 0.93)
    assert b["shifted_kwh"] == b["saved_kwh"] == 0
    assert not d["groups"]


@pytest.mark.parametrize("city", list(CITIES))
def test_regional_meter_reconciliation(city):
    import pandas as pd

    data = study(Campus(city=city), True)
    t = data["tariff"]
    hours = pd.date_range("2025-01-01", periods=8760, freq="h")
    frame = pd.DataFrame(data["hourly"], index=hours)
    price = np.array(
        [
            (
                t["tod_peak_inr_kwh"]
                if i.hour in t["peak_hours"]
                else (
                    t["tod_solar_inr_kwh"]
                    if i.hour in t["solar_hours"]
                    else t["base_import_inr_kwh"]
                )
            )
            for i in hours
        ]
    )
    for case, load in zip(
        data["cases"].values(),
        [
            frame.baseline,
            frame.managed,
            (frame.managed - frame.pv).clip(lower=0),
            frame.grid,
        ],
        strict=True,
    ):
        assert case["grid_kwh"] == pytest.approx(sum(load))
        assert case["peak_kw"] == pytest.approx(max(load))
        demand = (
            sum(load.groupby(hours.month).max())
            * t["demand_charge_inr_kva_mo"]
            / t["power_factor"]
        )
        assert case["bill_inr"] == pytest.approx(sum(load * price) + demand)
        assert case["unserved_kwh"] == 0
        assert case["self_kwh"] + case["export_kwh"] == pytest.approx(case["pv_kwh"])
