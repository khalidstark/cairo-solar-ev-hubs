"""TomTom Traffic Flow Segment Data at the top candidates (snapshot + FRC + free-flow speed). Cached to disk; key never printed."""
import pandas as pd,json,os,time,sys
sys.path.insert(0,"scripts")
from tt import get
c=pd.read_parquet("data/processed/candidates_raw.parquet").sort_values("pop_3km",ascending=False).head(600)
f="data/raw/tomtom/flow_cache.json"; cache=json.load(open(f)) if os.path.exists(f) else {}
n=0
for _,r in c.iterrows():
    if r.cid in cache: continue
    x=get("https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/12/json",point=f"{r.lat},{r.lon}",unit="KMPH",thickness=1)
    n+=1
    if x.status_code==429: print("rate limited, stop"); break
    if x.status_code!=200: cache[r.cid]={"err":x.status_code}; continue
    d=x.json()["flowSegmentData"]; cache[r.cid]={k:d.get(k) for k in("frc","currentSpeed","freeFlowSpeed","currentTravelTime","freeFlowTravelTime","confidence","roadClosure")}
    time.sleep(0.1)
    if n%100==0: json.dump(cache,open(f,"w")); print(n,flush=True)
json.dump(cache,open(f,"w")); print("flow",len(cache),"errors",sum('err' in v for v in cache.values()))
