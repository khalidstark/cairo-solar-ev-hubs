"""Sweep TomTom Category Search (7309 = Electric Vehicle Station) over the bbox. Cached to data/raw/tomtom."""
import json,os,time,numpy as np
from tt import get
os.makedirs("../data/raw/tomtom",exist_ok=True)
out="../data/raw/tomtom/ev_stations.json"
res={}
n=0
for lat in np.arange(29.72,30.3,0.05):
  for lon in np.arange(31.0,31.9,0.05):
    r=get("https://api.tomtom.com/search/2/categorySearch/electric%20vehicle%20station.json",lat=round(lat,3),lon=round(lon,3),radius=4500,limit=100,categorySet=7309)
    n+=1
    if r.status_code==429: time.sleep(5); continue
    if not r.ok: print(r.status_code); continue
    for x in r.json().get("results",[]): res[x["id"]]=x
    time.sleep(0.15)
json.dump(list(res.values()),open(out,"w"))
print("queries",n,"stations",len(res))
