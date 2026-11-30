"""Demand model -> candidate configs (hourly dispatch) -> MILP siting across budgets -> full financials. Outputs data/processed/*.json + web/data/*"""
import numpy as np, pandas as pd, geopandas as gpd, json, os, sys, time, warnings
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix, csr_matrix
sys.path.insert(0,"scripts"); from model_lib import *
warnings.filterwarnings("ignore")
P="data/processed/"; U=32636
cells=gpd.read_parquet(P+"cells.parquet").to_crs(U); cells["x"]=cells.geometry.centroid.x; cells["y"]=cells.geometry.centroid.y
chg=gpd.read_parquet(P+"chargers_all.parquet").to_crs(U)
C=pd.read_parquet(P+"candidates_raw.parquet")
# measured lot areas (satellite imagery), optional: cid,lot_m2,source
if os.path.exists(P+"lots_satellite.csv"):
    ls=pd.read_csv(P+"lots_satellite.csv").drop_duplicates("cid").set_index("cid"); m=C.cid.isin(ls.index)
    C.loc[m,"lot_m2"]=C.loc[m,"cid"].map(ls.lot_m2).values; C.loc[m,"lot_src"]="satellite"; print("satellite lots applied",int(m.sum()))
# TomTom flow: daytime snapshot (06_tomtom_flow.py) where present, else the older night snapshot; sites in neither stay empty (shown as n/a)
fl=json.load(open("data/raw/tomtom/flow_cache.json")) if os.path.exists("data/raw/tomtom/flow_cache.json") else {}
if os.path.exists("data/raw/tomtom/flow_cache_day.json"):
    fd=json.load(open("data/raw/tomtom/flow_cache_day.json")); FLOW_META=fd.pop("_meta",{}); fl.update({k:v for k,v in fd.items() if "err" not in v})
else: FLOW_META={}
C["tt_src"]=C.cid.map(lambda k:"day" if (os.path.exists("data/raw/tomtom/flow_cache_day.json") and k in fd and "err" not in fd[k]) else ("night" if k in fl and "err" not in fl[k] else None))
C["tt_frc"]=C.cid.map(lambda k:fl.get(k,{}).get("frc")); C["tt_free_kmh"]=C.cid.map(lambda k:fl.get(k,{}).get("freeFlowSpeed")); C["tt_cur_kmh"]=C.cid.map(lambda k:fl.get(k,{}).get("currentSpeed"))
C["tt_ratio"]=C.tt_cur_kmh/C.tt_free_kmh
pvg=pd.read_csv(P+"pvgis_yield_grid.csv")
C["pv_kwh_kwp"]=[pvg.iloc[((pvg.lat-a)**2+(pvg.lon-b)**2).argmin()].kwh_kwp for a,b in zip(C.lat,C.lon)]
pv,hod=load_pv(); PV_REF=pv.sum()
# ---------- demand
def build_demand(scn_mult=7.5,mode="blend"):
    act=cells.activity.values; pop=cells["pop"].values
    if mode=="blend": w=act*np.sqrt(pop+1)
    elif mode=="pop": w=pop
    else: w=act
    w=w/w.sum(); total=A["fleet_now"]*scn_mult*A["kwh_ev_day"]
    return w*total, total
D,total2030=build_demand()
EXIST_UTIL=0.10
# existing supply (competition): each charger delivers kW*24*0.15 kWh/day spread over cells within 3 km (distance-decay weights x demand)
cx=cells[["x","y"]].values; S=np.zeros(len(cells))
for g,kw in zip(chg.geometry,chg.kw):
    d=np.hypot(cx[:,0]-g.x,cx[:,1]-g.y); m=d<3000
    if m.sum()==0: continue
    w=np.exp(-d[m]/1500)*D[m]; 
    if w.sum()==0: continue
    S[m]+=kw*24*EXIST_UTIL*w/w.sum()
R=np.maximum(0,D-S)
print(f"2030 demand {D.sum():.0f} kWh/d (2026: {D.sum()/7.5*1.6:.0f}); existing supply {S.sum():.0f}; existing nameplate {chg.kw.sum()/1000:.1f} MW; residual {R.sum():.0f}")
# ---------- accessibility + reach
C["acc"]=np.clip(1.0-0.3*np.clip((C.d_main_road_m-500)/1500,0,1),0.7,1.0)*np.where(C.tt_frc.isin(["FRC0","FRC1","FRC2"]),1.1,1.0)
Cx=C[["x","y"]].values
def pairs(idx):
    out=[]
    for ii,i in enumerate(idx):
        d=np.hypot(cx[:,0]-Cx[i,0],cx[:,1]-Cx[i,1]); js=np.where(d<=3500)[0]
        out.append((js,np.exp(-d[js]/1500)*C.acc.values[i]))
    return out
allp=pairs(range(len(C))); C["reach"]=[ (a*R[js]).sum() for js,a in allp]
C[["cid","lat","lon","reach","acc","tt_src"]].to_csv(P+"reach_all.csv",index=False)   # used by 06_tomtom_flow.py to decide which sites to query
if "--reach-only" in sys.argv: sys.exit(0)
C=C.sort_values("reach",ascending=False).head(500).reset_index(drop=True); allp=pairs(range(len(C))); Cx=C[["x","y"]].values
print("preselected",len(C),"reach median",C.reach.median().round())
# ---------- configs: site x tier, choose battery option by annual margin - capex annuity
ann=(1-(1+A["disc"])**-A["years"])/A["disc"]
rows=[]; ys_arr=(C.pv_kwh_kwp/ (PV_REF)).values
cfgs=[]
for i,r in C.iterrows():
    for t,T in TIERS.items():
        kmax=min(T["maxkwp"],r.lot_m2*0.55/5.5)
        if kmax<T["minkwp"]: continue
        Ld=min(0.6*T["cap_kwh"],0.5*r.reach)
        for sf in (0.0,0.5,1.0):
          for b in (0,0.5,1.0):
            if sf==0 and b>0: continue
            cfgs.append(dict(i=i,cid=r.cid,tier=t,sf=sf,kwp=kmax*sf,batt=T["batt"]*b,Ld=Ld,host=r["type"],d_grid=r.d_grid_m,pcap=T["kw"]*0.9))
cf=pd.DataFrame(cfgs); print("configs",len(cf))
sim=simulate(cf.kwp.values,cf.batt.values,cf.Ld.values*1.0,cf.host.values,cf.pcap.values,ys_arr[cf.i.values],pv,hod)
# note: simulate expects L as kWh/day
cf["capex"]=[capex(dict(tier=r.tier,kwp=r.kwp,batt=r.batt,d_grid=r.d_grid)) for r in cf.itertuples()]
cf["margin"]=margin_year(sim,cf.capex.values)
cf["cap_kwh"]=cf.tier.map(lambda t:TIERS[t]["cap_kwh"]); cf["phi"]=phi(cf.Ld.values,cf.cap_kwh.values)
cf["tv"]=[terminal(k) for k in cf.kwp]; cf["score"]=cf.margin*cf.phi-cf.capex+cf.tv/(1+A["disc"])**A["years"]
nosol=cf[cf.sf==0].set_index(["cid","tier"])
cf_s=cf[cf.sf>0]
best=cf_s.loc[cf_s.groupby(["cid","tier"]).score.idxmax()].reset_index(drop=True)
best["nosolar_score"]=[nosol.loc[(a,b),"score"] for a,b in zip(best.cid,best.tier)]
best["nosolar_capex"]=[nosol.loc[(a,b),"capex"] for a,b in zip(best.cid,best.tier)]
best["nosolar_margin"]=[nosol.loc[(a,b),"margin"] for a,b in zip(best.cid,best.tier)]
best["cap_kwh"]=best.tier.map(lambda t:TIERS[t]["cap_kwh"])
best["unit_margin"]=best.margin/best.Ld*best.phi   # lifetime NPV USD per kWh/day of 2030 load
print("site-tier options",len(best),"share with batt>0",(best.batt>0).mean().round(2))
best.to_parquet(P+"site_tier_options.parquet")
# ---------- MILP
def solve(budget,mode):
    sites=sorted(best.cid.unique()); sidx={c:k for k,c in enumerate(sites)}
    opts=best.reset_index(drop=True); ny=len(opts)
    cinfo=C.set_index("cid")
    xv=[];  # (site k, cell j, a)
    for c in sites:
        i=int(C.index[C.cid==c][0]); js,a=allp[i]
        for j,aa in zip(js,a):
            if R[j]>0: xv.append((sidx[c],j,aa))
    nx=len(xv); N=ny+nx
    cvec=np.zeros(N)
    K=1.0
    umax=best.groupby("cid").unit_margin.max()
    for k,(s,j,a) in enumerate(xv):
        cvec[ny+k]=-(a if mode=="coverage" else umax[sites[s]]*K)
    if mode=="profit": cvec[:ny]=(opts.capex-opts.tv/(1+A["disc"])**A["years"]).values
    nrow=len(sites)*3+len(cells)+1
    M=lil_matrix((nrow,N)); lb=np.full(nrow,-np.inf); ub=np.zeros(nrow); r=0
    ysite={}
    for q,o in enumerate(opts.itertuples()): ysite.setdefault(sidx[o.cid],[]).append(q)
    xs={}; 
    for k,(s,j,a) in enumerate(xv): xs.setdefault(s,[]).append(k)
    for s in range(len(sites)):
        for q in ysite[s]: M[r,q]=1
        ub[r]=1; r+=1
        for k in xs.get(s,[]): M[r,ny+k]=1
        for q in ysite[s]: M[r,q]=-opts.cap_kwh[q]
        ub[r]=0; r+=1
        for k in xs.get(s,[]): M[r,ny+k]=-1
        for q in ysite[s]: M[r,q]=A["umin"]*opts.cap_kwh[q]
        ub[r]=0; r+=1
    cj={}
    for k,(s,j,a) in enumerate(xv): cj.setdefault(j,[]).append(k)
    for j,ks in cj.items():
        for k in ks: M[r,ny+k]=1
        ub[r]=R[j]; r+=1
    M[r,:ny]=opts.capex.values; ub[r]=budget; r+=1
    M=csr_matrix(M[:r]); 
    integ=np.r_[np.ones(ny),np.zeros(nx)]
    res=milp(cvec,constraints=LinearConstraint(M,lb[:r],ub[:r]),integrality=integ,bounds=Bounds(0,np.r_[np.ones(ny),np.full(nx,np.inf)]),options=dict(time_limit=90,mip_rel_gap=0.01))
    if res.x is None: return None
    y=res.x[:ny]>0.5; sel=opts[y].copy()
    xs_=res.x[ny:]; served={}; cov={}
    for k,(s,j,a) in enumerate(xv):
        if xs_[k]>1e-6: served[sites[s]]=served.get(sites[s],0)+xs_[k]; cov[j]=cov.get(j,0)+xs_[k]*1.0
    sel["served"]=sel.cid.map(served).fillna(0)
    return sel,xs_,xv,sites,res
BUD=[0.5,1,2,3,5,8,12,20,30]
sols={}
for mode in("coverage","profit"):
    for b in BUD:
        t0=time.time(); o=solve(b*1e6,mode)
        if o is None: print(mode,b,"infeasible"); continue
        sel=o[0]; sel['served']=pd.to_numeric(sel['served']).astype(float) if len(sel) else sel['served']; sols[(mode,b)]=sel
        if len(sel)==0: print(mode,b,'none selected'); continue
        print(f"{mode:8s} ${b:>4}M -> {len(sel):3d} sites, served {sel.served.sum():8.0f} kWh/d ({sel.served.sum()/R.sum()*100:4.1f}% of residual), capex {sel.capex.sum()/1e6:5.2f}M  {time.time()-t0:.0f}s",flush=True)
import pickle; snap=(FLOW_META.get("started","")[:16].replace("T"," ")+" EET, daytime") if FLOW_META else "night of 2026-11-29"
pickle.dump(dict(sols=sols,C=C,R=R,D=D,S=S,cells=cells,chg=chg,best=best,flow_snapshot=snap,exist_util=EXIST_UTIL),open(P+"solutions.pkl","wb"))
