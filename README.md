# Cairo Solar EV Hubs

Geospatial siting and business case for solar-canopy community EV charging hubs in Greater Cairo (GIW26 hackathon, Track 2).

Egypt's EV market is tiny but doubling (about 7,900 sold in 2025, about 18,500 licensed since 2021). Greater Cairo's 464 mapped charging stations have a median power of 44 kW, only 97 have DC, and they are concentrated where installation is easy, not where drivers will need them. This project asks where solar-canopy community charging hubs should go, how big they should be, and whether they pay. It builds a demand proxy from open data, generates 1,667 candidate host sites, sizes each hub with an hourly solar dispatch simulation, chooses sites with a mixed-integer optimiser under a budget, and runs the full cash flow. After the inputs were audited on 2026-11-30 (official April 2026 tariffs, current exchange rate, a second charger source) the answer on the money is marginal: one plan clears its hurdle by a thin margin that rests on assumed costs and disappears under queue-limited capacity, and the README says so below.

![Web app: Greater Cairo with 54 proposed hubs for an 8 M USD budget, the demand heat layer and the plan panel](docs/img/plan-coverage-8m.jpg)

*Web app (`web/`), desktop, max-coverage plan at USD 8 M: 63 hubs, 68,498 kWh/day served in 2030, portfolio NPV -0.51 M USD, median payback 7.0 years.* The Compare tab shows 68,492 for the same plan (sum before per-site rounding).

| | |
|---|---|
| ![Compare tab: coverage before and after, and the optimiser against a naive baseline](docs/img/compare-12m.jpg) | ![Verdict tab in the dark theme: the max-NPV plan clears its hurdle by 0.30 M USD over 12 years](docs/img/verdict-dark.jpg) |
| Compare tab at USD 12 M with the unserved-demand layer: 464 existing chargers against 96 proposed hubs, and the MILP against the naive population ranking. | Verdict tab, max-NPV plan at USD 8 M: the thin positive NPV and what turns it negative when one assumption changes. |
| ![Sensitivity tab: bars showing how each assumption moves the portfolio NPV](docs/img/sensitivity.jpg) | ![The app on a 390 px wide phone screen](docs/img/mobile-plan.png) |
| Sensitivity tab: change in NPV of the USD 8 M max-NPV portfolio for each assumption. | The plan view at 390x844 (phone). |

The app is a 2D map; it has no 3D view and uses no 3D building tiles.

## Key results

Base case, as shown in the web app (`web/data/solutions.json`, scripts 01-09), re-run on 2026-11-30 with audited inputs. All money in USD at EGP 54.7 per USD. "Was" values are the results before the audit (assumed supply price EGP 2.2, September 2025 retail prices, EGP 53.8 per USD, 460 chargers, assumed grid factor 0.45).

| Budget | Sites (coverage objective) | Demand served kWh/day | Share of unserved 2030 demand | Pop. within 3 km of a charger | NPV | Median payback | CO2 saved 2030 |
|---|---|---|---|---|---|---|---|
| USD 5 M | 33 | 44,400 | 33% | 52% -> 63% | -0.2 M (was -0.7 M) | 6.8 y | 9,700 t |
| USD 8 M | 63 (was 54) | 68,500 | 50% | 52% -> 65% | -0.5 M (was -1.3 M) | 7.0 y | 15,100 t (was 17,600) |
| USD 12 M | 96 (was 91) | 97,800 | 72% | 52% -> 65% | -1.2 M (was -2.3 M) | 7.6 y | 22,000 t |

* **Coverage plans have negative NPV at every budget** (12% USD discount rate, 12-year horizon); payback is about 7 years. **Max-NPV plans are slightly positive up to USD 12 M.**
* Max-NPV portfolio at USD 8 M: 37 sites (28 of them hospitals), median payback 6.4 years, mean IRR 12.7%, NPV **+0.30 M (was -0.7 M)**; 36 of 37 sites positive, each by a small amount. The margin is 4% of capex and depends on assumed charger and canopy prices.
* Against a naive "most populous areas first" plan the MILP serves 25-77% more energy for the same budget (+29% at USD 2 M, +25% at 5 M, +44% at 8 M, +77% at 12 M).
* Demand-weighted coverage rises from 75% to 87%.
* **Batteries are never selected** under Egypt's flat commercial tariff: the dispatch LP saves USD 0 a year. Under an illustrative time-of-use tariff (Egypt has none today) payback is about 10 years.
* **The solar canopy is a net drag** of USD 12-115 k NPV per site at the official EGP 2.74 supply price and the assumed USD 850/kWp. A 150 kWp canopy pays back in about 10 years.
* What moves the USD 8 M max-NPV portfolio (change in NPV): prices +20% (+2.8 M), capex -30% (+2.8 M), discount rate 8% (+2.2 M), host share 0% (+1.4 M), demand +50% (+0.9 M), medium-voltage supply at EGP 2.55 (+0.3 M). What turns it negative: capex +30% (-2.8 M), DC price -20% (-2.3 M), discount rate 18% (-2.2 M), EGP at 70 with prices fixed in EGP (-2.0 M), demand -50% (-1.9 M), host share 25% (-1.5 M).

Later checks, which made the result worse, not better (`docs/OR_MODEL.md` sections 7-8, `docs/BUSINESS_MODEL.md` last two sections; **these are not in the web app**):

* **Queue-limited hourly capacity, shared population surface.** At USD 8 M the coverage MILP builds 38 hubs serving 62,847 kWh/day, against 61 hubs and 71,153 kWh/day for the original model re-solved in the same script; re-simulated NPV is -1.14 M against -0.39 M. The max-NPV plan becomes 34 hubs with NPV **-0.67 M** (against +0.30 M) and no positive site.
* Break-even for a 2-DC chargers-only hub rises from 640 kWh/day to 830 kWh/day in most areas (1,010 in the peakiest). Median site NPV of the best solar option falls from -27 k to -48 k. The share of chargers-only sites with positive NPV falls from 64% to 14%.
* **The demand proxy has almost no skill against the one observable signal.** Calibrated against installed charger kW within 3 km: block-CV R2 0.06, Spearman 0.20. The 90% conformal interval is a factor of x0.09 to x11.4 around the modelled demand, close to uninformative about level. Coverage on unseen 5 km blocks is 87.9% at the 90% target.
* **Ranking.** The shortlist is credible, the order inside it is not: with independent per-site errors 0 of the top 10, 0 of the top 25 and 5 of the top 50 are in their set with probability 0.9 or more.

The 8 M coverage portfolio appears with two sets of numbers: 63 hubs / 68,492 kWh/day / NPV -0.51 M (the web app and `docs/PITCH.md`, from `scripts/07_optimise.py` and `08_finalise.py`) and 61 hubs / 71,153 kWh/day / NPV -0.39 M (variant F in `scripts/12_hourly_milp.py`). The first is the headline shown in the app; the second is only the reference for the hourly comparison.

## Data sources

First fetch 2026-11-29; audit and refresh 2026-11-30. Bounding box lon 31.0-31.9, lat 29.7-30.3 (Greater Cairo). Full table with URLs: `docs/DATA_SOURCES.md`. Every input with a verified / reported / assumed tag: `docs/ASSUMPTIONS.md`.

| Source | What it is | Licence / date |
|---|---|---|
| OSM Egypt extract (Geofabrik) | In the box: 17,028 road ways, 950 parking lots, 1,039 malls/supermarkets, 282 fuel stations, 408 hospitals/universities/colleges, 4,452 residential areas, 225 substations/plants/generators, 307 power lines | ODbL, (c) OpenStreetMap contributors, 2026-11-29 snapshot |
| OSM `amenity=charging_station` | 12 chargers in all of Egypt, 3 inside the box not already in TomTom | ODbL |
| TomTom Search API, EV stations | 457 unique stations with connector types and rated kW | TomTom API terms; only derived aggregates are committed |
| Open Charge Map public export (no key) | 258 operational points in the box; 254 match a TomTom station within 120 m, 4 are new. Combined list: 464 stations, 97 with DC, 36.9 MW | CC BY 4.0, export snapshot 2026-04-22, fetched 2026-11-30 |
| TomTom Traffic Flow Segment Data | Road class, free-flow and current speed at 519 candidates including all 500 pre-selected sites; one daytime snapshot, Monday 2026-11-30, 15:55-16:02 EET | TomTom API terms |
| WorldPop Egypt 2020, 3 arc-second, unconstrained | 20.9 M people in the box, aggregated to 2,955 populated 1 km cells | CC BY 4.0 |
| PVGIS 5.3 PVcalc yield grid | 54 points, fixed canopy 10 degree tilt, south: 1,705-1,839 kWh/kWp/yr | EC JRC, free reuse with attribution |
| PVGIS seriescalc hourly, 2020 | 8,784 hours at the centre of Cairo, 1,744 kWh/kWp | same |
| Shared Greater Cairo demand surface | Hourly arrival shape per functional unit, used only by the hourly scripts 11-12. Shape from an OD survey proxy, night hours an assumed floor, no counter validation | built locally 2026-11-30 from another repo; read from a shared folder, not in this repo |
| EgyptERA electricity tariff from April 2026 (official table) | Low voltage other users 274 pt/kWh (the station's supply price), commercial above 1,000 kWh/month 279 pt/kWh (host tariff), medium voltage 255 pt/kWh | public, fetched 2026-11-30 |
| Retail EV charging price | Infinity, August 2026: AC 3.97, DC 7.67 EGP/kWh (= 1.45 x and 2.8 x the supply price, the Decision 101/2025 caps) | news article (Masrawy), read 2026-11-30 |
| Ministerial Decree 14/2022 (primary text) | Confirms the structure: published charging figures are retail prices to vehicles; the supply price is separate | EgyptERA PDF, read 2026-11-30 |
| Exchange rate, grid carbon intensity | EGP 54.7 per USD (open.er-api.com, 2026-11-30; CBE table of 29 Nov via aggregator). 563 g CO2e/kWh, Egypt 2025, lifecycle (Ember via Our World in Data) | fetched 2026-11-30 |
| Petrol 95, EV fleet counts, operator counts | EGP 24/l; about 18,500 EVs licensed 2021-25, about 7,900 sold in 2025; Infinity 200 stations | news, cited in `docs/DATA_SOURCES.md` |

Not obtained: observed charger utilisation, EV registrations by governorate or any 2026 total, charger and canopy prices in Egypt, the Decision 101/2025 text, building footprints and Earth Engine heights, the medium-voltage network (not in OSM), TomTom routing or a time-of-day traffic series, lot areas measured on satellite imagery.

### What is not real or is assumed

* **There is no observed EV charging demand.** Demand per cell is a modelled proxy: a model of where operators chose to build chargers, multiplied by the square root of population and scaled to a fleet estimate. No public data gives EV ownership by neighbourhood in Egypt.
* **Fleet and usage are assumed**: 60% of Egypt's EVs in Greater Cairo (11,100 at the end of 2025), x1.6 in 2026 (17,760), x7.5 by 2030 (83,250) and x37 by 2038, 2.2 kWh/day of public charging per EV. The national count (18,500 licensed 2021-25) is a news figure that includes plug-in hybrids.
* **Existing chargers are assumed to run at 10% utilisation** when computing unserved demand. The "84 kWh/day per station" in the verdict is modelled demand divided by mapped stations, not a measurement.
* **Tariffs are published, not assumed**: supply EGP 2.74/kWh and host tariff EGP 2.79/kWh from the EgyptERA April 2026 table, retail AC 3.97 / DC 7.67 from one operator's published prices. Still assumed: that a hub connects at low voltage, that every host is billed on the top commercial bracket, and that tariffs stay constant in USD.
* **All cost inputs are assumed** (no Egyptian quote or price list): chargers (AC 22 kW USD 1,500; DC 60 kW 18,000; DC 90 kW 26,000), canopy PV USD 850/kWp, battery USD 250/kWh, grid connection, opex 2.5% of capex, host revenue share 12%, payment fees 5%.
* **Export is valued at zero** because net-metering terms for this class are unconfirmed. PV not used by chargers is assumed sold to the host at 90% of the host tariff (the 90% is assumed).
* **Grid emission factor 0.563 kg CO2e/kWh** is Ember's 2025 lifecycle figure for Egypt (was an assumed 0.45). Petrol-car emissions (0.185 kg/km) and EV consumption (0.18 kWh/km) are assumed. The sibling rooftop repo uses 0.381 from a secondary citation that could not be verified.
* **Lot sizes are assumed by host type** where OSM has no parking polygon: 213 of the 258 sites that appear in any plan (1,291 of 1,667 candidates). The site card shows "Lot assumed". A hook for areas measured on satellite imagery exists (`data/processed/lots_satellite.csv`) but no measurement has been made.
* **Distance to grid uses substations and 66-500 kV lines**; the medium-voltage network is unmapped, so grid-connection cost is a proxy and there is no grid-capacity constraint.
* **Hourly profiles are partly assumed**, and so are tier sizes, deliverable energy (22% of DC and 12% of AC nameplate), host building loads, the 70% DC share and the discount rate. The first hourly run used invented dwell-logic shapes (kept as `*_fallback.json`). The current run uses the shared population surface, whose shape comes from a survey proxy and describes people arriving at a place, not EV plug-in behaviour.
* **The time-of-use tariff in the battery test is illustrative**; Egypt has no such commercial tariff.
* **Catchments use Euclidean distance with a decay**, not network routing.
* Whether third-party resale of solar electricity to EV drivers needs an EgyptERA licence is unverified. The Decision 101/2025 text was read through news reports only.

## Method in brief

Details: `docs/OR_MODEL.md` (formulation, solve times, baselines, queueing, battery LP, hourly update) and `docs/PITCH.md`.

1. **Demand proxy (ML).** A gradient-boosting model learns where chargers are from compounds, malls, hospitals, fuel stations, parking area, road class and population. Spatial 5 km block cross-validation: AUC 0.87 against 0.45 for population only and 0.79 for mall plus compound (`data/processed/activity_model_cv.json`). Out-of-fold scores x sqrt(population) give relative EV activity per 1 km cell, scaled to 11,100 EVs now and x7.5 in 2030. It learns where operators chose to build; it is a proxy, not observed demand.
2. **Competition.** Existing chargers (36.9 MW) are assigned to nearby cells at an assumed 10% utilisation to give unserved demand: 136,299 of 183,150 kWh/day in 2030.
3. **Candidates.** 1,667 sites (mall/supermarket 696, parking 313, fuel 203, hospital 198, compound 169, university 88) with lot area, distance to grid and main road, TomTom road class, chargers within 1 and 3 km, population within 3 km and PV yield. 500 are pre-selected for the optimiser.
4. **Engineering.** Hourly dispatch for 3 hub tiers x canopy x battery options on 8,760 h of PVGIS data (PV to EV, then host, then battery). Tiers: S 1 DC 60 kW + 2 AC, M 2 DC 60 kW + 4 AC 22 kW, L 4 DC 90 kW + 4 AC 22 kW.
5. **Optimisation (OR).** Capacitated maximal-covering location MILP with tier choice and a budget constraint, solved with HiGHS through `scipy.optimize.milp` (about 1,435 binaries, 1-60 s per budget, relative gap target 1%). Two objectives (max coverage, max NPV), nine budgets from USD 0.5 M to 30 M, solved independently; the app's slider switches between the precomputed solutions. A minimum-utilisation constraint of 30% prevents white elephants.
6. **Checks.** Naive population-ranked baseline given the optimal assignment; Erlang-C queueing check on charger counts (tier M with 2 DC is adequate up to about 60% utilisation); daily battery and solar dispatch LP; three-phase rollout of the USD 12 M portfolio (24, 21 and 51 sites).
7. **Finance and CO2.** Ramped 12-year cash flows, NPV, IRR and payback; sensitivity to 10 parameters; CO2 against petrol at 0.185 kg/km.
8. **Uncertainty and hourly demand (added 2026-11-30).** Spatial-block split conformal intervals on the demand proxy; an M(t)/M/c queue model that caps each tier's daily energy at a 20% worst-hour wait probability (verified against Erlang C for a constant rate); the siting MILP re-solved under that cap. Against a served-per-capex greedy the hourly MILP gives +13 to +26% access-weighted coverage but 6-7% fewer raw kWh at USD 2-8 M, because it maximises distance-weighted coverage, not raw kWh.

Limits of the model: Euclidean distance, a single demand scenario inside the MILP, no grid-capacity constraint, no flow-capturing (no origin-destination volumes), tier capex not re-sized to the queue, AC sessions ignored in the queue model.

## Business model and verdict

Model: charging-as-a-service margin of about USD 0.055 per kWh net (retail AC EGP 3.97 and DC EGP 7.67, supply EGP 2.74, all published; 70% DC share, 5% fees and 12% host revenue share assumed); PV sold to the host behind the meter; optional dwell-time retail and fleet subscriptions (not modelled). Canopy financed through a host PPA. Full analysis: `docs/BUSINESS_MODEL.md`.

**Verdict.**

* **Today (2026) the idea does not pay.** Greater Cairo has 464 mapped stations (36.9 MW). Modelled public-charging demand in 2026 is about 39 MWh/day (17,760 EVs x 2.2 kWh/day, both assumed), or about 84 kWh/day per station, against 510-1,080 kWh/day needed for an 8-year payback on a new hub. That per-station figure is modelled, not observed.
* **Around 2029-2030 it is marginal.** With the official April 2026 tariffs the USD 8 M max-NPV portfolio has NPV +0.30 M at a 12% USD discount rate (was -0.7 M), median payback 6.4 years, mean IRR 12.7%; the max-coverage portfolio has NPV -0.51 M (was -1.3 M), payback 7.0 years. The positive number is 4% of capex and rests on assumed capex, demand and discount rate.
* **The solar canopy is the weak part, not the chargers.** A 150 kWp canopy costs about USD 127 k (assumed price) and saves about USD 12.6 k a year: a 10-year payback. Tier-L chargers without a canopy are slightly positive (median +4 k to +7 k per site).
* **Batteries do not pay** under the flat commercial tariff. The optimiser chooses zero battery. Their value in Cairo is outage resilience, not arbitrage.
* **Which sites break even first:** large tier-L hubs in high-demand cells with a host that consumes power through the day. Best individual sites reach about 6.1-6.2 year payback and IRR 13-14%.
* **With queue-limited hourly capacity every portfolio is negative again** (max-NPV plan at USD 8 M: -0.67 M, no positive site). The uncertainty work shows the demand proxy has almost no measurable skill, so the sign of the base case is not secure either way.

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
.venv/bin/python scripts/02b_ocm_export.py       # Open Charge Map public export (no key), cross-check of the charger list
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
docs/                PITCH, OR_MODEL, BUSINESS_MODEL, DATA_SOURCES, ASSUMPTIONS, REFERENCES, NEEDS_USER, img/
```

Docs:

- `docs/PITCH.md` problem, method, results, 10-minute storyboard
- `docs/OR_MODEL.md` MILP formulation, solve times, baseline, queueing, battery LP
- `docs/BUSINESS_MODEL.md` rigorous economics and honest verdict
- `docs/DATA_SOURCES.md`, `docs/ASSUMPTIONS.md` (every input tagged verified / reported / assumed), `docs/REFERENCES.md`, `docs/NEEDS_USER.md`

## Limitations

* Demand is a modelled proxy with no observed calibration target. Its 90% interval is x0.09 to x11.4, and it has almost no skill against installed charger capacity.
* Base-case NPV is negative for every coverage portfolio; the max-NPV portfolios are positive by a margin (4% of capex at USD 8 M) that is smaller than the effect of any single assumed input.
* The web app shows the flat-capacity base case; the queue-aware hourly results are worse and are not in the app.
* The order of sites inside the shortlist is not statistically reliable.
* The Decision 101/2025 text and the resale rules are unverified and need counsel (`docs/NEEDS_USER.md`). All capex is assumed; lot areas are assumed for 213 of 258 plan sites.
* The medium-voltage grid is unmapped; connection cost is a proxy and grid capacity is not constrained.
* TomTom traffic is a single daytime snapshot (Monday 2026-11-30, about 16:00) at 519 of the 1,667 candidates; only road class enters the model.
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
