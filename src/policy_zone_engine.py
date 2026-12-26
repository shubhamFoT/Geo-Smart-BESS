"""
Policy & 11-Climatic-Zone Engine for Geo-Smart BESS (Option B).
Loads configs/climate_zones_11.json and configs/discom_rules_2026.json to serve
Customer Mode sizing, statutory guardrails, PM Surya Ghar + state subsidies,
and the MoP Nov 2026 Draft (Apr 2028 storage & ToD) toggle.
"""
import json
import math
from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
ZONES_PATH = ROOT / "configs" / "climate_zones_11.json"
DISCOM_PATH = ROOT / "configs" / "discom_rules_2026.json"


def load_zones() -> dict:
    return json.loads(ZONES_PATH.read_text(encoding="utf-8"))


def load_discom_rules() -> dict:
    return json.loads(DISCOM_PATH.read_text(encoding="utf-8"))


class CustomerPolicyRequest(BaseModel, extra="forbid", allow_inf_nan=False):
    city_name: str = Field("Patna", max_length=100, pattern=r"\S", description="Display city name or PIN prefix from discom_rules_2026.json")
    monthly_bill_inr: float = Field(4500.0, ge=500.0, le=100000.0)
    roof_sqft: float = Field(450.0, ge=80.0, le=20000.0)
    sanctioned_load_kw: float = Field(5.0, ge=1.0, le=50.0)
    phase: Literal[1, 3] = 1
    outage_tier: Literal["rare", "frequent", "heavy"] = "frequent"
    simulate_2028_draft: bool = False


def resolve_city_entry(query: str, discom_db: dict) -> tuple[str, dict]:
    lookup = discom_db.get("city_lookup", {})
    q = query.strip().lower()
    # Exact or case-insensitive display name match
    for cname, entry in lookup.items():
        if cname.lower() == q or entry.get("era5_anchor", "").lower() == q:
            return cname, entry
    # PIN prefix match (first 2 digits)
    if q.isdigit() and len(q) >= 2:
        prefix = q[:2]
        for cname, entry in lookup.items():
            if entry.get("pin_prefix") == prefix:
                return cname, entry
    # Partial substring match
    for cname, entry in lookup.items():
        if q in cname.lower():
            return cname, entry
    raise ValueError(f"Unsupported city or PIN '{query}'. Available: {sorted(lookup.keys())}")


def evaluate_customer_policy(req: CustomerPolicyRequest) -> dict:
    zones_db = load_zones()
    discom_db = load_discom_rules()

    city_label, map_entry = resolve_city_entry(req.city_name, discom_db)
    zone = next(z for z in zones_db["zones"] if z["zone_id"] == map_entry["zone"])
    state = discom_db["states"][map_entry["state"]]
    central = discom_db["central_baseline"]

    tariff = float(state["metering"]["avg_domestic_tariff_inr_kwh"])
    yield_day = float(zone["solar_profile"]["specific_yield_kwh_per_kw_day"])
    oversize = float(zone["solar_profile"]["pv_oversize_ratio"])

    monthly_kwh = req.monthly_bill_inr / max(1.0, tariff)
    raw_kw = (monthly_kwh / (30.0 * yield_day)) * oversize
    max_roof_kw = req.roof_sqft / 90.0  # ~90 sq ft per kW for 550 Wp TOPCon
    # Round demand to half-kW, but never round past available roof space.
    recommended_kw = min(max(1.0, round(raw_kw * 2) / 2), math.floor(max_roof_kw * 2) / 2)
    panel_count = int(-(-recommended_kw * 1000 // 550))  # ceiling division

    # Statutory & DISCOM guardrails
    alerts = []
    if req.phase == 1 and recommended_kw > state["metering"]["single_phase_cap_kw"]:
        alerts.append(
            f"Exceeds {state['regulator']} single-phase cap ({state['metering']['single_phase_cap_kw']} kW): "
            f"upgrade to 3-phase or cap array at {state['metering']['single_phase_cap_kw']} kW."
        )
    if state["metering"].get("cap_bound_by_sanctioned_load") and recommended_kw > req.sanctioned_load_kw:
        alerts.append(
            f"Recommended {recommended_kw} kW exceeds sanctioned load ({req.sanctioned_load_kw} kW): "
            f"apply for DISCOM load enhancement first."
        )
    if recommended_kw <= state["metering"]["feasibility_waived_upto_kw"]:
        alerts.append(
            f"Fast-track: Technical feasibility study waived up to {state['metering']['feasibility_waived_upto_kw']} kW."
        )
    if raw_kw > max_roof_kw:
        alerts.append(
            f"Roof-constrained: Shadow-free roof ({int(req.roof_sqft)} sq ft) caps array at ~{round(max_roof_kw, 1)} kW."
        )

    # Honest Battery Kill-Switch & 2028 Draft Rules
    draft_cfg = central["mop_nov_2026_draft_toggle"]
    draft_mandate = req.simulate_2028_draft and recommended_kw > draft_cfg["default_storage_mandate_above_kw"]
    state_mandate = bool(
        state["storage_policy"].get("mandate_active")
        and state["storage_policy"].get("mandate_threshold_kw") is not None
        and recommended_kw > state["storage_policy"]["mandate_threshold_kw"]
    )
    peak_storage_fit = state["storage_policy"].get("peak_storage_fit_inr_kwh")
    backup_needed = req.outage_tier != "rare"

    verdict_code = "PV_ONLY_KILL_SWITCH"
    recommended_bess_kwh = 0.0
    verdict_title = "PV-only screening case"
    verdict_reason = (
        f"Under {state['regulator']} 1:1 net metering with rare outages, consider PV alone. "
        f"Storage adds capital cost. Compare discounted cash flows separately."
    )

    if state_mandate or draft_mandate or backup_needed or peak_storage_fit:
        verdict_code = "SOLAR_PLUS_GEOSMART_BESS"
        recommended_bess_kwh = 10.24 if req.outage_tier == "heavy" else 5.12
        if draft_mandate:
            min_daily_storage = round(recommended_kw * yield_day * (draft_cfg["storage_min_daily_generation_pct"] / 100.0), 2)
            recommended_bess_kwh = max(recommended_bess_kwh, math.ceil(min_daily_storage / 5.12) * 5.12)
            verdict_title = "Solar + Climate-Tuned BESS (2028 Draft Mandate)"
            verdict_reason = (
                f"MoP Nov 2026 Draft proposes >=20% daily-generation storage above 10 kW from Apr 2028 "
                f"(~{min_daily_storage} kWh min). {zone['label']} hardware assumptions require validation."
            )
        elif state_mandate or peak_storage_fit:
            verdict_title = "Solar + Climate-Tuned BESS (High Tariff Arbitrage)"
            verdict_reason = (
                f"{state['state_name']} ({state['regulator']}) rewards evening peak storage "
                f"(Rs {peak_storage_fit}/kWh peak FiT / hybrid rule) with {zone['ui_badge']['tag']} hardware."
            )
        else:
            verdict_title = "Solar + Climate-Tuned BESS (Outage Resilience)"
            verdict_reason = (
                f"The outage scenario assumes {recommended_bess_kwh:.2f} kWh of "
                f"{zone['bess_hardware_spec']['recommended_catalog_key']} ({zone['ui_badge']['tag']})."
            )
    elif req.simulate_2028_draft:
        verdict_code = "HYBRID_INVERTER_BATTERY_READY"
        verdict_title = "Solar + Hybrid Inverter (Battery-Ready for 2028/29 ToD)"
        verdict_reason = (
            "In this draft scenario, consider a hybrid inverter and evaluate the "
            f"{zone['ui_badge']['tag']} battery pack if time-of-day tariffs change."
        )

    # PM Surya Ghar Central CFA + State Top-Up
    slabs = (
        central["pm_surya_ghar"]["special_category_slabs_inr"]
        if state["special_category_cfa"]
        else central["pm_surya_ghar"]["standard_slabs_inr"]
    )
    if recommended_kw <= 2.0:
        central_subsidy = recommended_kw * slabs["per_kw_upto_2kw"]
    elif recommended_kw < 3.0:
        central_subsidy = 2.0 * slabs["per_kw_upto_2kw"] + (recommended_kw - 2.0) * slabs["third_kw"]
    else:
        central_subsidy = float(slabs["max_cap"])

    state_sub_cfg = state["state_subsidy"]
    state_subsidy = 0.0
    if state_sub_cfg.get("active") and recommended_kw >= state_sub_cfg.get("min_kw", 0):
        if "flat_inr" in state_sub_cfg:
            state_subsidy = float(state_sub_cfg["flat_inr"])
        else:
            state_subsidy = min(recommended_kw, float(state_sub_cfg["max_kw"])) * float(state_sub_cfg["per_kw_inr"])

    pv_gross_inr = round(recommended_kw * 51000.0)  # N-Type TOPCon benchmark
    bess_gross_inr = (
        round((recommended_bess_kwh / 5.12) * (52500.0 + float(zone["bess_hardware_spec"]["hardware_bom_adder_inr"])) + 9500.0)
        if recommended_bess_kwh > 0
        else 0
    )
    net_out_of_pocket_inr = max(0, round(pv_gross_inr + bess_gross_inr - central_subsidy - state_subsidy))
    annual_bill_saving_est = round(min(monthly_kwh, recommended_kw * yield_day * 30.0) * 12.0 * tariff)
    simple_payback_yr = round(net_out_of_pocket_inr / max(1.0, annual_bill_saving_est), 1)

    # Recommended policy_regime for synchronized /recommend ML call
    sync_policy = "tod_only" if req.simulate_2028_draft else (
        "net_billing" if (state["metering"]["regime"] != "net_metering_1to1" or backup_needed) else "net_metering"
    )
    sync_backup_hrs = {"rare": 0.0, "frequent": 2.5, "heavy": 5.0}[req.outage_tier]

    return {
        "limitations": "Illustrative policy snapshot. Check eligibility, roof layout and tariffs independently. "
                       "Simple payback ignores discounting, degradation and replacements.",
        "location": {
            "city_name": city_label,
            "era5_anchor": map_entry["era5_anchor"],
            "state_code": map_entry["state"],
            "state_name": state["state_name"],
            "regulator": state["regulator"],
            "discoms": state["discoms"],
            "pin_prefix": map_entry["pin_prefix"],
        },
        "climate_zone": zone,
        "sizing": {
            "estimated_monthly_kwh": round(monthly_kwh, 0),
            "recommended_pv_kw": recommended_kw,
            "panel_count_550wp": panel_count,
            "roof_area_m2": round(req.roof_sqft * 0.092903, 1),
            "recommended_bess_kwh": recommended_bess_kwh,
            "recommended_battery_key": zone["bess_hardware_spec"]["recommended_catalog_key"],
            "hardware_spec": zone["bess_hardware_spec"],
        },
        "verdict": {
            "code": verdict_code,
            "title": verdict_title,
            "reason": verdict_reason,
            "alerts": alerts,
            "paperwork_highlights": state["paperwork_highlights"],
            "subsidy_deadline": central["pm_surya_ghar"]["scheme_closing_date"],
            "simulate_2028_draft": req.simulate_2028_draft,
        },
        "financials": {
            "avg_tariff_inr_kwh": tariff,
            "surplus_export_inr_kwh": state["metering"]["surplus_export_rate_inr_kwh"],
            "pv_gross_inr": pv_gross_inr,
            "bess_gross_inr": bess_gross_inr,
            "central_subsidy_inr": round(central_subsidy),
            "state_subsidy_inr": round(state_subsidy),
            "state_subsidy_note": state_sub_cfg.get("notes", ""),
            "net_out_of_pocket_inr": net_out_of_pocket_inr,
            "est_annual_saving_inr": annual_bill_saving_est,
            "est_simple_payback_yr": simple_payback_yr,
        },
        "sync_recommend_payload": {
            "city": map_entry["era5_anchor"],
            "sector": "residential",
            "archetype": "home_a",
            "monthly_kwh": round(max(80.0, monthly_kwh), 1),
            "contract_kva": float(max(2.0, req.sanctioned_load_kw)),
            "roof_area_m2": round(max(12.0, req.roof_sqft * 0.092903), 1),
            "budget_inr": float(max(150000.0, net_out_of_pocket_inr + 100000.0)),
            "min_backup_hrs": sync_backup_hrs,
            "policy_regime": sync_policy,
            "battery_filter": "auto",
        },
    }
