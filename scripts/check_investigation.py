"""Rebuild investment deltas from AC meter samples and check matched ledgers."""
import json
from pathlib import Path
from math import isclose

ROOT=Path("reports/v4_4/investigation")
AF=sum(1/1.08**year for year in range(1,12))


def read(key):
    return json.loads((ROOT/(key+'.json')).read_text())


def close(x,y):
    assert isclose(x,y,abs_tol=.001), (x,y)


def delta(a,b):
    capital=b['capex']-a['capex']
    saving=a['bill']-b['bill']
    replacement=b['replacementPV']-a['replacementPV']
    ceiling=(AF*saving-replacement)/(1+.01*AF)
    npv=(ceiling-capital)*(1+.01*AF)
    close(npv,b['npv']-a['npv'])
    return dict(bill_reduction=saving,capital=capital,incremental_npv=npv,
        ceiling_inr=ceiling,break_even_annual_inr=(capital*(1+.01*AF)+replacement)/AF,
        peak_cut_kw=a['peak']-b['peak'],imports_avoided=a['grid']-b['grid'])


def main():
    ac=read('independent-ac')
    assert len(ac)==38
    report={}
    for site in ('iitgn','north'):
        r=read(site+'-annual')
        d=read(site+'-days')
        for name,x in r.items():
            close(x['grid']+x['pv']+x['discharge'],x['demand']+x['spill']+x['loss']+x['export']+x['charge'])
            close(x['charge']*.93,x['discharge'])
            assert x['miss']==0 and not x['flags'] and x['ok']
            close(x['grid']*7+sum(sum(a['peaks']) for a in x['accounts'])*400/.95,x['bill'])
            if site+'-'+name in ac:
                check=ac[site+'-'+name]
                assert check['excess']==0 and check['overload']==0
                close(check['bill'],x['bill'])
                close(check['imports'],x['grid'])
                close(check['peak'],x['peak'])
            if name in ('B','D','J','P','V','U','G','Q','O','L','H','S','localPeak','peakPolicy'):
                close(x['pv'],r['C']['pv'])
                close(x['demand'],r['C']['demand'])
                if name!='S':
                    close(d[name][-1]['stored'],d['B'][-1]['stored'])
        rows=read(site+'-surface')
        for z in rows:
            for k in ('V','P','G','Q','B'):
                x=z[k]
                close(x['demand'],z['B']['demand'])
                close(x['pv'],z['B']['pv'])
                close(x['savings'],z['baseline']['bill']-x['bill'])
        pairs=['A-C','C-B','B-D','V-P','L-G','U-Q','C-Q','C-P','C-G','C-O','C-H',
               'A-existingTasks','A-existingIdle','existingLocal-existingJoint','localPeak-peakPolicy']
        if site=='north':
            pairs.append('P-hypothetical')
        report[site]={pair:delta(*(r[n] for n in pair.split('-'))) for pair in pairs}
    (ROOT/'economics.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
