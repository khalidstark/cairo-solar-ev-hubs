# Cairo Solar EV Hubs

Geospatial siting and business case for solar-canopy community EV charging hubs in Greater Cairo (GIW26 hackathon, Track 2).

- `docs/PITCH.md` problem, method, results, 10-minute storyboard
- `docs/OR_MODEL.md` MILP formulation, solve times, baseline, queueing, battery LP
- `docs/BUSINESS_MODEL.md` rigorous economics and honest verdict
- `docs/DATA_SOURCES.md`, `docs/REFERENCES.md`, `docs/NEEDS_USER.md`
- `web/` interactive app (`cd web && python3 -m http.server`)
- `scripts/01..09` pipeline (needs `.venv`, see imports; the TomTom key is read from a local `.env` path and never stored)

Reproduce: `python3 -m venv .venv && .venv/bin/pip install requests pandas geopandas shapely pyproj pyarrow numpy scipy scikit-learn pvlib highspy osmium rasterio`, then run scripts in order (01 needs data/raw/osm/egypt.osm.pbf from Geofabrik).
