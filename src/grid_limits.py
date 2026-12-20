"""Residential dispatch bounds and hourly balanced AC checks on the V4.1 circuit."""
import numpy as np
from pydantic import Field

from src.distribution import BASE, BRANCHES
from src.finance_api import Model
from src.workload import checkpoint


class Limits(Model):
    low_pu: float = Field(.95, ge=.8, lt=1)
    high_pu: float = Field(1.05, gt=1, le=1.2)
    line_pct: float = Field(100., gt=0, le=100)
    transformer_pct: float = Field(100., gt=0, le=100)
    import_mw: float = Field(63., gt=0, le=1000)
    export_mw: float = Field(63., ge=0, le=1000)
    margin_pct: float = Field(5., ge=0, le=15)


Z = np.array([b[1] for b in BRANCHES])[:, None]
RATING = np.array([b[2] for b in BRANCHES])[:, None]
# Downstream share of controllable residential P at each branch.
SHARE = np.array([1., 1., .4, 0., 0.])[:, None]


def loads(gross, net, hour):
    """Same MW+jMVAr as distribution.snapshot. PV and storage at unity PF."""
    def pq(p, pf):
        return p*(1+1j*np.sqrt(pf**-2-1))
    res = net+1j*pq(gross, .97).imag
    shop = pq(np.where((hour >= 8) & (hour < 20), 1.5, .375), .95)
    plant = pq(2.3, .94)+pq(.7*((hour >= 18) & (hour < 23)), .99)
    return np.array([np.zeros_like(res), .6*res, .4*res, shop, plant])


def upstream(x):
    out = x.copy()
    for i in range(len(BRANCHES)-1, -1, -1):
        parent = BRANCHES[i][0]
        if parent:
            out[parent-1] += out[i]
    return out


def downstream(drop):
    out = 1-drop
    for i, (parent, _, _) in enumerate(BRANCHES):
        if parent:
            out[i] += out[parent-1]-1
    return out


def envelope(gross, hour, limits):
    """Intersect nominal-current circles, LinDistFlow voltages and P limits in MW."""
    base = upstream(loads(gross, 0., hour))
    margin = limits.margin_pct/100
    rating = RATING*np.array([limits.transformer_pct]+[limits.line_pct]*4)[:, None]/100
    circle = (rating*(1-margin))**2-base.imag**2
    room = np.sqrt(np.maximum(circle, 0.))
    v0 = downstream((Z*base.conj()).real/BASE)
    slope = 1-downstream(Z.real*SHARE/BASE)
    lo = np.maximum.reduce([((-room[:3]-base.real[:3])/SHARE[:3]).max(axis=0),
                            ((v0-limits.high_pu)/slope).max(axis=0),
                            -limits.export_mw-base.real[0]])
    hi = np.minimum.reduce([((room[:3]-base.real[:3])/SHARE[:3]).min(axis=0),
                            ((v0-limits.low_pu)/slope).min(axis=0),
                            limits.import_mw*(1-margin)-base.real[0]])
    impossible = ((circle < 0).any(axis=0) | (np.abs(base.real[3:]) > room[3:]).any(axis=0)
                  | (lo > hi))
    return lo, hi, impossible


def ac(s):
    """Vectorized independent hourly backward/forward sweeps with failure masks."""
    v = np.ones_like(s)
    good = np.ones(s.shape[1], bool)
    for iteration in range(1, 81):
        good &= (np.abs(v) >= .2).all(axis=0)
        current = upstream((s/BASE/np.where(good, v, 1)).conj())
        new = downstream(Z*current)
        delta = np.abs(new-v).max(axis=0)
        v = new
        if np.all((delta < 1e-11) | ~good):
            break
    losses = (np.abs(current)**2*Z).sum(axis=0)*BASE
    grid = current[0].conj()*BASE
    residual = np.abs(grid-losses-s.sum(axis=0))
    good &= (delta < 1e-11) & (residual <= 1e-6) & (np.abs(v) >= .2).all(axis=0)
    return good, np.abs(v), np.abs(current)*BASE*100/RATING, grid, losses, residual, iteration


def verify(fleet, run, limits):
    checkpoint("Verifying every hour with balanced AC sweeps")
    s = loads(run["load_kw"]/1000, run["feeder_kw"]/1000, fleet.index.hour.to_numpy())
    ok, v, loading, grid, loss, error, iterations = ac(s)
    nominal = upstream(s)
    linear = downstream((Z*nominal.conj()).real/BASE)
    approx_loading = np.abs(nominal)*100/RATING
    voltage = ((v < limits.low_pu) | (v > limits.high_pu)).any(axis=0)
    line = (loading[1:] > limits.line_pct).any(axis=0)
    transformer = loading[0] > limits.transformer_pct
    reverse = grid.real < -1e-8
    imp = grid.real > limits.import_mw+1e-8
    exp = grid.real < -limits.export_mw-1e-8
    failed = ~ok | voltage | line | transformer | imp | exp

    def count(mask):
        return int(np.sum(mask & ok))

    def extreme(x, op=np.max):
        return float(op(x[..., ok])) if ok.any() else None

    return dict(hours=len(ok), failed_solves=int((~ok).sum()), max_sweeps=iterations,
                feasible=not failed.any(), violation_hours=int(failed.sum()),
                first_failure=str(fleet.index[np.argmax(failed)]) if failed.any() else None,
                min_pu=extreme(v, np.min), max_pu=extreme(v), voltage_hours=count(voltage),
                max_line_pct=extreme(loading[1:]), max_transformer_pct=extreme(loading[0]),
                line_hours=count(line), transformer_hours=count(transformer), reverse_hours=count(reverse),
                import_limit_hours=count(imp), export_limit_hours=count(exp),
                max_grid_mw=extreme(grid.real), max_abs_mvar=extreme(abs(grid.imag)),
                losses_mwh=float(loss.real.sum()) if ok.all() else None, residual_mva=extreme(error),
                linear_voltage_error_pu=extreme(abs(linear-v)),
                linear_loading_error_pp=extreme(abs(approx_loading-loading)))
