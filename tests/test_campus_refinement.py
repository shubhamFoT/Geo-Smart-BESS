import base64
import numpy as np
import pytest
from src.campus import Campus, presets, study, CITIES, CATALOG, PANEL
from src.campus_weather import gandhinagar


def test_profile_isolation_and_boundaries():
    p = presets()
    p["custom"].buildings["Academic"].count = 90
    assert sum(b.count for b in p["fot"].buildings.values()) == 9
    c = p["north"].model_dump()
    for patch in [
        {"accounts": c["accounts"][:1] * 2},
        {"accounts": []},
        {"existing_kwp": 1},
        {"buildings": p["fot"].buildings},
        {"meter": "AAAA"},
        {"accounts": [dict(c["accounts"][0], name="private")]},
    ]:
        with pytest.raises(ValueError):
            Campus(**(c | patch))


def test_independent_accounts():
    c = presets()["north"]
    c.accounts = c.accounts[3:5]
    c.accounts[0].energy_rate = 1
    c.accounts[1].energy_rate = 12
    c.demand_rate = 0
    combined = study(c, True)
    x, y = combined["accounts"].values()
    for k, row in combined["cases"].items():
        a, b = x["cases"][k], y["cases"][k]
        assert row["bill_inr"] == pytest.approx(a["grid_kwh"] + 12 * b["grid_kwh"])
        assert row["grid_kwh"] + row["pv_kwh"] == pytest.approx(
            row["load_kwh"] + row["export_kwh"] + row["inventory_kwh"] + row["loss_kwh"]
        )
        assert row["existing_kwh"] == combined["cases"]["A"]["pv_kwh"] > 0
        assert row["unserved_kwh"] == 0
    assert combined["cases"]["D"]["peak_kw"] == max(combined["hourly"]["grid"])
    c.accounts[1].enabled = False
    assert study(c)["cases"] == x["cases"]


def test_local_physics_and_existing_pv():
    assert "gandhinagar" not in CITIES
    assert len(gandhinagar()) == 8760
    c = presets()["iitgn"]
    with pytest.raises(ValueError):
        Campus(**(c.model_dump() | dict(year=2024)))
    d = study(c)
    a, b, solar, last = d["cases"].values()
    assert (
        solar["capex_inr"]
        == c.control_cost + c.pv_kwp * CATALOG["panels"][PANEL]["capex_ci_inr_per_kwp"]
    )
    assert a["pv_kwh"] == pytest.approx(solar["pv_kwh"] * 500 / 1100)
    assert a["load_kwh"] - last["load_kwh"] == pytest.approx(last["saved_kwh"])
    assert d["normalized"]["kwh_person"] is None
    assert d["normalized"]["kwh_m2"] == pytest.approx(
        a["load_kwh"] / (2169552 * 0.3048**2)
    )


def test_meter_redaction_and_units():
    raw = base64.b64encode(np.full(8760, 1234, dtype="<u4").tobytes()).decode()
    r = study(Campus(meter=raw, occupants=10), True)
    assert not r["hourly"] and raw not in str(r)
    assert r["normalized"]["kwh_person"] == pytest.approx(8760 * 1.234 / 10)
