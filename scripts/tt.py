import os,requests,json,hashlib
def key():
    for l in open("/Users/khalid/projects/cairo-traffic/.env"):
        if l.startswith("TOMTOM_API_KEY="): return l.split("=",1)[1].strip().strip('"\'')
K=key()
def get(url,**p):
    p["key"]=K
    r=requests.get(url,params=p,timeout=30); return r
