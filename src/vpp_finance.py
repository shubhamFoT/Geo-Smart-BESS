"""Hypothetical fleet-wide contracts. Cash flows are annual INR, positive for receipts."""
from dataclasses import asdict, dataclass
from math import ceil, isfinite

import numpy as np

from src.finance_v4 import FinanceAssumptions, npv
from src.finance_sensitivity import Prices, _charges, _bill
from src.vpp_engine import twin


@dataclass(frozen=True)
class Terms:
    energy_inr_kwh: float = 0.
    availability_inr_kw_month: float = 0.
    event_inr: float = 0.
    allow_stacking: bool = False
    performance_adjusted: bool = False
    share: float = 0.
    fixed_per_home: float = 0.
    maintenance_per_home: float = 0.
    administration: float = 0.
    communication: float = 0.
    platform: float = 0.
    infrastructure: float = 0.
    procurement_inr_kwh: float = 0.
    rebound_inr_kwh: float | None = None
    capacity_inr_kw_year: float = 0.
    demand_inr_kw_year: float = 0.
    network_annual: float = 0.
    network_basis: str = ""
    programme: float = 0.

    def __post_init__(self):
        for key, value in vars(self).items():
            if key == "network_basis" or (key == "rebound_inr_kwh" and value is None):
                continue
            if not isfinite(value) or value < 0:
                raise ValueError(f"Invalid {key}")
        if self.share > 1:
            raise ValueError("Invalid share")
        if self.network_annual and not self.network_basis.strip():
            raise ValueError("Network value needs an explicit independent basis")
        if self.capacity_inr_kw_year and self.demand_inr_kw_year:
            raise ValueError("Use only one peak valuation")
        rates = (self.energy_inr_kwh, self.availability_inr_kw_month, self.event_inr)
        if sum(x > 0 for x in rates) > 1 and not self.allow_stacking:
            raise ValueError("Explicit opt-in required for stacked payments")


def cohort_accounts(fleet, prices, assumptions, *, diagnostic=False):
    """Settle each representative home separately before applying cohort weights."""
    cfg = fleet.cfg
    t = twin.TARIFFS["residential"][cfg.city]
    batt = getattr(fleet, "battery", twin.CATALOG["batteries"][cfg.battery_key])
    idx = fleet.index
    hours = idx.hour
    base = t["base_import_inr_kwh"]
    rates = base*np.select([hours.isin(t["solar_hours"]), hours.isin(t["peak_hours"])],
                           [1-t["tod_solar_discount"], 1+t["tod_peak_surcharge"]], 1.)
    runs = fleet.legacy if diagnostic else fleet.runs
    pack = cfg.batt_kwh*batt["pack_capex_inr_per_kwh"]
    replacement = pack*(prices.pack_mult if prices.replacement_mult is None else prices.replacement_mult)
    rows = []

    def bill(net):
        imports = np.maximum(0., net)
        exports = np.bincount(idx.month, weights=np.maximum(-net, 0.))[1:]
        data = dict(imports=np.bincount(idx.month, weights=imports)[1:],
                    tod=np.bincount(idx.month, weights=imports*rates)[1:], demand=0., diesel=0.)
        charge = _charges(data, exports, prices.policy, t)
        amount = _bill(data, charge, prices)
        return amount, float(charge[0].sum()*prices.import_mult-amount)

    for j, group in enumerate(fleet.groups):
        net = group["load"]-group["pv"]
        solar, _ = bill(net)
        for mode, run in runs.items():
            tr = run["cohorts"]
            charge, discharge, temp = (tr[k][:, j] for k in ("charge", "discharge", "temperature"))
            cost, export_value = bill(net+charge-discharge)
            cycles = float(discharge.sum()/(cfg.batt_kwh*batt["dod"]))
            life = twin.estimate_pack_life(twin.CITIES[cfg.city], cfg.battery_key, cycles, temp.mean(), battery=batt)
            interval = ceil(life)
            replacements = {y: replacement*(1-assumptions.replacement_cost_decline)**y
                            for y in range(interval, assumptions.horizon_yr, interval)}
            rows.append(dict(cohort=j, homes=int(group["count"]), mode=mode,
                             bill_inr=cost, solar_bill_inr=solar, export_credit_inr=export_value,
                             charge_kwh=float(charge.sum()), discharge_kwh=float(discharge.sum()),
                             usable_cycles=cycles, mean_c=float(temp.mean()), max_c=float(temp.max()),
                             derate_hours=int((temp >= batt["t_derate_start_c"]).sum()),
                             life_yr=life, replacement_costs=replacements))
    return rows


def _limits(house, investment, costs, utility, fixed, share, revenue, active):
    """Level annual equivalents. Revenue variable is gross before penalties."""
    if not active:
        return dict(status="no_participants", interval=None)
    need = max(0., -house)
    minimum_share = max(0., need-fixed)/revenue if revenue else (0. if fixed >= need else None)
    minimum = (costs+fixed)/(1-share) if share < 1 else (0. if costs+fixed == 0 else None)
    floor = minimum
    if fixed < need:
        floor = max(floor, (need-fixed)/share) if share and floor is not None else None
    # Avoid losing a single feasible price to floating-point cancellation.
    def interval(lower):
        if lower is None or utility < 0 or lower > utility+1e-7:
            return None
        return [min(lower, utility), utility]

    feasible = interval(floor) is not None
    return dict(status="feasible" if feasible else "infeasible",
                interval=interval(floor),
                household_minimum=need, investment_minimum=max(0., -investment),
                aggregator_minimum_revenue=minimum, utility_maximum_payment=utility if utility >= 0 else None,
                minimum_share=minimum_share if minimum_share is not None and minimum_share <= 1 else None,
                required_participant_transfer=max(0., need-fixed),
                flexible_share_interval=interval(costs+max(fixed, need)))


def settle(service, terms=Terms(), *, prices=None, assumptions=None):
    if service.diagnostic:
        raise ValueError("First-pass inventory is ineligible for lifetime valuation")
    p = prices or Prices("net_billing", 0.)
    if p.dispatch_inr_kwh or p.policy not in ("net_billing", "net_metering", "tod_only"):
        raise ValueError("Coordinated service requires residential pricing without legacy dispatch pay")
    a = assumptions or FinanceAssumptions()
    if a.battery_benefit_degradation:
        raise ValueError("Repeated fleet service assumes constant annual capability")
    f, s, t = service.fleet, service.summary, terms
    n = f.cfg.battery_households
    if not n and (t.network_annual or service.contract.contracted_kw):
        raise ValueError("No participating assets for this contract")
    if t.network_annual and not s["eligible_kwh"]:
        raise ValueError("Network valuation requires delivered service")
    rows = cohort_accounts(f, p, a)
    def total(mode, key):
        return sum(r[key]*r["homes"] for r in rows if r["mode"] == mode)

    ind, co = "independent", "coordinated"
    bill_change = total(ind, "bill_inr")-total(co, "bill_inr")
    ordinary = total(ind, "solar_bill_inr")-total(ind, "bill_inr")
    battery = twin.CATALOG["batteries"][f.cfg.battery_key]
    cost = f.cfg.batt_kwh*battery["pack_capex_inr_per_kwh"]*p.pack_mult*(1-p.pack_subsidy)
    capex = cost+battery["bos_install_inr_fixed_res"]-p.backup_inr
    if capex < 0:
        raise ValueError("Excess support")
    subscription = twin.TARIFFS["residential"][f.cfg.city]["subscription_inr_yr"]
    def perf(e):
        return e["performance"] if t.performance_adjusted else 1.

    approved = [e for e in service.events if e["compliant"]]
    energy = t.energy_inr_kwh*sum(e["eligible_kwh"]*perf(e) for e in approved)
    events = t.event_inr*sum(perf(e) for e in approved)
    availability = t.availability_inr_kw_month*s["available_kw_months"]
    revenue = energy+events+availability
    penalty = s["shortfall_kwh"]*service.contract.penalty_inr_kwh
    fixed = n*t.fixed_per_home
    payout = fixed+revenue*t.share
    operating = t.administration+t.communication+t.platform
    # Value event import reductions only. Charge for all additional imports, including in-event.
    hourly = service.hourly
    avoided = float(hourly.import_reduction_kw[hourly.event].clip(lower=0).sum())*t.procurement_inr_kwh
    rate = t.procurement_inr_kwh if t.rebound_inr_kwh is None else t.rebound_inr_kwh
    rebound = float(-hourly.import_reduction_kw.clip(upper=0).sum())*rate
    peaks = f.comparison()
    peak_kw = (peaks[ind]["peak_import_mw"]-peaks[co]["peak_import_mw"])*1000
    peak_value = peak_kw*(t.capacity_inr_kw_year+t.demand_inr_kw_year)
    value = avoided+peak_value+t.network_annual
    years = range(1, a.horizon_yr+1)
    annuity = npv([0.]+[1.]*a.horizon_yr, a.discount_rate)
    flows = [dict(year=0, households=0., aggregator=-t.infrastructure, utility=0.,
                  investment=-n*capex, independent_investment=-n*capex, consolidated=-t.infrastructure)]
    for y in years:
        tariff = (1+a.tariff_escalation)**(y-1)
        om = (1+a.maintenance_escalation)**(y-1)
        replacements = {mode: sum(r["homes"]*r["replacement_costs"].get(y, 0.)
                                   for r in rows if r["mode"] == mode) for mode in (ind, co)}
        extra = replacements[co]-replacements[ind]
        household = bill_change*tariff+payout-n*t.maintenance_per_home*om-extra
        aggregator = revenue-penalty-payout-operating
        utility = value-rebound-revenue+penalty-t.programme-bill_change*tariff
        independent = ordinary*tariff-n*(subscription+p.battery_om_inr_yr)*om-replacements[ind]
        external = value-rebound-t.programme-operating-n*t.maintenance_per_home*om-extra
        if abs(household+aggregator+utility-external) > 1e-5:
            raise ArithmeticError("Internal transfers do not cancel")
        flows.append(dict(year=y, households=household, aggregator=aggregator, utility=utility,
                          independent_investment=independent, investment=independent+household,
                          extra_replacement=extra, consolidated=external))
    values = {k: npv([r[k] for r in flows], a.discount_rate)
              for k in ("households", "aggregator", "utility", "independent_investment",
                        "investment", "consolidated")}
    costs = operating+penalty+t.infrastructure/annuity
    utility = values["utility"]/annuity+revenue
    limits = _limits(values["households"]/annuity-payout, values["investment"]/annuity-payout,
                     costs, utility, fixed, t.share, revenue, n)
    margin = revenue-payout-penalty-t.infrastructure/annuity
    limits.update(aggregator_max_operating_cost=margin if margin >= 0 else None,
                  required_gross_avoided_cost=max(0., value-values["utility"]/annuity))
    limits["investment_additional_beyond_current"] = (
        max(0., -values["investment"]/annuity) if n else None)
    return dict(mode="coordinated_additional_service", scope="aggregate enrolled fleet",
                hypothetical=True, terms=asdict(t), prices=asdict(p), assumptions=asdict(a),
                annual=dict(ordinary_bill_saving=ordinary, coordinated_bill_change=bill_change,
                            foregone_export_credit=total(ind,"export_credit_inr")-total(co,"export_credit_inr"),
                            energy_payment=energy, event_payment=events, availability_payment=availability,
                            gross_revenue=revenue, participant_payment=payout, penalty=penalty,
                            operating_margin=flows[1]["aggregator"], avoided_procurement=avoided,
                            rebound_cost=rebound, peak_value=peak_value),
                npv=values, limits=limits, cashflows=flows, cohorts=rows)
