"""PVGIS yield grid + hourly profile (real), TomTom flow at top candidates (cached)."""
import requests,json,os,time,numpy as np,pandas as pd,sys
sys.path.insert(0,"scripts")
os.makedirs("data/raw/pvgis",exist_ok=True); os.makedirs("data/raw/tomtom",exist_ok=True)
H={"User-Agent":"giw26-cairo-solar-ev-hubs/0.1"}
# yield grid, 0.1 deg
g={}
for lat in np.arange(29.75,30.3,0.1):
    for lon in np.arange(31.05,31.9,0.1):
        f=f"data/raw/pvgis/pvcalc_{lat:.2f}_{lon:.2f}.json"
        if not os.path.exists(f):
            r=requests.get("https://re.jrc.ec.europa.eu/api/v5_3/PVcalc",params=dict(lat=round(lat,2),lon=round(lon,2),peakpower=1,loss=14,angle=10,aspect=0,outputformat="json",pvtechchoice="crystSi",mountingplace="free"),headers=H,timeout=60)
            if r.status_code!=200: print(r.status_code,lat,lon); time.sleep(2); continue
            open(f,"w").write(r.text); time.sleep(0.3)
        j=json.load(open(f)); g[(round(lat,2),round(lon,2))]=j["outputs"]["totals"]["fixed"]["E_y"]
pd.DataFrame([dict(lat=k[0],lon=k[1],kwh_kwp=v) for k,v in g.items()]).to_csv("data/processed/pvgis_yield_grid.csv",index=False)
print("pv grid",len(g),min(g.values()),max(g.values()))
f="data/raw/pvgis/hourly_cairo_2020.json"
if not os.path.exists(f):
    r=requests.get("https://re.jrc.ec.europa.eu/api/v5_3/seriescalc",params=dict(lat=30.05,lon=31.3,peakpower=1,loss=14,angle=10,aspect=0,startyear=2020,endyear=2020,pvcalculation=1,outputformat="json"),headers=H,timeout=120)
    open(f,"w").write(r.text)
j=json.load(open(f))["outputs"]["hourly"]
h=pd.DataFrame(j); h["t"]=pd.to_datetime(h.time,format="%Y%m%d:%H%M"); h=h[["t","P","T2m","G(i)"]]
h.to_parquet("data/processed/pvgis_hourly_2020.parquet"); print("hourly",len(h),h.P.sum()/1000,"kWh/kWp")
