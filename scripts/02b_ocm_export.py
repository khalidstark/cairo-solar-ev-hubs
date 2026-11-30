"""Open Charge Map public export (no API key): https://github.com/openchargemap/ocm-export, folder data/EG (one JSON per POI).
Sparse-clones only data/EG into a temp dir, keeps operational or temporarily-unavailable POIs inside the bbox.
-> data/raw/ocm/ocm_bbox.json (git-ignored) and data/processed/ocm_bbox.parquet. Licence: Open Charge Map contributors, CC BY 4.0."""
import json,glob,os,subprocess,tempfile,shutil,pandas as pd
tmp=tempfile.mkdtemp()
subprocess.run(["git","clone","-q","--depth","1","--filter=blob:none","--sparse","https://github.com/openchargemap/ocm-export.git",tmp],check=True)
subprocess.run(["git","-C",tmp,"sparse-checkout","set","data/EG"],check=True)
snap=subprocess.run(["git","-C",tmp,"log","-1","--format=%cI %H"],capture_output=True,text=True).stdout.strip()
rows=[]
for f in sorted(glob.glob(os.path.join(tmp,"data/EG/*.json"))):
    x=json.load(open(f,encoding="utf-8")); a=x.get("AddressInfo") or {}; cons=x.get("Connections") or []
    q=[c.get("Quantity") or 1 for c in cons]; kw=[c.get("PowerKW") or 0 for c in cons]
    dc=any(c.get("CurrentTypeID")==30 or c.get("LevelID")==3 for c in cons)
    rows.append(dict(id=f"OCM-{x.get('ID')}",name=a.get("Title"),lat=a.get("Latitude"),lon=a.get("Longitude"),operator_id=x.get("OperatorID"),n_conn=sum(q) or (x.get("NumberOfPoints") or 1),
        kw=sum(k*n for k,n in zip(kw,q)),max_kw=max(kw or [0]),dc=int(dc),status=x.get("StatusTypeID"),updated=x.get("DateLastStatusUpdate")))
shutil.rmtree(tmp)
d=pd.DataFrame(rows); n_all=len(d)
d=d[d.lat.between(29.7,30.3)&d.lon.between(31.0,31.9)&d.status.isin([50,30])].reset_index(drop=True)
os.makedirs("data/raw/ocm",exist_ok=True); json.dump(dict(snapshot=snap,rows=d.to_dict("records")),open("data/raw/ocm/ocm_bbox.json","w"),ensure_ascii=False)
d.to_parquet("data/processed/ocm_bbox.parquet")
print("OCM Egypt POIs",n_all,"in bbox operational",len(d),"DC",int(d.dc.sum()),"MW",round(d.kw.sum()/1000,1),"snapshot",snap)
