"""Candidate sites + features. -> data/processed/candidates.parquet"""
import numpy as np, pandas as pd, geopandas as gpd, json, os, warnings
from shapely.geometry import box
warnings.filterwarnings("ignore")
P="data/processed/"; U=32636
def ld(n): return gpd.read_parquet(P+f"osm_{n}.parquet").to_crs(U)
cells=gpd.read_parquet(P+"cells.parquet").to_crs(U); chg=gpd.read_parquet(P+"chargers_all.parquet").to_crs(U)
pk=ld("parking"); pk["lot_m2"]=pk.geometry.area; pk=pk[pk.lot_m2>=1200].copy(); pk["type"]="parking"
pk["geometry"]=pk.geometry.representative_point()
mal=ld("malls"); mal["type"]="mall"; mal["geometry"]=mal.geometry.representative_point()
ho=ld("hosts"); ho["type"]=np.where(ho.amenity=="hospital","hospital","university"); ho["geometry"]=ho.geometry.representative_point()
fu=ld("fuel"); fu["type"]="fuel"; fu["geometry"]=fu.geometry.representative_point()
res=ld("residential"); nm=res.name.fillna("").str.contains(r"compound|كومباوند|resid|gardens|hills|city|palm|villa|فيلا|جاردن|هيلز|سيتي|ريزيدنس|view|park",case=False)|(res.residential=="gated")
co=res[nm].copy(); co=co[co.geometry.area>40000]; co["type"]="compound"; co["geometry"]=co.geometry.representative_point()
cols=["name","type","geometry"]
allc=pd.concat([d[cols] for d in (mal,ho,co,fu,pk)],ignore_index=True)
allc["lot_m2"]=np.nan; allc.loc[len(mal)+len(ho)+len(co)+len(fu):,"lot_m2"]=pk.lot_m2.values
# attach mapped lots to host sites within 150 m; otherwise assume lot size by type (flagged)
ASSUME={"mall":3000,"hospital":2000,"university":3000,"compound":1500,"fuel":700,"parking":1200}
pkpts=pk.reset_index(drop=True)
lot=[];flag=[]
for i,r in allc.iterrows():
    if r.type!="parking":
        d=pkpts.geometry.distance(r.geometry); k=d[d<150]
        if len(k): lot.append(pkpts.loc[k.index,"lot_m2"].sum()); flag.append("mapped"); continue
        lot.append(ASSUME[r.type]); flag.append("assumed"); continue
    lot.append(r.lot_m2); flag.append("mapped")
allc["lot_m2"]=lot; allc["lot_src"]=flag
# dedupe within 150 m: prefer host types over generic parking
pri={"hospital":0,"university":0,"mall":0,"compound":1,"fuel":2,"parking":3}
allc["p"]=allc.type.map(pri); allc=allc.sort_values(["p"]).reset_index(drop=True)
keep=[];tree=[]
from shapely.strtree import STRtree
kept_geoms=[]
for i,r in allc.iterrows():
    if kept_geoms:
        t=STRtree(kept_geoms) if len(kept_geoms)%1==0 else None
        if len(t.query(r.geometry.buffer(150),predicate="intersects")): continue
    kept_geoms.append(r.geometry); keep.append(i)
c=allc.loc[keep].reset_index(drop=True); print("candidates",len(c),c.type.value_counts().to_dict())
# features
roads=ld("roads"); main=roads[roads.highway.str.contains("motorway|trunk|primary")]; mu=main.union_all()
c["d_main_road_m"]=c.geometry.distance(mu)
sub=ld("power_pts"); sub=sub[sub.power=="substation"]; c["d_substation_m"]=[sub.distance(g).min() for g in c.geometry]
ln=ld("power_lines"); ln=ln[ln.voltage.fillna("").str.contains("66000|220000|500000|132000")]; lu=ln.union_all(); c["d_hv_line_m"]=c.geometry.distance(lu)
c["d_grid_m"]=c[["d_substation_m","d_hv_line_m"]].min(axis=1)
# MV network is not in OSM: distance to HV is an upper bound -> flagged as proxy
j=gpd.sjoin(c[["geometry"]],cells[["geometry","pop","activity","compounds","mall","chg_n"]],predicate="within")
j=j[~j.index.duplicated()]
for k in ["pop","activity","compounds","mall"]: c["cell_"+k]=j[k].reindex(c.index)
for R in (1000,3000):
    c[f"chg_{R//1000}km"]=[(chg.distance(g)<R).sum() for g in c.geometry]
    c[f"chg_kw_{R//1000}km"]=[chg[chg.distance(g)<R].kw.sum() for g in c.geometry]
cc=cells.copy(); cc["geometry"]=cc.geometry.centroid
c["pop_3km"]=[cc[cc.distance(g)<3000]["pop"].sum() for g in c.geometry]
c["pop_1km"]=[cc[cc.distance(g)<1500]["pop"].sum() for g in c.geometry]
w=c.to_crs(4326); c["lon"]=w.geometry.x; c["lat"]=w.geometry.y
c["x"]=c.geometry.x; c["y"]=c.geometry.y
c=c[(c.lon>31.0)&(c.lon<31.9)&(c.lat>29.7)&(c.lat<30.3)]
c["cid"]=[f"S{i:04d}" for i in range(len(c))]
c.drop(columns="geometry").to_parquet(P+"candidates_raw.parquet"); print(len(c)); print(c.describe().T[["mean","50%","max"]].round(1))
