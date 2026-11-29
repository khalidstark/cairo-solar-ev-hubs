"""Extract layers from Geofabrik Egypt PBF (Overpass was at capacity). Output GeoParquet in data/processed/osm_*.parquet"""
import osmium, geopandas as gpd, shapely.wkb as wkblib, json, sys
from shapely.geometry import box
BB=box(31.0,29.7,31.9,30.3)
EGYPT_CH=[]
W=osmium.geom.WKBFactory()
def keep(tags):
    a=tags.get("amenity");p=tags.get("power");s=tags.get("shop");h=tags.get("highway")
    L=[]
    if a=="charging_station": L.append("chargers")
    if a=="parking": L.append("parking")
    if s in("mall","supermarket","department_store"): L.append("malls")
    if tags.get("building")=="retail" and tags.get("name"): pass
    if a=="fuel": L.append("fuel")
    if a in("hospital","university","college") or tags.get("healthcare")=="hospital": L.append("hosts")
    if tags.get("landuse")=="residential" or tags.get("residential")=="gated": L.append("residential")
    if p in("substation","plant","generator"): L.append("power_pts")
    if p in("line","minor_line","cable"): L.append("power_lines")
    if h in("motorway","trunk","primary","secondary","tertiary","motorway_link","trunk_link","primary_link"): L.append("roads")
    if tags.get("place") in("neighbourhood","suburb","quarter") : L.append("places")
    return L
rows={}
KEYS=["name","name:en","name:ar","operator","brand","amenity","shop","power","highway","voltage","capacity","socket:type2","socket:ccs","socket:chademo","access","fee","landuse","residential","building","ref","oneway","lanes","maxspeed","surface","parking","place","capacity:charging","source:output:electricity","plant:source","substation","healthcare","website"]
def rec(o,geom,layer):
    t=o.tags
    d={k:t.get(k) for k in KEYS if t.get(k) is not None}
    d["osm_id"]=f"{type(o).__name__[0].lower()}{o.id}";d["geometry"]=geom
    rows.setdefault(layer,[]).append(d)
fp=osmium.FileProcessor("data/raw/osm/egypt.osm.pbf").with_locations().with_areas()
n=0
for o in fp:
    if not o.tags: continue
    kind=type(o).__name__
    if kind=="Node":
        L=keep(o.tags)
        for l in L:
            if l in("power_lines","roads","residential"): continue
            rec(o,wkblib.loads(W.create_point(o),hex=True) if False else wkblib.loads(W.create_point(o)) ,l)
    elif kind=="Way":
        L=[l for l in keep(o.tags) if l in("roads","power_lines")]
        for l in L:
            try: g=wkblib.loads(W.create_linestring(o))
            except Exception: continue
            if g.intersects(BB): rec(o,g,l)
    elif kind=="Area":
        L=[l for l in keep(o.tags) if l not in("roads","power_lines")]
        if not L: continue
        try: g=wkblib.loads(W.create_multipolygon(o))
        except Exception: continue
        for l in L:
            if l=="chargers" or g.intersects(BB): rec(o,g,l)
import pandas as pd
for l,r in rows.items():
    g=gpd.GeoDataFrame(r,geometry="geometry",crs=4326)
    if l!="chargers": g=g[g.geometry.intersects(BB)]
    g.to_parquet(f"data/processed/osm_{l}.parquet"); print(l,len(g),flush=True)
