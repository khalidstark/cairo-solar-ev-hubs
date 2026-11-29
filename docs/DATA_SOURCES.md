# Data sources (real data only)

Fetched 2026-11-29. Bbox lon 31.0-31.9, lat 29.7-30.3 (Greater Cairo). Raw files are in `data/raw/` (git-ignored); small processed outputs are committed in `data/processed/`. Fetch scripts: `scripts/0*.py`.

| # | Dataset | URL / endpoint | Licence | Rows / size used | Script |
|---|---|---|---|---|---|
| 1 | OSM Egypt extract (Geofabrik, 2026-11-29 snapshot, 179 MB PBF) - Overpass was at capacity (HTTP 429/502), so the national PBF was used instead | https://download.geofabrik.de/africa/egypt-latest.osm.pbf | ODbL (c) OpenStreetMap contributors | in bbox: roads 17,028 ways; parking 950; malls/supermarkets 1,039; fuel 282; hospitals/universities/colleges 408; residential landuse 4,452; places 4,454; substations/plants/generators 225; HV/MV power lines 307 | 01_extract_osm.py |
| 2 | Existing EV chargers - OSM `amenity=charging_station` | same PBF | ODbL | 12 in all of Egypt, 3 inside bbox not already in TomTom (OSM coverage of Egyptian chargers is very thin) | 01_extract_osm.py |
| 3 | Existing EV chargers - TomTom Search API, category 7309 (Electric Vehicle Station), 216 grid queries (r=4.5 km), with connector types and rated kW | https://api.tomtom.com/search/2/categorySearch/ (key read from a local .env at runtime, never stored) | TomTom API terms (derived aggregates only are committed) | 457 unique stations (95 with DC connectors, 36.5 MW nameplate incl. OSM) | 02_tomtom_ev.py |
| 4 | TomTom Traffic Flow Segment Data at the 600 most populous candidate sites (FRC road class, free-flow and current speed, snapshot at run time) | https://api.tomtom.com/traffic/services/4/flowSegmentData | TomTom API terms | 600 calls cached in data/raw/tomtom/flow_cache.json | 06_tomtom_flow.py |
| 5 | WorldPop Egypt 2020 population, 3 arc-second (~100 m), unconstrained | https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/EGY/egy_ppp_2020.tif (127 MB; constrained 20 MB version also downloaded, unused) | CC BY 4.0 | 20.9 M people in bbox, aggregated to 2,955 populated 1 km cells | 03_cells.py |
| 6 | PVGIS 5.3 PVcalc yield grid (fixed canopy 10 deg tilt, south, 14% losses, PVGIS-SARAH3) | https://re.jrc.ec.europa.eu/api/v5_3/PVcalc | EC JRC, free reuse with attribution | 54 grid points 0.1 deg: 1,705-1,839 kWh/kWp/yr | 05_solar_traffic.py |
| 7 | PVGIS seriescalc hourly PV power, 2020, centre of Cairo | https://re.jrc.ec.europa.eu/api/v5_3/seriescalc | as above | 8,784 hours; 1,744 kWh/kWp | 05_solar_traffic.py |
| 8 | Egyptian EV charging tariff, Sept 2025 (AC 3.4, DC 6.55 EGP/kWh) | https://english.ahram.org.eg/News/552747.aspx | news article, cited | n/a | model_lib.py |
| 9 | EgyptERA commercial tariff schedule (2024: 1.80 EGP/kWh top bracket) | https://egyptera.org/en/Tarrif2024N.aspx | public | n/a | assumption basis |
| 10 | Petrol 95 = EGP 24/l, frozen to Dec 2026 | https://english.ahram.org.eg/News/580080.aspx | news | n/a | model_lib.py |
| 11 | EGP/USD 53.8 (NBE/Banque Misr, 15 Nov 2026) | https://arabfinance.com/en/News/newdetails/usd-egp-exchange-rate-on-november-15-2026 | news | n/a | model_lib.py |
| 12 | EV fleet: ~18,500 EVs licensed 2021-25 (Majalla); ~7,900 EVs sold in 2025 (Cabinet IDSC via TV BRICS); Cairo = 25.7% of 11.05 M licensed vehicles (CAPMAS via Scenenow) | https://en.majalla.com/node/331722 , https://tvbrics.com/en/news/egypt-leads-africa-in-electric-vehicle-sales-as-continent-s-market-accelerates/ , https://scenenow.com/News/Egypt-Reaches-11-Million-Licensed-Vehicles-in-2025 | news, cited | n/a | fleet_now in model_lib.py |
| 13 | Operators: Infinity (200 stations, 700+ points, 16 governorates) and Raya Auto + Sungrow "Electra" | https://www.zawya.com/en/press-release/companies-news/infinity-expands-to-16-governorates-reaching-200-ev-charging-stations-with-more-than-700-charging-points-enymk0o8 , https://english.ahram.org.eg/NewsContent/3/16/557207/Business/Energy/Raya-Auto,-Sungrow-launch-Electra-to-develop-Egypt.aspx | news | n/a | BUSINESS_MODEL.md |

## Not obtained (see NEEDS_USER.md)
OpenChargeMap (needs a key), Google Open Buildings v3 / Microsoft footprints and the 2.5D Temporal heights (Earth Engine), land-value or CAPMAS district income data, medium-voltage network (not in OSM), TomTom Routing/Matrix (not used: Euclidean distance with a distance-decay is used for catchments), a TomTom time-of-day traffic series (a single snapshot only, taken at night).

## Proxies, labelled
- EV demand per cell is a **modelled proxy** (see OR_MODEL.md / PITCH.md); no public data gives EV ownership by neighbourhood in Egypt.
- Candidate lot sizes are mapped OSM parking polygons where they exist and **assumed** by host type otherwise (flag `lot_src`).
- Distance to grid uses OSM substations and 66-500 kV lines because the MV network is not mapped.
