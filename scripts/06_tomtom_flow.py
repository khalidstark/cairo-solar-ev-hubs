"""TomTom Traffic Flow Segment Data (road class FRC, free-flow and current speed) for every candidate that can enter the 500 pre-selected sites.
Run `07_optimise.py --reach-only` first (writes data/processed/reach_all.csv). A site can be pre-selected only if its reach with the
major-road bonus (x1.1) reaches the 500th best reach, so all such sites are queried. One daytime snapshot; the time is stored in `_meta`.
Cached in data/raw/tomtom/flow_cache_day.json (not committed); the key is read by tt.py and never printed."""
import pandas as pd,json,os,time,sys,datetime
sys.path.insert(0,"scripts")
from tt import get
MAXCALLS=int(sys.argv[1]) if len(sys.argv)>1 else 700
c=pd.read_csv("data/processed/reach_all.csv"); base=c.reach/c.acc.where(c.tt_src.notna(),1.0)   # acc already holds the bonus where FRC is known
c["reach_max"]=c.reach.where(c.tt_src.notna(),c.reach*1.1)
thr=c.reach.sort_values(ascending=False).iloc[499]
c=c[c.reach_max>=thr*0.999].sort_values("reach_max",ascending=False)
f="data/raw/tomtom/flow_cache_day.json"; cache=json.load(open(f)) if os.path.exists(f) else {}
meta=cache.setdefault("_meta",{"started":datetime.datetime.now().astimezone().isoformat(timespec="minutes"),"calls":0})
n=0
for r in c.itertuples():
    if r.cid in cache or n>=MAXCALLS: continue
    x=get("https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/12/json",point=f"{r.lat},{r.lon}",unit="KMPH",thickness=1)
    n+=1
    if x.status_code==429: print("rate limited, stop"); break
    if x.status_code!=200: cache[r.cid]={"err":x.status_code}; continue
    d=x.json()["flowSegmentData"]; cache[r.cid]={k:d.get(k) for k in("frc","currentSpeed","freeFlowSpeed","currentTravelTime","freeFlowTravelTime","confidence","roadClosure")}
    time.sleep(0.12)
meta["calls"]+=n; meta["finished"]=datetime.datetime.now().astimezone().isoformat(timespec="minutes")
json.dump(cache,open(f,"w")); k=[v for q,v in cache.items() if q!="_meta"]
print("needed",len(c),"calls this run",n,"cached",len(k),"errors",sum('err' in v for v in k),meta)
