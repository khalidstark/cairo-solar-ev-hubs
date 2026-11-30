"""Full ramp financials, CO2, coverage gain, sensitivity; export web data."""
import numpy as np, pandas as pd, geopandas as gpd, json, pickle, sys, os, copy, warnings
sys.path.insert(0,"scripts"); from model_lib import *
warnings.filterwarnings("ignore")
P="data/processed/"; os.makedirs("web/data",exist_ok=True)
Z=pickle.load(open(P+"solutions.pkl","rb")); sols=Z["sols"]; C=Z["C"].set_index("cid"); R=Z["R"]; D=Z["D"]; S=Z["S"]; cells=Z["cells"]; chg=Z["chg"]
pv,hod=load_pv(); PV_REF=pv.sum()
# ----- simulate unique (cid,tier,sf,batt) configs at load levels
keys=set()
for sel in sols.values():
    for r in sel.itertuples(): keys.add((r.cid,r.tier,r.sf,r.batt,r.kwp,r.d_grid,r.host))
keys=sorted(keys); LV=np.array([0.02,0.1,0.2,0.35,0.5,0.7,0.85,1.0])
rows=[]
for k in keys:
    for f in LV: rows.append((*k,f))
d=pd.DataFrame(rows,columns=["cid","tier","sf","batt","kwp","d_grid","host","f"])
d["cap_kwh"]=d.tier.map(lambda t:TIERS[t]["cap_kwh"]); d["L"]=d.f*d.cap_kwh; d["pcap"]=d.tier.map(lambda t:TIERS[t]["kw"]*0.9)
d["ys"]=d.cid.map(lambda c:C.loc[c,"pv_kwh_kwp"]/PV_REF)
sim=simulate(d.kwp.values,d.batt.values,d.L.values,d.host.values,d.pcap.values,d.ys.values,pv,hod)
for k,v in sim.items(): d["s_"+k]=v
d["capex"]=[capex(dict(tier=r.tier,kwp=r.kwp,batt=r.batt,d_grid=r.d_grid)) for r in d.itertuples()]
print("sims",len(d))
simidx={k:g.reset_index(drop=True) for k,g in d.groupby(["cid","tier","sf","batt"])}
def pack(g): return {c:g["s_"+c].values for c in("ev","pv_ev","pv_host","bat_ev","bat_host","grid_ev","host_total","pv_total","spill")}
def eval_site(r,x,Pm,loadscale=1.0,capscale=1.0):
    g=simidx[(r.cid,r.tier,r.sf,r.batt)]; cap=TIERS[r.tier]["cap_kwh"]; cpx=g.capex[0]*capscale
    cf=[-cpx]; rev_y=[]; co2=[]; kwh=[]; pvsh=[]
    for t,y in enumerate(range(2027,2027+Pm["years"]),1):
        L=min(cap,x*loadscale*Pm["mult"][y]/Pm["mult"][2030])*(1-Pm["deg"])**0  # kWh/day
        s={c:np.interp(L,g.L.values,g["s_"+c].values) for c in("ev","pv_ev","pv_host","bat_ev","bat_host","grid_ev","spill")}
        s={c:np.array([v]) for c,v in s.items()}
        m=margin_year(s,np.array([cpx]),Pm)[0]; rv=annual_econ(s,Pm)[0][0]
        pvfac=(1-Pm["deg"])**(t-1)   # PV degradation applied to PV-served share
        m-= (1-pvfac)*(s["pv_ev"][0]*Pm["grid_cost"]/Pm["fx"])*(1-Pm["host_share"])
        cf.append(m); rev_y.append(rv); kwh.append(s["ev"][0])
        pvs=(s["pv_ev"][0]+s["bat_ev"][0])/max(s["ev"][0],1e-9); pvsh.append(pvs)
        co2.append(s["ev"][0]*(Pm["ice_kg_km"]/Pm["ev_kwh_km"]-Pm["ef_grid"]*(1-pvs))/1000)  # t CO2 saved
    cf[-1]+=terminal(r.kwp,Pm)
    npv=sum(c/(1+Pm["disc"])**i for i,c in enumerate(cf))
    cum=np.cumsum(cf[:-1]+[cf[-1]-terminal(r.kwp,Pm)]); pb=next((i for i,c in enumerate(cum) if c>=0),np.nan)
    if not np.isnan(pb) and pb>0: pb=pb-1+(-cum[pb-1])/cf[pb]
    # steady-state payback at 2030 load
    return dict(capex=cpx,npv=npv,irr=irr(cf),payback=pb,cf=cf,rev=rev_y,co2=co2,kwh=kwh,pvshare=pvsh)
# ----- evaluate every solution
out={}; allsites={}
cc=cells[["x","y","pop"]].values
def covered_pop(points,R_=3000):
    m=np.zeros(len(cc),bool)
    for px,py in points: m|=np.hypot(cc[:,0]-px,cc[:,1]-py)<R_
    return m
ex=covered_pop(zip(chg.geometry.x,chg.geometry.y))
dem=D
for (mode,b),sel in sols.items():
    res=[]
    for r in sel.itertuples():
        e=eval_site(r,r.served,A)
        res.append(dict(cid=r.cid,tier=r.tier,kwp=round(r.kwp),batt=r.batt,served=round(r.served),capex=round(e["capex"]),npv=round(e["npv"]),irr=None if np.isnan(e["irr"]) else round(e["irr"],3),payback=None if np.isnan(e["payback"]) else round(e["payback"],1),co2_2030=round(e["co2"][3],1),rev_2030=round(e["rev"][3]),pv_share=round(e["pvshare"][3],2),pv_mwh=round(r.kwp*C.loc[r.cid,"pv_kwh_kwp"]/1000)))
        allsites[r.cid]=1
    df=pd.DataFrame(res)
    pts=[(C.loc[c,"x"],C.loc[c,"y"]) for c in df.cid]; new=covered_pop(pts)|ex
    tot=dict(mode=mode,budget_musd=b,n=len(df),capex=int(df.capex.sum()),kwp=int(df.kwp.sum()),batt_kwh=int(df.batt.sum()),served_kwh_day=int(df.served.sum()),
             npv=int(df.npv.sum()),co2_t_2030=round(df.co2_2030.sum()),rev_2030=int(df.rev_2030.sum()),pop_cov_before=float(cc[ex,2].sum()/cc[:,2].sum()),pop_cov_after=float(cc[new,2].sum()/cc[:,2].sum()),
             dem_cov_before=float(dem[ex].sum()/dem.sum()),dem_cov_after=float(dem[new].sum()/dem.sum()),resid_served_pct=float(df.served.sum()/R.sum()),
             npv_positive=int((df.npv>0).sum()),median_payback=float(df.payback.dropna().median()) if df.payback.notna().any() else None,
             mean_irr=float(df.irr.dropna().mean()) if df.irr.notna().any() else None)
    out[f"{mode}_{b}"]=dict(summary=tot,sites=res)
    print(f"{mode:8s} {b:>4}M n={tot['n']:3d} NPV={tot['npv']/1e6:6.2f}M +ve {tot['npv_positive']}/{tot['n']} medPB={tot['median_payback']} CO2={tot['co2_t_2030']} t  popcov {tot['pop_cov_before']:.2f}->{tot['pop_cov_after']:.2f} demcov {tot['dem_cov_before']:.2f}->{tot['dem_cov_after']:.2f}")
json.dump(out,open("web/data/solutions.json","w"))
# ----- sensitivity on the recommended portfolio (profit mode, 8M)
base=sols[("profit",8)]
def port(Pm,ls=1.0,cs=1.0,sel=base): 
    v=[eval_site(r,r.served,Pm,ls,cs) for r in sel.itertuples()]
    return sum(e["npv"] for e in v), sum(e["capex"] for e in v)
def mod(**kw): p=copy.deepcopy(A); p.update(kw); return p
b0,cap0=port(A); sens=[dict(case="Base",npv=b0,delta=0)]
cases=[("Demand -50% (slower EV adoption)",dict(),0.5,1),("Demand -25%",dict(),0.75,1),("Demand +50%",dict(),1.5,1),
 ("Supply price EGP 2.55/kWh (medium-voltage tariff)",dict(grid_cost=2.55),1,1),("Supply price EGP 3.5/kWh",dict(grid_cost=3.5),1,1),
 ("DC price -20% (price competition)",dict(price_dc=A["price_dc"]*0.8),1,1),("AC+DC price +20%",dict(price_dc=A["price_dc"]*1.2,price_ac=A["price_ac"]*1.2),1,1),
 ("Capex +30%",dict(),1,1.3),("Capex -30%",dict(),1,0.7),("Discount rate 8%",dict(disc=0.08),1,1),("Discount rate 18%",dict(disc=0.18),1,1),
 ("Host revenue share 0%",dict(host_share=0.0),1,1),("Host revenue share 25%",dict(host_share=0.25),1,1),
 ("EV fleet path 2x slower (mult halves)",dict(mult={k:1+(v-1)/2 for k,v in A["mult"].items()}),1,1),
 ("EGP depreciates, tariffs lag: fx 70, prices fixed in EGP",dict(fx=70.0),1,1)]
for n,kw,ls,cs in cases:
    v,_=port(mod(**kw),ls,cs); sens.append(dict(case=n,npv=v,delta=v-b0))
# demand-model sensitivity: re-solve? (reported only for the fixed portfolio)
json.dump(dict(base_npv=b0,base_capex=cap0,rows=sens),open("web/data/sensitivity.json","w"),indent=1)
print("\nSENS base NPV %.2fM capex %.2fM"%(b0/1e6,cap0/1e6)); [print(f"  {s['case']:55s} {s['npv']/1e6:7.2f}M ({s['delta']/1e6:+.2f})") for s in sens]
# ----- battery & solar value check on same sites
cf_all=None
rows=[]
for r in base.itertuples():
    for sf,bb in((0,0),(r.sf,0),(r.sf,TIERS[r.tier]["batt"])):
        pass
pickle.dump(dict(simidx=simidx),open(P+"_sims.pkl","wb"))
# ----- export static layers
sites=C.loc[list(allsites)].reset_index()
sites=sites[["cid","name","type","lon","lat","lot_m2","lot_src","d_grid_m","d_main_road_m","tt_frc","tt_free_kmh","tt_ratio","chg_1km","chg_3km","chg_kw_3km","pop_3km","reach","pv_kwh_kwp"]]
sites["name"]=sites.name.fillna("")
json.dump(json.loads(sites.round(3).to_json(orient="records")),open("web/data/sites.json","w"))
cw=cells.to_crs(4326); cen=cw.geometry.centroid
cj=pd.DataFrame(dict(lon=cen.x.round(4),lat=cen.y.round(4),pop=cw["pop"].round(0),d2030=np.round(D,1),resid=np.round(R,1)))
cj=cj[cj.d2030>0.2]; cj.to_json("web/data/cells.json",orient="records")
ch=chg.to_crs(4326); json.dump([dict(lon=round(g.x,5),lat=round(g.y,5),name=n,kw=round(k),src=s) for g,n,k,s in zip(ch.geometry,ch.name.fillna(""),ch.kw,ch.src)],open("web/data/existing.json","w"))
sub=gpd.read_parquet(P+"osm_power_pts.parquet"); sub=sub[sub.power.isin(["substation","plant"])]; sub["geometry"]=sub.geometry.representative_point()
json.dump([dict(lon=round(g.x,5),lat=round(g.y,5),kind=k,v=str(v)) for g,k,v in zip(sub.geometry,sub.power,sub.voltage)],open("web/data/substations.json","w"))
ln=gpd.read_parquet(P+"osm_power_lines.parquet"); ln=ln[ln.voltage.fillna("").str.contains("66000|220000|500000")]; ln["geometry"]=ln.geometry.simplify(0.0005)
ln[["voltage","geometry"]].to_file("web/data/lines.geojson",driver="GeoJSON")
json.dump(dict(flow_snapshot=Z.get("flow_snapshot"),exist_util=Z.get("exist_util"),stations_by_source=chg.src.value_counts().to_dict(),total_2030=float(D.sum()),total_2026=float(D.sum()/7.5*1.6),existing_supply=float(S.sum()),residual=float(R.sum()),existing_mw=float(chg.kw.sum()/1000),n_existing=len(chg),assumptions={k:v for k,v in A.items() if k!="mult"},tiers=TIERS),open("web/data/meta.json","w"),default=float)
print("exported")
