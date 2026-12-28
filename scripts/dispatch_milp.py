"""Short horizon perfect information benchmark. One account per MILP."""
import json
import subprocess
from pathlib import Path
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix
from src.distribution import BASE, solve


def optimize(day, ids, flexible=False, allow_import=True):
    c,k=day['c'],day['pack']
    bs=[c['nodes'][i] for i in ids]
    rows=[[hour[i] for i in ids] for hour in day['rows']]
    costs,upper,integer=[],[],[]
    rr,cc,v,low,high=[],[],[],[],[]
    def var(bound,cost=0,binary=False):
        costs.append(cost)
        upper.append(bound)
        integer.append(int(binary))
        return len(costs)-1
    def constraint(items,lo,hi):
        for j,w in items:
            rr.append(len(low));cc.append(j);v.append(w)
        low.append(lo);high.append(hi)
    def equal(items,y):
        constraint(items,y,y)
    peak=var(c['transformer']*.95,c['demand']/.95)
    tasks={}
    if flexible:
        for i,b in enumerate(bs):
            amount=rows[b['end']-1][i]['task']
            if amount:
                tasks[i]={h:var(1,binary=True) for h in range(b['start'],b['end'])}
                equal([(j,1) for j in tasks[i].values()],1)
    dispatch=[]
    previous={}
    # At fixed module power the equilibrium temperature bounds all RC steps.
    # Use a conservative bound below derating, even at hottest daily ambient.
    max_c=k['v_nom']/(5120)*np.sqrt(max(0,k['t_derate_start_c']-max(day['temps']))/
                                     (k['rint_ohm']*k['rth_k_per_w']))
    for h,xs in enumerate(rows):
        net=sum(x['demand']-x['pv'] for x in xs)
        g=var(c['transformer']*.95,c['rate'])
        e=var(c['exportLimit'])
        constraint([(g,1),(peak,-1)],-np.inf,0)
        balance=[(g,-1),(e,1)]
        outgoing=[(e,-1)]
        actions=[]
        for i,(b,x) in enumerate(zip(bs,xs,strict=True)):
            feeder=.95*b['feeder']
            p=var(feeder)
            n=var(feeder)
            spill=var(x['pv'])
            charge=discharge=None
            row=[(p,1),(n,-1),(spill,-1)]
            load=x['demand']-x['pv']
            if i in tasks:
                amount=rows[b['end']-1][i]['task']
                if h==b['end']-1:
                    load-=amount
                if h in tasks[i]:
                    row.append((tasks[i][h],-amount))
            if b['capacity']:
                cap=min(b['power'],b['capacity']*min(max_c,k['max_c_rate']))*b['available']
                charge=var(cap if allow_import or net<0 else 0)
                discharge=var(cap,k['pack_capex_inr_per_kwh']/k['rated_cycles']/b['etaOut'])
                on=var(1,binary=True)
                constraint([(charge,1),(on,-cap)],-np.inf,0)
                constraint([(discharge,1),(on,cap)],-np.inf,cap)
                soc=var(0 if h==23 else b['capacity']*(1-b['reserve']))
                transition=[(soc,1),(charge,-b['etaIn']),(discharge,1/b['etaOut'])]
                if h:
                    transition.append((previous[i],-1))
                equal(transition,0)
                previous[i]=soc
                row.extend([(charge,-1),(discharge,1)])
            equal(row,load)
            balance.extend([(p,1),(n,-1)])
            outgoing.append((n,1))
            actions.append((charge,discharge,spill))
        if not allow_import:
            constraint([(a,1) for a,_,_ in actions if a is not None],0,max(0,-net))
        equal(balance,0)
        constraint(outgoing,0,c['transfer'])
        dispatch.append((g,actions))
    matrix=coo_matrix((v,(rr,cc)),shape=(len(low),len(costs))).tocsc()
    sol=milp(costs,integrality=integer,bounds=Bounds(0,upper),
             constraints=LinearConstraint(matrix,low,high),
             options={'mip_rel_gap':1e-8,'time_limit':30})
    if not sol.success:
        raise RuntimeError(sol.message)
    y=sol.x
    ledger=[]
    branches=[(0,complex(.01,.05)*BASE/5,5.)]+[(1,complex(.08,.06)*BASE/121,3.)]*len(ids)
    for h,(g,actions) in enumerate(dispatch):
        pq=[0j];charge=discharge=0.
        for i,(a,b,s) in enumerate(actions):
            demand=rows[h][i]['demand']
            if i in tasks:
                origin=bs[i]['end']-1
                demand+=rows[origin][i]['task']*((y[tasks[i][h]] if h in tasks[i] else 0)-int(h==origin))
            delta=0
            if a is not None:
                charge+=y[a];discharge+=y[b];delta=y[a]-y[b]
                assert y[a]*y[b]<1e-6
            pq.append(complex(demand-rows[h][i]['pv']+y[s]+delta,demand*np.sqrt(1/.95**2-1))/1000)
        ac=solve(pq,branches)
        assert ac['converged'] and ac['grid_mw']>=-1e-8
        assert min(ac['voltage_pu'])>=.95 and max(ac['voltage_pu'])<=1.05
        assert max(f['loading_pct'] for f in ac['flows'])<=100
        assert abs(sum(pq).real*1000-y[g])<1e-5
        ledger.append(dict(grid=y[g],ac=1000*ac['grid_mw'],charge=charge,discharge=discharge))
    return dict(account=bs[0]['account'],objective=sol.fun,gap=getattr(sol,'mip_gap',None),
                peak=y[peak],hours=ledger,chargeC=max_c)


def main():
    out={}
    for record in subprocess.check_output(['node','scripts/benchmark_day.mjs']).splitlines():
        day=json.loads(record)
        nodes=day['c']['nodes']
        groups=[[i for i,b in enumerate(nodes) if b['account']==a] for a in sorted({b['account'] for b in nodes})]
        for case in ('surplus','precharge','tasks'):
            rows=[optimize(day,ids,case=='tasks',case!='surplus') for ids in groups]
            peak=max(sum(r['hours'][h]['ac'] for r in rows) for h in range(24))
            out[day['key']+'-'+case]=dict(date=day['date'],acPeak=peak,accounts=rows)
            print(day['key'],case,peak)
    Path('reports/v4_4/investigation/milp.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    main()
