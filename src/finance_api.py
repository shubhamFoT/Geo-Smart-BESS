"""Bounded, repeat-year Financial Lab. All support and service terms are scenarios."""
from collections import OrderedDict
from dataclasses import asdict
from hashlib import sha256
import json
import os
from src.workload import GATE
from time import monotonic
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.finance_break_even import break_even
from src.finance_sensitivity import Prices, Sensitivity, SURFACES
from src.finance_v4 import FinanceAssumptions
from src.twin_api import TwinRequest, RES_ARCHETYPES, CI_ARCHETYPES, ROOT, twin
from src.vpp_api import VPPRequest
from src.vpp_services import Fleet, Service, Contract, Window
from src.vpp_finance import Terms, settle


class FinanceRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def checked(request):
            try:
                return await handle(request)
            except RequestValidationError as exc:
                # Never echo invalid JSON numbers (including NaN) in FastAPI errors.
                errors = ['.'.join(map(str, e['loc'])) + ' ' + e['msg'] for e in exc.errors()[:5]]
                raise HTTPException(422, ' / '.join(errors)) from exc

        return checked


router = APIRouter(prefix="/finance", tags=["Financial Lab"], route_class=FinanceRoute)
STRICT = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
Rate = Annotated[float, Field(ge=0, le=1)]
Decay = Annotated[float, Field(ge=0, lt=1)]
Multiplier = Annotated[float, Field(ge=0, le=10)]
Amount = Annotated[float, Field(ge=0, le=1e9)]
UnitPrice = Annotated[float, Field(ge=0, le=1000)]
Years = Annotated[int, Field(ge=1, le=40)]
Hour = Annotated[int, Field(ge=0, le=23)]


class Model(BaseModel):
    model_config = STRICT


class Site(TwinRequest):
    """Percent fields are 0–100. Use economic inputs for hypothetical incentives."""
    model_config = STRICT
    include_dispatch_pay: Literal[False] = False
    include_backup_credit: Literal[False] = False
    subsidy_pct: Literal[0] = 0
    reserve_pct: float = Field(0, ge=0, le=100, description="Minimum grid-connected SOC %, subject to seasonal floor")

    @model_validator(mode="after")
    def compatible(self):
        if self.batt_kwh and not self.pv_kwp:
            raise ValueError("Storage requires PV for recharge")
        if self.has_ev != bool(self.ev_daily_kwh) or (self.has_ev and self.sector == "industry"):
            raise ValueError("Set has_ev with positive EV energy only for homes. Industry uses its archetype.")
        return self


class Economics(Model):
    """Fractional annual rates, fractional subsidy on pack only, multiples of catalogue prices."""
    horizon_yr: Years = 15
    discount_rate: Rate = .08
    tariff_escalation: Rate = .03
    maintenance_escalation: Rate = .03
    battery_benefit_degradation: Decay = 0.
    pv_degradation: Decay | None = None
    replacement_cost_decline: Decay = .04
    loan_rate: Rate = .07
    loan_ltv: Rate = .9
    loan_yr: Years = 10
    pack_mult: Multiplier = 1.
    pv_mult: Multiplier = 1.
    replacement_mult: Multiplier | None = None
    import_mult: Multiplier = 1.
    export_mult: Multiplier = 1.
    demand_mult: Multiplier = 1.
    diesel_inr_kwh: UnitPrice | None = None
    pack_subsidy: Rate = 0.
    dispatch_inr_kwh: UnitPrice = 0.
    eligible_fraction: Rate = 1.
    battery_om_inr_yr: Amount = 0.
    pv_om_inr_yr: Amount = 0.
    assume_standard_pv_subsidy: bool = False


class Valuation(Model):
    site: Site = Site()
    economics: Economics = Economics()

    @model_validator(mode="after")
    def applicable(self):
        s, e = self.site, self.economics
        if e.assume_standard_pv_subsidy and (s.sector != "residential" or not s.pv_kwp):
            raise ValueError("Conditional PV grant requires residential solar")
        if s.sector == "residential" and (e.diesel_inr_kwh is not None or e.demand_mult != 1):
            raise ValueError("Diesel and demand pricing require industry")
        if not s.batt_kwh and (e.pack_subsidy or e.dispatch_inr_kwh or e.battery_om_inr_yr):
            raise ValueError("Remove battery payments and maintenance for zero storage")
        return self

    def changes(self):
        values = self.economics.model_dump(exclude_none=True)
        if values.pop("assume_standard_pv_subsidy"):
            values["pv_subsidy_inr"] = twin.pm_surya_ghar_pv_subsidy(self.site.pv_kwp, self.site.sector)
        return dict(policy=self.site.policy_regime, **values)


AXES = sorted(Economics.model_fields.keys() - {"assume_standard_pv_subsidy"})
Axis = Annotated[list[int | float], Field(min_length=2, max_length=11)]


class Sweep(Valuation):
    parameter: Literal[tuple(AXES)]
    values: list[int | float] = Field(min_length=2, max_length=41)


class Surface(Valuation):
    kind: Literal["A", "B", "C", "D"]
    x: Axis
    y: Axis


class FleetSite(VPPRequest):
    model_config = STRICT
    include_hourly: Literal[False] = False
    cohorts: int = Field(12, ge=1, le=12)


class Call(Model):
    """Recurring daily service in IST, start inclusive and end exclusive."""
    start: Hour = 20
    end: int = Field(22, ge=1, le=24)
    contracted_kw: Amount = 10000.
    cap_kw: Amount | None = None
    availability: Rate = 1.
    minimum_performance: Rate = 0.
    exports: bool = False
    penalty_inr_kwh: UnitPrice = 0.


class Services(Model):
    fleet: FleetSite = FleetSite()
    fixed_population: bool = False
    event: Call = Call()

    @model_validator(mode="after")
    def contract(self):
        if self.event.start >= self.event.end:
            raise ValueError("End hour must follow start in the same day")
        if not self.fleet.battery_households and self.event.contracted_kw:
            raise ValueError("Set contracted_kw to zero without participating batteries")
        if self.fleet.battery_households and not self.fleet.pv_kwp:
            raise ValueError("Battery households require solar")
        return self


class Payments(Model):
    """Hypothetical INR per year unless otherwise specified. Share is fractional."""
    energy_inr_kwh: UnitPrice = 0.
    availability_inr_kw_month: Amount = 0.
    event_inr: Amount = 0.
    performance_adjusted: bool = False
    allow_stacking: bool = False
    share: Rate = .75
    fixed_per_home: Amount = 0.
    maintenance_per_home: Amount = 0.
    administration: Amount = 0.
    communication: Amount = 0.
    platform: Amount = 0.
    infrastructure: Amount = Field(0., description="Upfront INR")
    procurement_inr_kwh: UnitPrice = 0.
    rebound_inr_kwh: UnitPrice | None = None
    capacity_inr_kw_year: Amount = 0.
    programme: Amount = 0.


class Commercial(Services):
    terms: Payments = Payments()
    policy: Literal["net_billing", "net_metering", "tod_only"] = "net_billing"
    horizon_yr: Years = 15
    discount_rate: Rate = .08
    tariff_escalation: Rate = .03
    maintenance_escalation: Rate = .03
    replacement_cost_decline: Decay = .04
    pack_subsidy: Rate = 0.
    pack_mult: Multiplier = 1.
    battery_om_inr_yr: Amount = 0.


class Summary(Model):
    model_config = ConfigDict(extra="allow")
    initial_investment_inr: float
    npv_inr: float
    irr_pct: float | None
    payback_yr: float | None
    discounted_payback_yr: float | None
    monthly_emi_inr: float
    undefined: dict[str, str]


class Result(Model):
    metadata: dict


class SiteResult(Result):
    grid_only: Summary
    solar_only: Summary
    solar_plus_battery: Summary
    incremental_battery: Summary
    assumptions: dict
    annual: dict[str, float]
    capital: dict[str, float]
    cashflows: list[dict[str, float | int | bool]]


class Point(Model):
    coordinates: list[float | int]
    npv_inr: float | None
    combined_npv_inr: float | None
    reason: str | None = None


class Series(Result):
    axes: list[str]
    points: list[Point]


class Comparison(Result):
    policies: dict[str, Summary]


class Limits(Result):
    thresholds: dict[str, dict]


class Delivery(Result):
    service: dict
    comparison: dict


class Feasibility(Delivery):
    limits: dict
    npv: dict[str, float]
    annual: dict[str, float]


class Settlement(Feasibility):
    cashflows: list[dict]


VERSION = "27.11.1"
# Immutable deployment snapshot, as for twin_api.load_weather.
MODEL = sha256(b"".join(p.read_bytes() for d, ext in [("configs", "*.json"), ("src", "*.py")]
                       for p in sorted((ROOT/d).glob(ext)))).hexdigest()
WEATHER = {c: sha256((ROOT/"data"/"weather"/f"{c}_hourly.parquet").read_bytes()).hexdigest()
           for c in twin.CITIES}



class Cache:
    """Process-local. Access is serialized by GATE. Evict before building large fleets."""
    def __init__(self, size, ttl=600):
        self.entries = OrderedDict()
        self.size, self.ttl = size, ttl

    def get(self, key, build):
        now = monotonic()
        for old, (expiry, _) in list(self.entries.items()):
            if now >= expiry:
                del self.entries[old]
        if key not in self.entries:
            if len(self.entries) >= self.size:
                self.entries.popitem(last=False)
            value = build()
            self.entries[key] = monotonic()+self.ttl, value
        self.entries.move_to_end(key)
        return self.entries[key][1]


sites, fleets, results = Cache(8), Cache(1), Cache(16, 120)


def execute(operation, req, calculate):
    if not GATE.acquire(timeout=1):
        raise HTTPException(503, "Financial simulation busy. Retry shortly.", headers={"Retry-After": "5"})
    try:
        site = req.site if isinstance(req, Valuation) else req.fleet
        identity = MODEL, WEATHER[site.city]
        key = identity, operation, req.model_dump_json()

        def build():
            data = calculate(identity)
            data["metadata"].update(
                schema=VERSION, revision=os.getenv("RENDER_GIT_COMMIT"), model_sha256=MODEL,
                weather_sha256=identity[1], weather="Open-Meteo archive, hourly IST",
                city=site.city, year=site.year, seed=site.seed, inputs=req.model_dump(),
                tariff_version=twin.TARIFFS["version"],
                tariff=twin.TARIFFS[getattr(site, "sector", "residential")][site.city],
                units="INR, kW, kWh, years. _pct in percent. Rates, shares and subsidies in fractions.",
                limitations="Synthetic loads, repeated historical year, illustrative tariffs and support. "
                            "No eligibility, returns or hardware life verified. Fleet uses perfect foresight, no power flow.")
            json.dumps(data, allow_nan=False)
            return data

        return results.get(key, build)
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        GATE.release()


def annotate(summary):
    reasons = {}
    for field, reason in dict(irr_pct="No unique conventional IRR in search range",
                              lcos_inr_kwh="No discharged energy",
                              payback_yr="No sustained recovery within horizon",
                              discounted_payback_yr="No sustained discounted recovery within horizon").items():
        if field in summary and summary[field] is None:
            reasons[field] = reason
    if not summary["initial_investment_inr"]:
        for field in ("payback_yr", "discounted_payback_yr"):
            summary[field] = None
            reasons[field] = "No initial investment"
    return dict(summary, undefined=reasons)


def site_result(req, operation):
    def calculate(identity):
        s = req.site
        physical = s.model_copy(update={"policy_regime": "ci_tod_kva" if s.sector == "industry" else "net_billing"})
        engine = sites.get((identity, physical.model_dump_json()), lambda: Sensitivity(physical))
        changes = req.changes()
        baseline = engine.evaluate(**changes)
        meta = baseline["metadata"]
        meta.update(boundary=engine.boundary, battery_life_yr=engine._case["battery_life_yr"],
                    assumptions=baseline["assumptions"])
        if operation == "evaluate":
            for name, prefix in [("solar_only", "pv"), ("solar_plus_battery", "combined"),
                                 ("incremental_battery", "battery"), ("grid_only", None)]:
                summary = baseline[name] = annotate(baseline[name])
                if not prefix:
                    continue
                cumulative = 0.
                for row in baseline["cashflows"]:
                    year = row["year"]
                    cash = row[prefix+"_cashflow_inr"]
                    discounted = cash/(1+meta["assumptions"]["discount_rate"])**year
                    cumulative += discounted
                    debt = 12*summary["monthly_emi_inr"] if 0 < year <= req.economics.loan_yr else 0.
                    row[prefix+"_discounted_inr"] = discounted
                    row[prefix+"_cumulative_discounted_inr"] = cumulative
                    row[prefix+"_debt_service_inr"] = debt
                    row[prefix+"_customer_inr"] = cash-debt if year else -summary["down_payment_inr"]
            return baseline
        if operation == "compare":
            policies = {p: annotate(engine.evaluate(**{**changes, "policy": p})["incremental_battery"])
                        for p in engine.policies}
            return dict(metadata=meta, policies=policies)
        if operation == "break-even":
            return dict(metadata=meta, thresholds=break_even(engine, **changes))

        axes = [req.parameter] if operation == "sensitivity" else list(SURFACES[req.kind])
        ranges = [req.values] if operation == "sensitivity" else [req.x, req.y]
        for axis, values in zip(axes, ranges):
            if any(a >= b for a, b in zip(values, values[1:])):
                raise ValueError("Axis values must be strictly increasing")
            for value in values:
                Valuation(site=s, economics={**req.economics.model_dump(), axis: value})
        from itertools import product
        from src.finance_sensitivity import Infeasible
        points = []
        for coords in product(*ranges):
            try:
                r = engine.evaluate(**{**changes, **dict(zip(axes, coords))})
                points.append(dict(coordinates=list(coords), npv_inr=r["incremental_battery"]["npv_inr"],
                                   combined_npv_inr=r["solar_plus_battery"]["npv_inr"]))
            except Infeasible as exc:
                points.append(dict(coordinates=list(coords), npv_inr=None, combined_npv_inr=None, reason=str(exc)))
        return dict(metadata=meta, axes=axes, points=points)
    return execute(operation, req, calculate)


def cached_fleet(s, fixed):
    """Call under the shared workload gate. Treat cached arrays as immutable."""
    identity = MODEL, WEATHER[s.city]
    return fleets.get((identity, s.model_dump_json(), fixed),
                      lambda: Fleet(s.engine_config(), s.year, fixed=fixed))


def fleet_result(req, operation):
    def calculate(identity):
        s, e = req.fleet, req.event
        terms = Terms(**req.terms.model_dump()) if isinstance(req, Commercial) else None
        fleet = cached_fleet(s, req.fixed_population)
        contract = Contract((Window(e.start, e.end),), **e.model_dump(exclude={"start", "end"}))
        service = Service(fleet, contract)
        meta = dict(boundary=fleet.closure, basis="Independent minus coordinated feeder, recurring daily call",
                    scope="Aggregate enrolled fleet. Hypothetical payments. Constant annual capability.")
        out = dict(metadata=meta, service=service.summary, comparison=fleet.comparison())
        if terms:
            prices = Prices(req.policy, 0., pack_mult=req.pack_mult, pack_subsidy=req.pack_subsidy,
                            battery_om_inr_yr=req.battery_om_inr_yr)
            assumptions = FinanceAssumptions(**req.model_dump(include={
                "discount_rate", "horizon_yr", "tariff_escalation", "maintenance_escalation", "replacement_cost_decline"}))
            r = settle(service, terms, prices=prices, assumptions=assumptions)
            meta.update(prices=asdict(prices), assumptions=asdict(assumptions))
            out.update(limits=r["limits"], npv=r["npv"], annual=r["annual"])
            if operation == "economics":
                out["cashflows"] = r["cashflows"]
        return out
    return execute(operation, req, calculate)


@router.get("/config")
def config() -> dict:
    """Catalogue, request defaults, input limits and controlled decision axes."""
    return dict(schema=VERSION, revision=os.getenv("RENDER_GIT_COMMIT"),
                cities=twin.CITIES, years=[2023, 2024, 2025], catalog=twin.CATALOG,
                archetypes=dict(residential=sorted(RES_ARCHETYPES), industry=sorted(CI_ARCHETYPES)),
                site=Valuation().model_dump(), commercial=Commercial().model_dump(),
                axes=AXES, surfaces=SURFACES, sweep_max=41, axis_max=11,
                limits={m.__name__: m.model_json_schema()["properties"]
                        for m in (Site, Economics, FleetSite, Call, Payments, Commercial)})


@router.post("/evaluate")
def evaluate(req: Valuation) -> SiteResult:
    """Matched grid, PV and storage DCF with cyclic inventory and separate debt service."""
    return site_result(req, "evaluate")


@router.post("/compare")
def compare(req: Valuation) -> Comparison:
    """Rebill the same dispatch under every compatible policy. Returns battery deltas."""
    return site_result(req, "compare")


@router.post("/sensitivity")
def sensitivity(req: Sweep) -> Series:
    """Vary one price or financial parameter at 2–41 increasing values."""
    return site_result(req, "sensitivity")


@router.post("/surface")
def surface(req: Surface) -> Series:
    """Battery and combined NPV on explicit increasing axes from config, up to 11 by 11."""
    return site_result(req, "surface")


@router.post("/break-even")
def thresholds(req: Valuation) -> Limits:
    """Seven independent battery NPV thresholds, with statuses and tariff intervals."""
    return site_result(req, "break-even")


@router.post("/vpp/services")
def services(req: Services) -> Delivery:
    """Attribute additional service, event delivery and rebound against autonomous operation."""
    return fleet_result(req, "services")


@router.post("/vpp/economics")
def economics(req: Commercial) -> Settlement:
    """Hypothetical aggregate participant, aggregator and utility cash flows and NPVs."""
    return fleet_result(req, "economics")


@router.post("/vpp/feasibility")
def feasibility(req: Commercial) -> Feasibility:
    """Simultaneous participation feasibility in annual gross INR at the specified share."""
    return fleet_result(req, "feasibility")
