"""1 km demand-grid features + EV-activity model (spatial-block CV) -> data/processed/cells.parquet, chargers_all.parquet"""
import numpy as np, pandas as pd, geopandas as gpd, rasterio, json, warnings
from rasterio.windows import from_bounds
from shapely.geometry import Point, box
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
warnings.filterwarnings("ignore")
P="data/processed/"; U=32636
def ld(n): return gpd.read_parquet(P+f"osm_{n}.parquet").to_crs(U)
# ---- existing chargers: TomTom (real, with connector data) + OSM
tt=json.load(open("data/raw/tomtom/ev_stations.json"))
rows=[]
for x in tt:
    cp=x.get("chargingPark",{}).get("connectors",[]); 
    rows.append(dict(src="tomtom",id=x["id"],name=x["poi"].get("name"),brand=(x["poi"].get("brands") or [{}])[0].get("name"),
      lat=x["position"]["lat"],lon=x["position"]["lon"],n_conn=len(cp),kw=sum(c.get("ratedPowerKW",0) for c in cp),
      max_kw=max([c.get("ratedPowerKW",0) for c in cp] or [0]),dc=int(any("DC" in str(c.get("currentType","")) for c in cp))))
tt=pd.DataFrame(rows)
oc=gpd.read_parquet(P+"osm_chargers.parquet"); oc["geometry"]=oc.geometry.representative_point(); oc=oc[(oc.geometry.x>31.0)&(oc.geometry.x<31.9)&(oc.geometry.y>29.7)&(oc.geometry.y<30.3)]
oc=pd.DataFrame(dict(src="osm",id=oc.osm_id,name=oc.name,brand=oc.operator,lat=oc.geometry.y,lon=oc.geometry.x,n_conn=pd.to_numeric(oc.capacity,errors="coerce").fillna(2),kw=np.nan,max_kw=np.nan,dc=0))
# Open Charge Map public export (scripts/02b_ocm_export.py), operational POIs in bbox
om=pd.read_parquet(P+"ocm_bbox.parquet")
om=pd.DataFrame(dict(src="ocm",id=om.id,name=om.name,brand=None,lat=om.lat,lon=om.lon,n_conn=om.n_conn,kw=om.kw.where(om.kw>0),max_kw=om.max_kw.where(om.max_kw>0),dc=om.dc))
ch=pd.concat([tt,oc,om],ignore_index=True)
chg=gpd.GeoDataFrame(ch,geometry=gpd.points_from_xy(ch.lon,ch.lat),crs=4326).to_crs(U)
# dedupe: keep TomTom; add OSM not within 120 m of TomTom; add OCM not within 120 m of TomTom/OSM or of an OCM point already kept
t=chg[chg.src=="tomtom"]; o=chg[chg.src=="osm"]
keep=[not (t.distance(g)<120).any() for g in o.geometry]
base=pd.concat([t,o[keep]]); kept=list(base.geometry); add=[]
for i,g in chg[chg.src=="ocm"].geometry.items():
    if min(g.distance(k) for k in kept)<120: continue
    kept.append(g); add.append(i)
print("OCM matched to an existing station within 120 m:",int((chg.src=="ocm").sum())-len(add),"new from OCM:",len(add))
chg=pd.concat([base,chg.loc[add]]); chg=gpd.GeoDataFrame(chg,crs=U)
chg["kw"]=chg.kw.fillna(22*chg.n_conn)
chg.to_crs(4326).to_parquet(P+"chargers_all.parquet"); print("chargers",len(chg),chg.src.value_counts().to_dict())
# ---- population -> 1 km grid
minx,miny,maxx,maxy=gpd.GeoSeries([box(31.0,29.7,31.9,30.3)],crs=4326).to_crs(U).total_bounds
x0=np.floor(minx/1000)*1000;y0=np.floor(miny/1000)*1000;nx=int((maxx-x0)//1000)+2;ny=int((maxy-y0)//1000)+2
pop=np.zeros((ny,nx))
with rasterio.open("data/raw/worldpop/egy_ppp_2020.tif") as ds:
    w=from_bounds(31.0,29.7,31.9,30.3,ds.transform); a=ds.read(1,window=w); tr=ds.window_transform(w)
    r,c=np.indices(a.shape); lon,lat=rasterio.transform.xy(tr,r.ravel(),c.ravel())
    pts=gpd.GeoSeries(gpd.points_from_xy(lon,lat),crs=4326).to_crs(U)
    v=a.ravel(); m=v>0
    ix=((pts.x.values[m]-x0)//1000).astype(int); iy=((pts.y.values[m]-y0)//1000).astype(int)
    ok=(ix>=0)&(ix<nx)&(iy>=0)&(iy<ny); np.add.at(pop,(iy[ok],ix[ok]),v[m][ok])
print("WorldPop total in bbox",int(pop.sum()))
II,JJ=np.indices(pop.shape)
cells=gpd.GeoDataFrame(dict(ix=JJ.ravel(),iy=II.ravel(),pop=pop.ravel()),
   geometry=[box(x0+j*1000,y0+i*1000,x0+(j+1)*1000,y0+(i+1)*1000) for i,j in zip(II.ravel(),JJ.ravel())],crs=U)
cells=cells[cells["pop"]>0].reset_index(drop=True); cells["cx"]=cells.geometry.centroid.x; cells["cy"]=cells.geometry.centroid.y
print("cells",len(cells))
def cnt(g): 
    j=gpd.sjoin(gpd.GeoDataFrame(geometry=g.geometry.representative_point(),crs=U),cells[["geometry"]],predicate="within")
    return j.groupby("index_right").size().reindex(cells.index).fillna(0)
res=ld("residential"); nm=res.name.fillna("").str.contains(r"compound|كومباوند|resid|gardens|hills|city|palm|villa|فيلا|جاردن|هيلز|سيتي|ريزيدنس|view|park",case=False)|(res.residential=="gated")
cells["compounds"]=cnt(res[nm]); cells["mall"]=cnt(ld("malls")); cells["host"]=cnt(ld("hosts")); cells["fuel"]=cnt(ld("fuel"))
pk=ld("parking"); pk["area"]=pk.geometry.area; pkp=pk.copy(); pkp["geometry"]=pkp.geometry.representative_point()
j=gpd.sjoin(pkp[["area","geometry"]],cells[["geometry"]],predicate="within"); cells["park_area"]=j.groupby("index_right").area.sum().reindex(cells.index).fillna(0)
rd=ld("roads"); rd["len"]=rd.length
for cls,k in [("motorway|trunk","hwy_len"),("primary","prim_len"),("secondary|tertiary","sec_len")]:
    s=rd[rd.highway.str.contains(cls)].copy(); s["geometry"]=s.geometry.interpolate(0.5,normalized=True)
    j=gpd.sjoin(s[["len","geometry"]],cells[["geometry"]],predicate="within"); cells[k]=j.groupby("index_right")["len"].sum().reindex(cells.index).fillna(0)
cells["chg_n"]=0.0;cells["chg_kw"]=0.0
j=gpd.sjoin(chg[["kw","geometry"]],cells[["geometry"]],predicate="within"); g=j.groupby("index_right")
cells.loc[g.size().index,"chg_n"]=g.size().values; cells.loc[g.kw.sum().index,"chg_kw"]=g.kw.sum().values
# neighbourhood smoothing (3x3) so model is not memorising single cells
def smooth(col):
    key={(a,b):v for a,b,v in zip(cells.ix,cells.iy,cells[col])}
    return np.array([sum(key.get((a+da,b+db),0) for da in(-1,0,1) for db in(-1,0,1)) for a,b in zip(cells.ix,cells.iy)])
FEAT=["compounds","mall","host","fuel","park_area","hwy_len","prim_len","sec_len"]
for f in FEAT+["pop"]: cells[f+"_s"]=smooth(f)
X_cols=[f+"_s" for f in FEAT]+FEAT+["pop","pop_s"]
# ---- EV-activity model: where do real chargers exist?  (supply-side proxy; spatial block CV, 5 km blocks)
y=(cells.chg_n>0).astype(int).values; grp=((cells.ix//5)*1000+(cells.iy//5)).values
oof=np.zeros(len(cells)); X=cells[X_cols].values
for tr_i,te_i in GroupKFold(5).split(X,y,grp):
    m=GradientBoostingClassifier(n_estimators=150,max_depth=3,learning_rate=0.05,subsample=0.8,random_state=0).fit(X[tr_i],y[tr_i]); oof[te_i]=m.predict_proba(X[te_i])[:,1]
auc=roc_auc_score(y,oof); base=roc_auc_score(y,cells["pop"]); basem=roc_auc_score(y,cells.mall_s+cells.compounds_s)
print(f"spatial-CV AUC GBM={auc:.3f}  pop-only={base:.3f}  mall+compound={basem:.3f}  positives={y.sum()}/{len(y)}")
m=GradientBoostingClassifier(n_estimators=150,max_depth=3,learning_rate=0.05,subsample=0.8,random_state=0).fit(X,y)
cells["activity"]=oof  # out-of-fold => not memorising the cell itself
imp=dict(zip(X_cols,np.round(m.feature_importances_,3))); print(sorted(imp.items(),key=lambda kv:-kv[1])[:6])
json.dump(dict(auc_gbm=auc,auc_pop=base,auc_mall_compound=basem,n_pos=int(y.sum()),n_cells=len(y),importance=imp),open(P+"activity_model_cv.json","w"),indent=1)
cells.to_crs(4326).to_parquet(P+"cells.parquet")
