"""OR extras: naive baseline vs MILP, Erlang-C charger count, battery LP under flat vs TOU tariff, rollout phasing, best-site NPV ranking."""
import numpy as np, pandas as pd, pickle, json, sys, math, warnings, copy
from scipy.optimize import milp, LinearConstraint, Bounds, linprog
from scipy.sparse import lil_matrix, csr_matrix
sys.path.insert(0,"scripts"); from model_lib import *
warnings.filterwarnings("ignore")
P="data/processed/"
Z=pickle.load(open(P+"solutions.pkl","rb")); C=Z["C"]; R=Z["R"]; cells=Z["cells"]; best=Z["best"]
cx=cells[["x","y"]].values; res={}
pv,hod=load_pv(); PV_REF=pv.sum()
# ---- 1. naive baseline: rank by population within 3 km, build tier M at top sites under same budget; then optimal assignment (LP) of served demand
def assign(cids,tiers):
    idx={c:i for i,c in enumerate(cids)}; xv=[]
    for c in cids:
        r=C[C.cid==c].iloc[0]; d=np.hypot(cx[:,0]-r.x,cx[:,1]-r.y)
        for j in np.where(d<=3500)[0]:
            if R[j]>0: xv.append((idx[c],j,math.exp(-d[j]/1500)*r.acc))
    n=len(xv); capv=np.array([TIERS[t]["cap_kwh"] for t in tiers])
    cvec=-np.array([a for _,_,a in xv]); M=lil_matrix((len(cids)+len(cells),n)); ub=np.r_[capv,R]
    for k,(s,j,a) in enumerate(xv): M[s,k]=1; M[len(cids)+j,k]=1
    r=linprog(cvec,A_ub=csr_matrix(M),b_ub=ub,bounds=(0,None),method="highs")
    srv=np.zeros(len(cids)); 
    for k,(s,j,a) in enumerate(xv): srv[s]+=r.x[k]
    return srv
out=[]
sol=Z["sols"]
for b in (2,5,8,12):
    m=sol[("coverage",b)]; 
    cpx=best[(best.tier=="M")].set_index("cid").capex
    pool=C.sort_values("pop_3km",ascending=False); chosen=[];spent=0
    for r in pool.itertuples():
        if r.cid in cpx.index and spent+cpx[r.cid]<=b*1e6: chosen.append(r.cid); spent+=cpx[r.cid]
    srv=assign(chosen,["M"]*len(chosen))
    out.append(dict(budget_musd=b,milp_sites=len(m),milp_served=float(m.served.sum()),naive_sites=len(chosen),naive_served=float(srv.sum()),uplift_pct=float((m.served.sum()/srv.sum()-1)*100)))
    print(out[-1])
res["baseline"]=out
# ---- 2. Erlang-C: DC chargers needed at peak hour so that P(wait)<=20%  (M/M/c, mean DC session 35 min, 45 kWh/session)
def erlang_c(c,a):
    if a>=c: return 1.0
    s=sum(a**k/math.factorial(k) for k in range(c)); t=a**c/math.factorial(c)*c/(c-a); return t/(s+t)
def need_c(kwh_day,dc_share=0.7,sess_kwh=30,sess_min=35,pk=0.08,target=0.2):
    sessions_peak=kwh_day*dc_share/sess_kwh*pk*1.0   # per hour in peak hour (shape peak 8% of daily)
    a=sessions_peak*sess_min/60
    c=max(1,math.ceil(a)+0)
    while erlang_c(c,a)>target: c+=1
    return c,a
q=[]
for t,T in TIERS.items():
    for u in (0.3,0.6,1.0):
        c,a=need_c(u*T["cap_kwh"]); q.append(dict(tier=t,utilisation=u,dc_installed=T["dc"],dc_needed_for_20pct_wait=c,offered_load_erlangs=round(a,2)))
res["erlang"]=q; print(pd.DataFrame(q).to_string())
# ---- 3. battery dispatch LP under flat vs TOU tariffs (representative M-tier hospital site, 150 kWp canopy, 250 kWh) - Metlen-style
site=dict(kwp=150,batt=250,L=532.0,host="hospital")
def day_lp(day,price_buy,kwp,batt,L,host,eta=0.92):
    s=slice(day*24,(day+1)*24); p=pv[s]*kwp; ev=L*EV_SHAPE; hl=HOST_PROF[host]; load=ev+hl
    # vars per h: grid g, charge c, discharge d, soc e ; min sum price*g ; g+p_used+d = load+c ; PV spill allowed (p_used<=p)
    n=24; # x=[g(24),c(24),d(24),e(24),pu(24)]
    cost=np.r_[price_buy,np.zeros(4*n)]
    Aeq=np.zeros((2*n,5*n)); beq=np.zeros(2*n)
    for h in range(n):
        Aeq[h,h]=1;Aeq[h,2*n+h]=.98;Aeq[h,4*n+h]=1;Aeq[h,n+h]=-1;beq[h]=load[h]
        Aeq[n+h,3*n+h]=1;Aeq[n+h,n+h]=-eta;Aeq[n+h,2*n+h]=1/.98
        if h>0: Aeq[n+h,3*n+h-1]=-1
        beq[n+h]=0
    bounds=[(0,None)]*n+[(0,batt/2)]*n+[(0,batt/2)]*n+[(0,batt)]*n+[(0,p[h]) for h in range(n)]
    r=linprog(cost,A_eq=Aeq,b_eq=beq,bounds=bounds,method="highs"); return r.fun if r.status==0 else np.nan
def annual_cost(price,batt,days=range(0,365,5)):
    return sum(day_lp(d,price,site["kwp"],batt,site["L"],site["host"]) for d in days)*365/len(list(days))
flat=np.full(24,A["grid_cost"]); tou=flat.copy(); tou[18:23]=A["grid_cost"]*2.0; tou[0:6]=A["grid_cost"]*0.5   # ILLUSTRATIVE TOU (Egypt has no commercial TOU for this class today)
bt=[]
for name,price in((f"flat {A['grid_cost']} EGP",flat),("illustrative TOU 0.5x night / 2x 18-23h",tou)):
    c0=annual_cost(price,0.0); c1=annual_cost(price,250.0)
    sav=(c0-c1)/A["fx"]; bt.append(dict(tariff=name,grid_cost_no_batt_usd=c0/A["fx"],saving_usd_yr=sav,batt_capex_usd=250*A["capex_kwh"],simple_payback_yr=250*A["capex_kwh"]/sav if sav>0 else None))
    print(bt[-1])
res["battery_lp"]=bt
# ---- 4. rollout phasing of the $12M max-coverage portfolio: 3 phases (2027,2028,2029) by NPV-per-capex ranking, budget per phase = 1/3
sel=sol[("coverage",12)].copy(); sel["rank"]=(sel.served/sel.capex).rank(ascending=False)
sel=sel.sort_values("rank"); sel["phase"]=np.minimum(3,1+(sel.capex.cumsum()//(sel.capex.sum()/3)).astype(int)); res["phasing"]=sel.groupby("phase").agg(sites=("cid","count"),capex=("capex","sum"),served=("served","sum")).reset_index().to_dict("records")
print(res["phasing"])
sel[["cid","phase"]].to_json("web/data/phasing_12M.json",orient="records")
# ---- 5. which sites break even first? NPV at 60% utilisation across ALL option rows, by type/tier
from importlib import import_module
import numpy as np
rows=[]
for r in best.itertuples():
    L=0.6*r.cap_kwh
    rows.append(dict(cid=r.cid,tier=r.tier,host=r.host,capex=r.capex,score=r.score,nosolar_score=r.nosolar_score,margin=r.margin,Ld=r.Ld))
b=pd.DataFrame(rows); 
g=b.groupby(["host","tier"]).agg(n=("cid","count"),npv_solar=("score","median"),npv_nosolar=("nosolar_score","median"),capex=("capex","median"),margin=("margin","median")).round(0).reset_index()
res["type_tier_npv"]=g.to_dict("records"); print(g.to_string())
json.dump(res,open("web/data/or_extras.json","w"),indent=1,default=float)
