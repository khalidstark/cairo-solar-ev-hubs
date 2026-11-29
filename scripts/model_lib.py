"""Shared model: assumptions, hourly dispatch (vectorised over configs), financials."""
import numpy as np, pandas as pd
A=dict(  # every number here is an ASSUMPTION unless a source is noted; see docs/ASSUMPTIONS.md
 fx=53.8,                        # EGP/USD, NBE quote 15 Nov 2026 (arabfinance.com)
 price_ac=3.4, price_dc=6.55,    # EGP/kWh, Ministry of Electricity EV tariff Sept 2025 as reported by Ahram (13 Sep 2025)
 grid_cost=2.2,                  # EGP/kWh commercial grid purchase (ASSUMPTION; EgyptERA 2024 top bracket 1.80, indexed)
 host_pv_price=0.9,              # host buys PV kWh at 90% of grid_cost
 export_value=0.0,
 dc_share=0.7,                   # share of kWh delivered via DC
 capex_ac=1500, capex_dc60=18000, capex_dc90=26000, capex_kwp=850, capex_kwh=250, # USD (ASSUMPTIONS, global ranges; PV ~1100 USD/kW Egypt market report)
 conn_fixed=8000, conn_per_m=4.0, xfmr_per_kw=60,
 opex_pct=0.025, fee_pct=0.05, host_share=0.12,
 disc=0.12, years=12, deg=0.005,
 ef_grid=0.45,                   # tCO2/MWh (ASSUMPTION ~ IEA order of magnitude for gas-dominated Egypt grid)
 ice_kg_km=0.185, ev_kwh_km=0.18, petrol_egp_l=24.0, ice_l_km=0.08,   # petrol: Ahram Oct 2026
 fleet_now=11100, kwh_ev_day=2.2, # 18,500 EVs licensed 2021-25 (Majalla) x 60% Greater Cairo (assumption); 30% of ~7 kWh/day via public
 mult={2026:1.6,2027:2.4,2028:3.6,2029:5.2,2030:7.5,2031:9.4,2032:11.7,2033:14.6,2034:18.3,2035:22.9,2036:28.6,2037:33.0,2038:37.0},
 umin=0.30,
)
TIERS={"S":dict(ac=2,dc=1,dckw=60,maxkwp=60,minkwp=20,batt=100),
       "M":dict(ac=4,dc=2,dckw=60,maxkwp=150,minkwp=50,batt=250),
       "L":dict(ac=4,dc=4,dckw=90,maxkwp=400,minkwp=120,batt=600)}
for t,v in TIERS.items():
    v["kw"]=v["ac"]*22+v["dc"]*v["dckw"]
    v["cap_kwh"]=(v["dc"]*v["dckw"]*0.22+v["ac"]*22*0.12)*24   # deliverable kWh/day at 22%/12% mean utilisation of nameplate
    v["capex_chargers"]=v["ac"]*A["capex_ac"]+v["dc"]*(A["capex_dc60"] if v["dckw"]==60 else A["capex_dc90"])
# hourly shapes (ASSUMPTION; typical urban public-charging double peak)
EV_SHAPE=np.array([.01,.01,.01,.01,.01,.02,.03,.04,.05,.06,.06,.07,.07,.06,.05,.05,.05,.06,.07,.08,.07,.05,.03,.02]);EV_SHAPE/=EV_SHAPE.sum()
HOST_KW={"mall":(150,np.array([.3]*9+[.8,1,1,1,1,1,1,1,1,1,1,1,.9,.6,.4]) ),
         "hospital":(180,np.ones(24)),"university":(120,np.array([.2]*7+[.6,1,1,1,1,1,1,1,.8,.5,.3,.2,.2,.2,.2,.2,.2])),
         "compound":(60,np.array([.4]*6+[.5,.5,.5,.4,.4,.4,.4,.4,.4,.5,.6,.8,1,1,1,.9,.7,.5])),
         "fuel":(15,np.ones(24)),"parking":(0,np.ones(24))}
HOST_PROF={k:(kw*p/p.mean()) for k,(kw,p) in HOST_KW.items()}  # kW by hour, avg=kw
def load_pv():
    h=pd.read_parquet("data/processed/pvgis_hourly_2020.parquet"); h=h[~((h.t.dt.month==2)&(h.t.dt.day==29))].iloc[:8760]
    return (h.P.values/1000.0), h.t.dt.hour.values   # kW per kWp
def simulate(kwp,batt,L,host_type,pcap,ys,pv,hod,eta_c=0.92,eta_d=0.98):
    """vectorised over configs. kwp,batt,L,pcap,ys: arrays; host_type: array of str. returns dict of annual kWh arrays"""
    n=len(kwp); hp=np.stack([HOST_PROF[h] for h in host_type]) # n x 24
    soc=np.zeros(n); pmax=batt/2.0
    out={k:np.zeros(n) for k in("ev","pv_ev","pv_host","bat_ev","bat_host","grid_ev","host_total","pv_total","spill")}
    for t in range(8760):
        h=hod[t]; p=pv[t]*kwp*ys; ev=np.minimum(L*EV_SHAPE[h],pcap); host=hp[:,h]
        pe=np.minimum(p,ev); r=p-pe; ph=np.minimum(r,host); r-=ph
        ch=np.minimum(np.minimum(r,pmax),(batt-soc)/eta_c); soc+=ch*eta_c; spill=r-ch
        av=np.minimum(soc*eta_d,pmax); de=np.minimum(ev-pe,av); av-=de; dh=np.minimum(host-ph,av); soc-=(de+dh)/eta_d
        out["ev"]+=ev;out["pv_ev"]+=pe;out["pv_host"]+=ph;out["bat_ev"]+=de;out["bat_host"]+=dh;out["grid_ev"]+=ev-pe-de
        out["host_total"]+=host;out["pv_total"]+=p;out["spill"]+=spill
    return out
def capex(cfg,P=A):
    t=TIERS[cfg["tier"]]
    conn=P["conn_fixed"]+P["conn_per_m"]*cfg["d_grid"]+P["xfmr_per_kw"]*t["kw"]*0.6
    return t["capex_chargers"]*cfg.get("capex_mult",1)+cfg["kwp"]*P["capex_kwp"]*cfg.get("capex_mult",1)+cfg["batt"]*P["capex_kwh"]*cfg.get("capex_mult",1)+conn
def annual_econ(sim,P=A):
    """per-year USD from sim outputs (arrays)"""
    ev=sim["ev"]; rev_ev=ev*(P["dc_share"]*P["price_dc"]+(1-P["dc_share"])*P["price_ac"])/P["fx"]
    cost_grid=sim["grid_ev"]*P["grid_cost"]/P["fx"]
    rev_host=(sim["pv_host"]+sim["bat_host"])*P["grid_cost"]*P["host_pv_price"]/P["fx"]
    rev_exp=sim["spill"]*P["export_value"]/P["fx"]
    return rev_ev,cost_grid,rev_host,rev_exp
def margin_year(sim,cap,P=A):
    rev,cg,rh,rx=annual_econ(sim,P)
    return rev-cg+rh+rx-P["fee_pct"]*rev-P["host_share"]*(rev-cg)-P["opex_pct"]*cap
def irr(cf):
    lo,hi=-0.9,5.0
    f=lambda r:sum(c/(1+r)**i for i,c in enumerate(cf))
    if f(lo)*f(hi)>0: return np.nan
    for _ in range(80):
        m=(lo+hi)/2
        if f(lo)*f(m)<=0: hi=m
        else: lo=m
    return (lo+hi)/2

def phi(Ld,cap,P=A):
    """discounted load-years: sum_t df_t * min(cap/Ld, mult_t/mult_2030), t=1..years (2027..)"""
    tot=0
    for t,y in enumerate(range(2027,2027+P["years"]),1):
        tot+=np.minimum(cap/Ld,P["mult"][y]/P["mult"][2030])/(1+P["disc"])**t
    return tot

def terminal(kwp,P=A):
    """end-of-horizon value of canopy PV: remaining life share of a 25-year asset, 50% haircut (ASSUMPTION)"""
    return 0.5*max(0,1-P["years"]/25)*kwp*P["capex_kwp"]
