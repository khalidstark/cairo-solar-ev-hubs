# Cairo Solar EV Hubs

Geospatial siting and business case for solar-canopy community EV charging hubs in Greater Cairo (GIW26 hackathon, Track 2).

Egypt's EV market is tiny but doubling (about 7,900 sold in 2025, about 18,500 licensed since 2021). Greater Cairo's 457 mapped charging stations have a median power of 44 kW, only 95 have DC, and they are concentrated where installation is easy, not where drivers will need them. This project asks where solar-canopy community charging hubs should go, how big they should be, and whether they pay. It builds a demand proxy from open data, generates 1,667 candidate host sites, sizes each hub with an hourly solar dispatch simulation, chooses sites with a mixed-integer optimiser under a budget, and runs the full cash flow. The answer on the money is negative at base assumptions, and the README says so below.

![Web app: Greater Cairo with 54 proposed hubs for an 8 M USD budget, the demand heat layer and the plan panel](docs/img/plan-coverage-8m.jpg)

*Web app (`web/`), desktop, max-coverage plan at USD 8 M: 54 hubs, 70,456 kWh/day served in 2030, portfolio NPV -1.26 M USD, median payback 7.8 years.*

| | |
|---|---|
| ![Compare tab: coverage before and after, and the optimiser against a naive baseline](docs/img/compare-12m.jpg) | ![Verdict tab in the dark theme: the portfolio loses 0.68 M USD over 12 years](docs/img/verdict-dark.jpg) |
| Compare tab at USD 12 M with the unserved-demand layer: existing 460 chargers against 91 proposed hubs, and the MILP against the naive population ranking. | Verdict tab, max-NPV plan at USD 8 M: the stated loss and the resulting NPV when one assumption changes. |
| ![Sensitivity tab: bars showing how each assumption moves the portfolio NPV](docs/img/sensitivity.jpg) | ![The app on a 390 px wide phone screen](docs/img/mobile-plan.png) |
| Sensitivity tab: change in NPV of the USD 8 M max-NPV portfolio for each assumption. | The plan view at 390x844 (phone). |

The app is a 2D map; it has no 3D view and uses no 3D building tiles.

## Key results

Base case, as shown in the web app (`web/data/solutions.json`, scripts 01-09). All money in USD at EGP 53.8 per USD.

| Budget | Sites (coverage objective) | Demand served kWh/day | Share of unserved 2030 demand | Pop. within 3 km of a charger | NPV | Median payback | CO2 saved 2030 |
|---|---|---|---|---|---|---|---|
| USD 5 M | 33 | 45,600 | 33% | 52% -> 64% | -0.7 M | 7.6 y | 11,300 t |
| USD 8 M | 54 | 70,500 | 51% | 52% -> 65% | -1.3 M | 7.8 y | 17,600 t |
| USD 12 M | 91 | 100,200 | 73% | 52% -> 66% | -2.3 M | 8.3 y | 25,400 t |

* **No portfolio has positive NPV at base assumptions** (12% USD discount rate, 12-year horizon). Payback is 7-8 years. No selected site has a positive NPV at any budget.
* Max-NPV portfolio at USD 8 M: 37 sites (28 of them hospitals), payback 7.1 years, IRR 10%, NPV -0.7 M.
* Against a naive "most populous areas first" plan the MILP serves 29-69% more energy for the same budget (+29% at USD 2 M, +30% at 5 M, +47% at 8 M, +69% at 12 M).
* Demand-weighted coverage rises from 76% to 88%.
* **Batteries are never selected** under Egypt's flat commercial tariff: the dispatch LP saves USD 0 a year. Under an illustrative time-of-use tariff (Egypt has none today) payback is about 12 years.
* **The solar canopy is a net drag** of USD 20-120 k NPV per site at today's EGP 2.2 grid price. It pays only if the operator's grid price is near EGP 3.3/kWh or the canopy costs about USD 570/kWp.
* What flips the sign on the USD 8 M max-NPV portfolio (change in NPV): prices +20% (+2.4 M), capex -30% (+2.8 M), discount rate 8% (+1.9 M), host share 0% (+1.2 M), grid price EGP 1.6 (+1.0 M), demand +50% (+0.8 M). What makes it worse: capex +30% (-2.8 M), DC price -20% (-2.0 M), EGP at 70 with prices fixed in EGP (-1.9 M), demand -50% (-1.8 M).

Later checks, which made the result worse, not better (`docs/OR_MODEL.md` sections 7-8, `docs/BUSINESS_MODEL.md` last two sections; **these are not in the web app**):

* **Queue-aware hourly capacity, real population surface.** At USD 8 M the coverage MILP builds 41 hubs serving 61,890 kWh/day, against 58 hubs and 72,801 kWh/day for the original model re-solved in the same script. Re-simulated portfolio NPV is -2.08 M against -1.14 M.
* Break-even for a 2-DC chargers-only hub rises from 700 kWh/day to 910 kWh/day in most areas (1,110 in the peakiest). Median site NPV of the best solar option falls from -34 k to -52 k. No chargers-only site is NPV-positive.
* **The demand proxy has almost no skill against the one observable signal.** Calibrated against installed charger kW within 3 km: block-CV R2 0.06, Spearman 0.20. The 90% conformal interval is a factor of x0.09 to x11.4 around the modelled demand, close to uninformative about level. Coverage on unseen 5 km blocks is 87.9% at the 90% target.
* **Ranking.** The shortlist of roughly 25-50 sites is credible, the order inside it is not: with independent per-site errors only 0 of the top 10, 2 of the top 25 and 14 of the top 50 are in their set with probability 0.9 or more.

The 8 M coverage portfolio appears with two sets of numbers in the docs: 54 hubs / 70,456 kWh/day / NPV -1.26 M (`docs/PITCH.md` and the web app, from `scripts/07_optimise.py` and `08_finalise.py`) and 58 hubs / 72,801 kWh/day / NPV -1.14 M (variant F in `scripts/12_hourly_milp.py`, described as reproducing the original). The first is the headline shown in the app; the second is only used as the reference for the hourly comparison.

## Data sources

Fetched 2026-11-29. Bounding box lon 31.0-31.9, lat 29.7-30.3 (Greater Cairo). Full table with URLs: `docs/DATA_SOURCES.md`.

| Source | What it is | Licence / date |
|---|---|---|
| OSM Egypt extract (Geofabrik) | In the box: 17,028 road ways, 950 parking lots, 1,039 malls/supermarkets, 282 fuel stations, 408 hospitals/universities/colleges, 4,452 residential areas, 225 substations/plants/generators, 307 power lines | ODbL, (c) OpenStreetMap contributors, 2026-11-29 snapshot |
| OSM `amenity=charging_station` | 12 chargers in all of Egypt, 3 inside the box not already in TomTom | ODbL |
| TomTom Search API, EV stations | 457 unique stations with connector types and rated kW (95 with DC, 36.5 MW nameplate including OSM) | TomTom API terms; only derived aggregates are committed |
| TomTom Traffic Flow Segment Data | Road class, free-flow and current speed at the 600 most populous candidate sites; a single snapshot taken at night | TomTom API terms |
| WorldPop Egypt 2020, 3 arc-second, unconstrained | 20.9 M people in the box, aggregated to 2,955 populated 1 km cells | CC BY 4.0 |
| PVGIS 5.3 PVcalc yield grid | 54 points, fixed canopy 10 degree tilt, south: 1,705-1,839 kWh/kWp/yr | EC JRC, free reuse with attribution |
| PVGIS seriescalc hourly, 2020 | 8,784 hours at the centre of Cairo, 1,744 kWh/kWp | same |
| Shared Greater Cairo demand surface | Hourly arrival shape per functional unit, used only by the hourly scripts 11-12. Shape from an OD survey proxy, night hours an assumed floor, no counter validation | built locally 2026-11-30 from another repo; read from a shared folder, not in this repo |
| EV charging tariff, Sept 2025 | AC 3.4, DC 6.55 EGP/kWh | news article (Ahram), cited |
| EgyptERA commercial tariff 2024 | 1.80 EGP/kWh top bracket; basis for the assumed 2.2 | public |
| Petrol 95, EGP/USD 53.8, EV fleet counts, operator counts | EGP 24/l; NBE/Banque Misr 15 Nov 2026; about 18,500 EVs licensed 2021-25, about 7,900 sold in 2025; Infinity 200 stations | news, cited in `docs/DATA_SOURCES.md` |

Not obtained: OpenChargeMap (needs a key), building footprints and Earth Engine heights, land-value or district income data, the medium-voltage network (not in OSM), TomTom routing or a time-of-day traffic series.

### What is not real or is assumed

* **There is no observed EV charging demand.** Demand per cell is a modelled proxy: a model of where operators chose to build chargers, multiplied by the square root of population and scaled to a fleet estimate. No public data gives EV ownership by neighbourhood in Egypt.
* **Fleet and usage are assumed**: 60% of Egypt's EVs in Greater Cairo (11,100), 2.2 kWh/day of public charging per EV, fleet x7.5 by 2030 and x37 by 2038. Sources on the current fleet conflict.
* **Existing chargers are assumed to run at 10% utilisation** when computing unserved demand.
* **Grid purchase price EGP 2.2/kWh is assumed** (the current schedule was not retrieved). Sources disagree on whether AC 3.4 / DC 6.55 are the retail price or the operator's grid price. This is the single largest uncertainty in the business case.
* **Cost inputs are assumptions without a primary source**: chargers (AC 22 kW USD 1,500; DC 60 kW 18,000; DC 90 kW 26,000), canopy PV USD 850/kWp, battery USD 250/kWh, grid connection, opex 2.5% of capex, host revenue share 12%, payment fees 5%.
* **Export is valued at zero** because net-metering terms for this class are unconfirmed. PV not used by chargers is assumed sold to the host at 90% of grid price.
* **Grid emission factor 0.45 t/MWh is an assumption.**
* **Lot sizes are assumed by host type** where OSM has no parking polygon (flag `lot_src`).
* **Distance to grid uses substations and 66-500 kV lines**; the medium-voltage network is unmapped, so grid-connection cost is a proxy and there is no grid-capacity constraint.
* **Hourly profiles are partly assumed.** The first hourly run used invented dwell-logic shapes (kept as `*_fallback.json`). The current run uses the shared population surface, whose shape comes from a survey proxy and describes people arriving at a place, not EV plug-in behaviour.
* **The time-of-use tariff in the battery test is illustrative**; Egypt has no such commercial tariff.
* **Catchments use Euclidean distance with a decay**, not network routing.
* Whether third-party resale of solar electricity to EV drivers needs an EgyptERA licence is unverified.

## Method in brief

Details: `docs/OR_MODEL.md` (formulation, solve times, baselines, queueing, battery LP, hourly update) and `docs/PITCH.md`.

1. **Demand proxy (ML).** A gradient-boosting model learns where chargers are from compounds, malls, hospitals, fuel stations, parking area, road class and population. Spatial 5 km block cross-validation: AUC 0.88 against 0.46 for population only and 0.80 for mall plus compound (`data/processed/activity_model_cv.json`). Out-of-fold scores x sqrt(population) give relative EV activity per 1 km cell, scaled to 11,100 EVs now and x7.5 in 2030. It learns where operators chose to build; it is a proxy, not observed demand.
2. **Competition.** Existing chargers (36.5 MW) are assigned to nearby cells at 10% utilisation to give unserved demand: 137,493 of 183,150 kWh/day in 2030.
3. **Candidates.** 1,667 sites (mall/supermarket 696, parking 313, fuel 203, hospital 198, compound 169, university 88) with lot area, distance to grid and main road, TomTom road class, chargers within 1 and 3 km, population within 3 km and PV yield. 500 are pre-selected for the optimiser.
4. **Engineering.** Hourly dispatch for 3 hub tiers x canopy x battery options on 8,760 h of PVGIS data (PV to EV, then host, then battery). Tiers: S 1 DC 60 kW + 2 AC, M 2 DC 60 kW + 4 AC 22 kW, L 4 DC 90 kW + 4 AC 22 kW.
5. **Optimisation (OR).** Capacitated maximal-covering location MILP with tier choice and a budget constraint, solved with HiGHS through `scipy.optimize.milp` (about 1,435 binaries, 1-60 s per budget, relative gap target 1%). Two objectives (max coverage, max NPV), nine budgets from USD 0.5 M to 30 M, solved independently; the app's slider switches between the precomputed solutions. A minimum-utilisation constraint of 30% prevents white elephants.
6. **Checks.** Naive population-ranked baseline given the optimal assignment; Erlang-C queueing check on charger counts (tier M with 2 DC is adequate up to about 60% utilisation); daily battery and solar dispatch LP; three-phase rollout of the USD 12 M portfolio (22, 23 and 46 sites).
7. **Finance and CO2.** Ramped 12-year cash flows, NPV, IRR and payback; sensitivity to 10 parameters; CO2 against petrol at 0.185 kg/km.
8. **Uncertainty and hourly demand (added 2026-11-30).** Spatial-block split conformal intervals on the demand proxy; an M(t)/M/c queue model that caps each tier's daily energy at a 20% worst-hour wait probability (verified against Erlang C for a constant rate); the siting MILP re-solved under that cap. Against a served-per-capex greedy the hourly MILP gives +13 to +26% access-weighted coverage but 6-7% fewer raw kWh at USD 2-8 M, because it maximises distance-weighted coverage, not raw kWh.

Limits of the model: Euclidean distance, a single demand scenario inside the MILP, no grid-capacity constraint, no flow-capturing (no origin-destination volumes), tier capex not re-sized to the queue, AC sessions ignored in the queue model.

## Business model and verdict

Model: charging-as-a-service margin of about USD 0.05 per kWh net (retail AC EGP 3.4 and DC EGP 6.55, 70% DC share, grid cost EGP 2.2, 5% fees, 12% host revenue share); PV sold to the host behind the meter; optional dwell-time retail and fleet subscriptions (not modelled). Canopy financed through a host PPA. Full analysis: `docs/BUSINESS_MODEL.md`.

**Verdict.**

* **Today (2026) the idea does not pay.** Greater Cairo already has 457 mapped stations (36.5 MW) for roughly 11,000 EVs and about 39 MWh/day of modelled public-charging demand. That is about 85 kWh/day per station, against 550-1,200 kWh/day needed to break even on a new hub. Existing chargers are largely idle.
* **It becomes marginal around 2029-2030**, when the modelled fleet is 5-7x today's. At base assumptions the recommended portfolios have simple payback 7.1-7.8 years, IRR 8-10% in USD, and portfolio NPV slightly negative at a 12% USD discount rate (USD 8 M of capex: NPV -0.7 M for the max-NPV portfolio, -1.3 M for the max-coverage portfolio).
* **The solar canopy is the weak part, not the chargers.** A 150 kWp canopy costs about USD 127 k and saves about USD 10.7 k a year: a 12-year payback. Chargers without a canopy are close to break-even at 55-65% utilisation.
* **Batteries do not pay** under the flat commercial tariff. The optimiser chooses zero battery. Their value in Cairo is outage resilience, not arbitrage.
* **Which sites break even first:** large tier-L hubs in high-demand cells with a host that consumes power through the day. Best individual sites reach 6.7-7 year payback and IRR 11-12%, still short of the 12% discount rate.
* The hourly and uncertainty work added on 2026-11-30 did not rescue the base case: no site becomes NPV-positive, the median gets worse, and break-even is not closer to modelled demand.

Recommended path in the docs: about 20 tier-L/M hubs at hospitals and malls first, chargers first with the canopy sized to host load, a PPA with each host for the canopy, later phases triggered on measured utilisation above 35%, and a licensed operator partner (Infinity, Electra) to avoid resale-licence risk. Risks: currency (tariffs in EGP, capex in USD), tariff regulation, low early utilisation, grid-connection delays, ambiguity in resale law, and a demand proxy that is modelled, not observed.

## How to run

### Open the web app (no pipeline needed)

`web/data` is committed, so the app runs from a fresh clone. It needs internet for the basemap, fonts and the MapLibre and deck.gl CDN libraries.

```
cd web && python3 -m http.server 8000
# open http://localhost:8000
```

Deep links: `?obj=coverage|profit`, `?b=8` (budget in M USD: 0.5, 1, 2, 3, 5, 8, 12, 20, 30), `?tab=plan|sites|compare|sens|verdict`, `?theme=light|dark`, `?heat=unserved`. Example: `http://localhost:8000/?obj=profit&b=8&tab=verdict&theme=dark`.

The app shows the base case from scripts 01-09. The hourly and conformal results (scripts 10-12) are in `data/processed/` and the docs only.

### Re-run the pipeline

```
python3 -m venv .venv && .venv/bin/pip install requests pandas geopandas shapely pyproj pyarrow numpy scipy scikit-learn pvlib highspy osmium rasterio
```

Then run the scripts in order from the repo root. `01_extract_osm.py` needs `data/raw/osm/egypt.osm.pbf` from Geofabrik (179 MB; Overpass, used by `01_fetch_osm.py`, was at capacity).

```
.venv/bin/python scripts/01_extract_osm.py       # OSM layers from the Geofabrik PBF
.venv/bin/python scripts/02_tomtom_ev.py         # TomTom EV stations (needs a TomTom key)
.venv/bin/python scripts/03_cells.py             # WorldPop cells, activity model with spatial CV
.venv/bin/python scripts/04_candidates.py        # candidate sites
.venv/bin/python scripts/05_solar_traffic.py     # PVGIS yield grid and hourly series
.venv/bin/python scripts/06_tomtom_flow.py       # TomTom flow at 600 candidates (needs a TomTom key)
.venv/bin/python scripts/07_optimise.py          # demand, hourly dispatch, MILP across budgets
.venv/bin/python scripts/08_finalise.py          # financials, CO2, sensitivity, web/data export
.venv/bin/python scripts/09_or_extras.py         # baseline, Erlang-C, battery LP, phasing

.venv/bin/python scripts/10_conformal_demand.py  # conformal demand intervals
.venv/bin/python scripts/11_hourly_effects.py    # hourly economics and queue cap
.venv/bin/python scripts/12_hourly_milp.py F     # also FQ and H, one variant per process
.venv/bin/python scripts/12_hourly_milp.py summary
```

The TomTom key is read from a local `.env` path outside this repo and never stored; scripts 02 and 06 call the TomTom API and count against its quota. Raw data in `data/raw/` is git-ignored; small processed outputs in `data/processed/` are committed. `07_optimise.py` also reads the TomTom flow cache in `data/raw/tomtom/`, which is not committed. Scripts 11-12 use the shared population surface at `/Users/khalid/projects/_shared_data/population` when its `READY` file exists, and otherwise fall back to the assumed profiles.

## Repo layout

```
web/                 interactive app (MapLibre + deck.gl): index.html, js/app.js, css/style.css
  data/              precomputed solutions, sites, cells, existing chargers, sensitivity (committed)
  screenshots/       earlier screenshots
scripts/             01-09 base pipeline, 10-12 uncertainty and hourly demand
  model_lib.py       dispatch and finance
  hourly_demand.py   hourly profiles, population-surface adapter, M(t)/M/c queue
  tt.py              TomTom key loader (reads a local .env outside the repo)
data/processed/      small processed outputs and result JSONs (committed)
data/raw/            raw downloads (git-ignored)
docs/                PITCH, OR_MODEL, BUSINESS_MODEL, DATA_SOURCES, REFERENCES, NEEDS_USER, img/
```

Docs:

- `docs/PITCH.md` problem, method, results, 10-minute storyboard
- `docs/OR_MODEL.md` MILP formulation, solve times, baseline, queueing, battery LP
- `docs/BUSINESS_MODEL.md` rigorous economics and honest verdict
- `docs/DATA_SOURCES.md`, `docs/REFERENCES.md`, `docs/NEEDS_USER.md`

## Limitations

* Demand is a modelled proxy with no observed calibration target. Its 90% interval is x0.09 to x11.4, and it has almost no skill against installed charger capacity.
* Base-case NPV is negative for every portfolio and every selected site.
* The web app shows the flat-capacity base case; the queue-aware hourly results are worse and are not in the app.
* The order of sites inside the shortlist is not statistically reliable.
* Tariff and resale rules are unverified and need counsel (`docs/NEEDS_USER.md`).
* The medium-voltage grid is unmapped; connection cost is a proxy and grid capacity is not constrained.
* TomTom traffic is a single night-time snapshot at 600 of the 1,667 candidates.
* A true multi-period MILP (build year as a variable) and a flow-capturing model were not done.
* Dwell-time retail and subscriptions are not modelled.

## Data credits and licences

* OpenStreetMap contributors, via Geofabrik (ODbL).
* TomTom Search and Traffic APIs (TomTom API terms; only derived aggregates are committed).
* WorldPop Egypt 2020 (CC BY 4.0).
* PVGIS 5.3, European Commission JRC (free reuse with attribution).
* Tariffs, fuel price, exchange rate, fleet and operator figures: news and public sources cited in `docs/DATA_SOURCES.md` and `docs/BUSINESS_MODEL.md`.
* Basemap in the app: OpenStreetMap contributors, CARTO.
* Prior work that was read, not executed or copied: `docs/REFERENCES.md`.
