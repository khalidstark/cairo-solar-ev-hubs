"""Fetch OSM layers for Greater Cairo bbox via Overpass; cache JSON in data/raw/osm."""
import requests, json, os, time, sys
BB="29.7,31.0,30.3,31.9"  # s,w,n,e
H={"User-Agent":"giw26-cairo-solar-ev-hubs/0.1 (hackathon research; contact via GitHub repo)"}
MIRRORS=["https://overpass-api.de/api/interpreter","https://overpass.kumi.systems/api/interpreter","https://overpass.private.coffee/api/interpreter"]
Q={
 "chargers":f'nwr["amenity"="charging_station"]({BB});',
 "chargers_egypt":'area["ISO3166-1"="EG"]->.e;nwr["amenity"="charging_station"](area.e);',
 "parking":f'nwr["amenity"="parking"]["access"!~"private"]({BB});',
 "malls":f'nwr["shop"="mall"]({BB});nwr["shop"="supermarket"]["name"]({BB});',
 "fuel":f'nwr["amenity"="fuel"]({BB});',
 "poi_hosts":f'nwr["amenity"~"hospital|university|college"]({BB});nwr["healthcare"="hospital"]({BB});',
 "residential":f'way["landuse"="residential"]({BB});',
 "compounds":f'nwr["landuse"="residential"]["name"]({BB});way["residential"="gated"]({BB});nwr["place"="neighbourhood"]["name"]({BB});',
 "substations":f'nwr["power"="substation"]({BB});',
 "plants":'area["ISO3166-1"="EG"]->.e;nwr["power"="plant"](area.e);',
 "power_lines":f'way["power"~"line|minor_line"]({BB});',
 "roads":f'way["highway"~"motorway|trunk|primary|secondary|tertiary|motorway_link|trunk_link"]({BB});',
}
os.makedirs("data/raw/osm",exist_ok=True)
for k,q in Q.items():
    out=f"data/raw/osm/{k}.json"
    if os.path.exists(out) and os.path.getsize(out)>100: continue
    body=f'[out:json][timeout:300];({q});out center tags geom;' if k in("roads","power_lines","residential") else f'[out:json][timeout:300];({q});out center tags;'
    for m in MIRRORS*2:
        try:
            r=requests.post(m,data={"data":body},headers=H,timeout=400)
            if r.status_code==200:
                open(out,"w").write(r.text); n=len(r.json()["elements"]); print(k,n,m,flush=True); break
            print(k,r.status_code,m,flush=True); time.sleep(10)
        except Exception as e: print(k,"err",e,flush=True); time.sleep(5)
