"""Controlled repeat-year economics. All prices and support are illustrative INR."""
from copy import deepcopy
from dataclasses import dataclass, replace
from math import isfinite
from time import perf_counter

import numpy as np
import pandas as pd

from src.finance_boundary import periodic_run
from src.finance_physics import matched_cases
from src.finance_v4 import FinanceAssumptions, evaluate_incremental_finance
from src.twin_api import TwinRequest, run_physics, twin


@dataclass(frozen=True)
class Prices:
    policy: str
    diesel_inr_kwh: float
    pack_subsidy: float = 0.0  # fraction of pack only
    backup_inr: float = 0.0
    dispatch_inr_kwh: float = 0.0
    eligible_fraction: float = 1.0
    import_mult: float = 1.0
    export_mult: float = 1.0
    demand_mult: float = 1.0
    pack_mult: float = 1.0
    replacement_mult: float | None = None
    pv_mult: float = 1.0
    pv_subsidy_inr: float = 0.0
    battery_om_inr_yr: float = 0.0
    pv_om_inr_yr: float = 0.0

    def __post_init__(self):
        for name, value in vars(self).items():
            if name == "policy" or (name == "replacement_mult" and value is None):
                continue
            if not isfinite(value) or value < 0:
                raise ValueError(f"Invalid {name}")
        if self.pack_subsidy > 1 or self.eligible_fraction > 1:
            raise ValueError("Fractions must be within [0, 1]")


class Infeasible(ValueError):
    """A scenario cannot be applied to this installation."""


def _monthly(trace, tariff, case):
    dates = pd.DatetimeIndex(trace.timestamp)
    hour = dates.hour
    solar = hour.isin(tariff["solar_hours"])
    peak = hour.isin(tariff["peak_hours"])
    base = tariff["base_import_inr_kwh"]
    rates = np.select([solar, peak], [1 - tariff.get("tod_solar_discount", 0),
                                      1 + tariff.get("tod_peak_surcharge", 0)], 1.)
    imports = trace.grid_import_kw.to_numpy()

    def totals(values):
        return np.bincount(dates.month, weights=values, minlength=13)[1:]

    return dict(imports=totals(imports), exports=totals(trace.grid_export_kw),
                tod=totals(imports * rates * base),
                industrial=np.array([m["import_charge_inr"] for m in case["monthly"]]),
                demand=case["demand_inr"], diesel=float(trace.dg_kw.sum()),
                peak=float(trace.discharge_kw[peak & ~trace.outage].sum()))


def _charges(data, exports, policy, t):
    """Monthly INR at unit multipliers, before applying monthly bill floors."""
    base = t["base_import_inr_kwh"]
    if policy == "ci_tod_kva":
        return data["industrial"], exports * t["export_inr_kwh"]
    if policy == "tod_only":
        return data["tod"], exports * base * (1 - t["tod_solar_discount"])
    if policy == "net_billing":
        return data["imports"] * base, exports * t["export_net_billing_inr_kwh"]
    # Bank kWh first. Only December surplus is sensitive to the export price.
    charges, credits = np.zeros(12), np.zeros(12)
    bank = 0.0
    for i, net in enumerate(data["imports"] - exports):
        charges[i], bank = twin.settle_bank(i + 1, net, bank, base, 0.)
    credits[-1] = bank * t["export_net_billing_inr_kwh"]
    return charges, credits


def _bill(data, charges, p):
    imports, exports = charges
    energy = imports * p.import_mult - exports * p.export_mult
    if p.policy != "net_metering":
        energy = np.maximum(0, energy)
    return float(energy.sum() + data["demand"] * p.demand_mult + data["diesel"] * p.diesel_inr_kwh)


SURFACES = {
    "A": ("pack_subsidy", "import_mult"),
    "B": ("pack_mult", "export_mult"),
    "C": ("discount_rate", "battery_benefit_degradation"),
    "D": ("dispatch_inr_kwh", "pack_subsidy"),
}


class Sensitivity:
    """One fixed physical design. Build a new instance for any dispatch change."""

    def __init__(self, req: TwinRequest, *, cyclic=True, assumptions=None):
        start = perf_counter()
        self._request_type = type(req)
        req = self._request_type.model_validate(req.model_dump())
        if req.batt_kwh and not req.pv_kwp:
            raise ValueError("PV required for battery recharge")
        self._site = req.model_dump()
        self._cyclic = cyclic
        self._assumptions_override = assumptions
        self.industry = req.sector == "industry"
        if self.industry and (req.include_backup_credit or req.include_dispatch_pay):
            raise ValueError("Legacy residential incentives unavailable")
        self.capacity = req.batt_kwh
        self._tariff = t = deepcopy(twin.TARIFFS[req.sector][req.city])
        self.physics_runs = 0
        self.boundary = []

        def counted(*args, **kwargs):
            self.physics_runs += 1
            return run_physics(*args, **kwargs)

        def runner(design, **kwargs):
            if cyclic and design.batt_kwh:
                annual, trace, self.boundary = periodic_run(design, counted)
                return annual, trace
            return counted(design, **kwargs)

        cases, traces = matched_cases(req, runner=runner)
        self._data = tuple(_monthly(traces[k], t, case) for k, case in cases.items())
        self._case = c = cases["solar_plus_battery"]
        self.prices = Prices(
            policy=req.policy_regime, diesel_inr_kwh=t.get("dg_cost_inr_kwh", 0),
            pack_subsidy=req.subsidy_pct,
            backup_inr=max(0., c["pack_inr"] * (1 - req.subsidy_pct)
                           + c["installation_inr"] - c["battery_net_inr"]) if req.include_backup_credit else 0.,
            dispatch_inr_kwh=t["dispatch_payment_inr_kwh"] * t["homeowner_dispatch_share"]
            if req.include_dispatch_pay else 0.)
        self.assumptions = assumptions or FinanceAssumptions(
            pv_degradation=twin.CATALOG["panels"][req.panel_key]["annual_degradation"])
        self.policies = ("ci_tod_kva",) if self.industry else ("net_billing", "net_metering", "tod_only")
        self._charges = {}
        for policy in self.policies:
            grid, solar, both = self._data
            self._charges[policy] = tuple(
                _charges(d, e["exports"], policy, t)
                for d, e in ((grid, grid), (solar, solar), (both, both), (solar, both)))
        self.setup_seconds = perf_counter() - start

    def with_design(self, **site_changes):
        """Resimulate physical changes. Use evaluate(policy=...) for price-only changes."""
        unknown = site_changes.keys() - self._site.keys()
        if unknown:
            raise ValueError(f"Unknown site fields {unknown}")
        req = self._request_type(**{**self._site, **site_changes})
        return Sensitivity(req, cyclic=self._cyclic, assumptions=self._assumptions_override)

    def parameters(self, changes):
        updates = dict(changes)
        financial = {k: updates.pop(k) for k in vars(self.assumptions) if k in updates}
        if any(type(v) is not int for k, v in financial.items() if k in ("horizon_yr", "loan_yr")):
            raise ValueError("Year counts must be integers")
        unknown = updates.keys() - vars(self.prices).keys()
        if unknown:
            raise ValueError(f"Unsupported sweep parameters {unknown}. Rebuild for physical changes.")
        p = replace(self.prices, **updates)
        if p.policy not in self.policies:
            raise ValueError("Policy incompatible with sector")
        if self.industry and p.backup_inr:
            raise Infeasible("Residential backup credit only")
        return p, replace(self.assumptions, **financial)

    def evaluate(self, **changes):
        """Price one scenario without dispatch changes. Rate fields use fractions."""
        p, a = self.parameters(changes)
        c = self._case
        pack = c["pack_inr"] * p.pack_mult
        bos = c["installation_inr"]
        installed = pack + bos
        support = pack * p.pack_subsidy
        pv = c["pv_gross_inr"] * p.pv_mult
        if p.pv_subsidy_inr > pv or support + p.backup_inr > installed:
            raise Infeasible("Support exceeds eligible investment")
        if (not self.capacity and p.battery_om_inr_yr) or (not c["pv_gross_inr"] and p.pv_om_inr_yr):
            raise Infeasible("Maintenance requires installed equipment")
        replacement = pack if p.replacement_mult is None else c["pack_inr"] * p.replacement_mult
        _, solar, both = self._data
        bills = [_bill(d, amounts, p) for d, amounts in
                 zip((*self._data, solar), self._charges[p.policy], strict=True)]
        g, s, b, counterfactual = bills
        eligible = both["peak"] * p.eligible_fraction
        dispatch = eligible * p.dispatch_inr_kwh
        subscription = c["subscription_inr"]
        r = evaluate_incremental_finance(
            pv_capex_inr=pv - p.pv_subsidy_inr, battery_capex_inr=installed,
            pv_annual_saving_inr=g - s, battery_annual_saving_inr=s - b,
            battery_life_yr=c["battery_life_yr"] or 1,
            replacement_pack_cost_inr=replacement,
            annual_battery_discharge_kwh=c["discharge_kwh"],
            annual_charging_opportunity_cost_inr=max(0., counterfactual - s),
            annual_dispatch_revenue_inr=dispatch, battery_subsidy_inr=support,
            backup_credit_inr=p.backup_inr, pv_om_inr_yr=p.pv_om_inr_yr,
            battery_om_inr_yr=subscription + p.battery_om_inr_yr, assumptions=a)
        inc = r["incremental_battery"]
        life = r["metadata"]["replacement_interval_yr"] if self.capacity else None
        r["metadata"]["replacement_interval_yr"] = life
        r["metadata"].update(dispatch_mode="illustrative_peak_discharge", illustrative=True, cyclic=bool(self.boundary),
                             tariff_version=twin.TARIFFS["version"], prices=vars(p).copy())
        inc.update(gross_capex_inr=installed, annual_saving_inr=s - b + dispatch - subscription,
                   eligible_kwh=eligible, discharge_kwh=c["discharge_kwh"],
                   viable=bool(self.capacity and inc["npv_inr"] >= -1e-6),
                   before_replacement=(inc["payback_yr"] is not None and inc["payback_yr"] < life)
                   if life and life < a.horizon_yr else None,
                   discounted_recovery=inc["discounted_payback_yr"] is not None if self.capacity else None)
        r["capital"] = dict(pack_inr=pack, bos_inr=bos, installed_inr=installed,
                            pack_subsidy_inr=support, net_battery_inr=inc["initial_investment_inr"],
                            replacement_pack_inr=replacement, gross_pv_inr=pv,
                            net_pv_inr=pv - p.pv_subsidy_inr)
        r["annual"] = dict(grid_bill=g, solar_bill=s, combined_bill=b,
                           diesel_saving=(solar["diesel"] - both["diesel"]) * p.diesel_inr_kwh,
                           demand_saving=(solar["demand"] - both["demand"]) * p.demand_mult,
                           subscription=subscription, dispatch=dispatch)
        return r

    @staticmethod
    def coordinated_service(service, terms, *, prices=None, assumptions=None):
        """Separate fleet valuation. Never assign fleet receipts to a TwinRequest."""
        from src.vpp_finance import settle
        return settle(service, terms, prices=prices, assumptions=assumptions)

    def compare_policies(self, **changes):
        return {policy: self.evaluate(policy=policy, **changes) for policy in self.policies}

    def surface(self, kind, x, y, **fixed):
        """Explicit axes in SURFACES order. Up to 4,096 evaluations per call."""
        start = perf_counter()
        runs = self.physics_runs
        a, b = SURFACES[kind]
        if not (1 <= len(x) * len(y) <= 4096):
            raise ValueError("Grid must contain 1–4096 points")
        points = []
        for u in x:
            for v in y:
                params = {**fixed, a: float(u), b: float(v)}
                try:
                    r = self.evaluate(**params)
                except Infeasible as exc:
                    points.append(dict(parameters=params, feasible=False, reason=str(exc),
                                       **{k: None for k in POINT_FIELDS},
                                       combined_npv_inr=None, solar_npv_inr=None))
                    continue
                inc = r["incremental_battery"]
                points.append(dict(parameters=params, feasible=True, has_storage=bool(self.capacity),
                                   has_eligible_energy=inc["eligible_kwh"] > 0,
                                   **{k: inc[k] for k in POINT_FIELDS},
                                   combined_npv_inr=r["solar_plus_battery"]["npv_inr"],
                                   solar_npv_inr=r["solar_only"]["npv_inr"]))
        return dict(axes=(a, b), points=points, seconds=perf_counter() - start,
                    setup_physics_runs=self.physics_runs, additional_physics_runs=self.physics_runs - runs)


POINT_FIELDS = ("npv_inr", "annual_saving_inr", "lcos_inr_kwh", "payback_yr",
                "discounted_payback_yr", "viable", "irr_pct", "first_year_emi_neutral",
                "before_replacement", "discounted_recovery")
