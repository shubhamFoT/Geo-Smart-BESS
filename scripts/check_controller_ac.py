"""Independent AC, meter and demand-fee reconstruction from node injections."""
import json
import subprocess
from datetime import date, timedelta
from math import sqrt
from pathlib import Path
from src.distribution import BASE, solve

ROOT = Path('reports/v4_4/investigation')
MONTHS = [(date(2025, 1, 1) + timedelta(days=i//24)).month for i in range(8760)]


def verify():
    report = {}
    with subprocess.Popen(['node', 'scripts/ac_stream.mjs'], stdout=subprocess.PIPE) as proc:
        for line in proc.stdout:
            site, label, i, account, reference, p, demand = json.loads(line)
            key = site + '-' + label
            r = report.setdefault(key, dict(samples=0, reversals=0, excess=0, overload=0,
                low=1., high=1., max_loading=0., error_kw=0., imports=0., exports=0.,
                max_export=0., peaks={}, hours=[0.]*8760, loss=0.))
            branches = [(0, complex(.01,.05)*BASE/5,5.)]+[(1,complex(.08,.06)*BASE/121,3.)]*len(p)
            pq = [0j]+[complex(v, d*sqrt(1/.95**2-1))/1000 for v,d in zip(p,demand,strict=True)]
            a = solve(pq, branches)
            assert a["converged"]
            grid = a["grid_mw"]*1000
            r['samples'] += 1
            if reference is not None:
                r['error_kw'] = max(r['error_kw'], abs(reference-grid))
            r['loss'] += a['loss_mw']*1000
            r['reversals'] += int(grid < -1e-7)
            r['excess'] += int(grid < -(50 if label=='permitted' else 0)-1e-7)
            r['max_export'] = max(r['max_export'], -grid)
            r['imports'] += max(0,grid)
            r['exports'] += max(0,-grid)
            r['hours'][i] += max(0,grid)
            month = (account, MONTHS[i])
            r['peaks'][month] = max(grid, r['peaks'].get(month,0))
            low, high = min(a['voltage_pu']), max(a['voltage_pu'])
            loading = max(b['loading_pct'] for b in a['flows'])
            r['overload'] += int(low<.95 or high>1.05 or loading>100)
            r['low'], r['high'] = min(r['low'], low), max(r['high'], high)
            r['max_loading'] = max(r['max_loading'], loading)
        assert proc.wait()==0
    assert len(report)==38
    for key,r in report.items():
        site,label=key.split('-')
        assert r['samples']==8760*(9 if site=='north' else 1)
        r['peak']=max(r.pop('hours'))
        r['bill']=7*r['imports']+400/.95*sum(r.pop('peaks').values())
        assert r['error_kw']<1e-6
        if label=='original':
            assert r['reversals']==(155 if site=='iitgn' else 2195)
        else:
            assert not r['excess'] and not r['overload']
            if label!='permitted':
                stored=json.loads((ROOT/f'{site}-annual.json').read_text())[label]
                for k in ('peak','bill'):
                    assert abs(stored[k]-r[k])<.01, (key,k,r[k],stored[k])
    (ROOT/'independent-ac.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    verify()
