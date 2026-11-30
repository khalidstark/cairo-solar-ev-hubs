# Solar EV Hubs for Greater Cairo: pitch pack (Track 2, Home & Community EV Charging + Solar)

## 1. Problem
Egypt's EV market is tiny but doubling (about 7,900 sold in 2025, ~18,500 licensed since 2021). Cairo's 464 mapped chargers have a median power of 44 kW, 303 have no operator tag, only 97 with DC. Charging is concentrated where it is easy to install, not where drivers will need it, and grid power for fast charging adds load. Question: where should solar-canopy community hubs go, how big, and do they pay?

## 2. Data (real datasets in DATA_SOURCES.md; every assumed input is listed in ASSUMPTIONS.md)
OSM Egypt (17,028 road ways, 950 parking lots, 1,039 malls and supermarkets, 408 hospitals/universities, 4,452 residential areas, 225 substations/plants, 307 power lines); TomTom EV Search (457 stations with connector kW), cross-checked against the Open Charge Map export (254 of 258 points match, 4 added: 464 stations), and TomTom Traffic Flow at 519 candidates (daytime snapshot); WorldPop (20.9 M people, 2,955 cells); PVGIS yield (54 points) and hourly series; Egyptian tariffs, fuel and fleet statistics from cited news. Not obtained: OpenChargeMap (key), Earth Engine building heights, medium-voltage grid, income statistics (proxy used).

## 3. Method
1. **Demand proxy.** A gradient-boosting model learns where chargers are from compounds, malls, hospitals, fuel stations, parking area, road class and population (spatial 5-km block CV, **AUC 0.88** versus 0.46 population-only and 0.80 mall+compound). Out-of-fold scores x sqrt(population) give relative EV activity per cell. Scaled to 11,100 EVs now, x7.5 in 2030. Honest limit: it learns where operators *chose* to build; it is a proxy, not observed demand.
2. **Competition.** Existing chargers (36.9 MW) are assigned to nearby cells at an assumed 10% utilisation to give unserved demand.
3. **Candidates**: 1,667 (mall/supermarket 696, parking 313, fuel 203, hospital 198, compound 169, university 88) with features: lot area, distance to grid and main road, TomTom road class, chargers within 1 and 3 km, population within 3 km, PV yield.
4. **Engineering.** Hourly dispatch for 3 tiers x canopy x battery options on 8,760 h of PVGIS data (PV to EV, then host, then battery).
5. **Optimisation.** Capacitated max-coverage MILP with tier choice and budget (HiGHS), plus max-NPV variant; Pareto over nine budgets; Erlang-C check on charger counts; battery LP; phased rollout (OR_MODEL.md).
6. **Finance and CO2.** Ramped 12-year cash flows, NPV/IRR/payback, 10-parameter sensitivity; CO2 versus petrol at 0.185 kg/km against a 0.563 t/MWh grid factor (Ember 2025, lifecycle; reduced by solar share). Petrol-car emissions and EV consumption are assumed.

## 4. Results (base case, inputs of 2026-11-30; the video should show these exact numbers)
| Budget | Sites (coverage objective) | Demand served kWh/day | Share of unserved 2030 demand | Pop. within 3 km of a charger | NPV | Median payback | CO2 saved 2030 |
|---|---|---|---|---|---|---|---|
| USD 5 M | 33 | 44,400 | 33% | 52% -> 63% | -0.2 M | 6.8 y | 9,700 t |
| USD 8 M | 63 | 68,500 | 50% | 52% -> 65% | -0.5 M | 7.0 y | 15,100 t |
| USD 12 M | 96 | 97,800 | 72% | 52% -> 65% | -1.2 M | 7.6 y | 22,000 t |
- Versus a naive "most populous areas first" plan, the MILP serves **25-77% more energy** for the same budget.
- Max-NPV portfolio at USD 8 M: 37 sites (28 hospitals), payback 6.4 y, mean IRR 12.7%, NPV **+0.30 M** (was -0.7 M before the official April 2026 tariffs replaced the assumed ones).
- Demand-weighted coverage 75% -> 87%.
- Battery never selected under the flat tariff; canopy is a net drag of USD 12-115 k NPV per site at the official EGP 2.74 supply price.
- **Challenge:** the positive NPV is thin (4% of capex), rests on assumed capex, demand and discount rate, and turns negative once hub capacity is limited by queueing at peak hours (-0.67 M, `OR_MODEL.md` section 7). The coverage plans are negative at every budget. See BUSINESS_MODEL.md.

## 5. Business model
Charging-as-a-service margin (about USD 0.055/kWh net), host revenue share 12%, PV sold to host behind the meter, optional dwell-retail and fleet subscriptions. Canopy financed through a host PPA. Phase gates on measured utilisation. Partner with a licensed operator (Infinity, Electra) to avoid resale-licence risk.

## 6. Ten-minute video storyboard
| Time | Scene | Content |
|---|---|---|
| 0:00-0:45 | Hook | Night-time map of Cairo; 464 charger dots, clustered in a few districts (check the map before recording). "Where will the next 100,000 EVs charge?" |
| 0:45-1:45 | Problem and market | EV counts, tariff rise, petrol EGP 24; why solar canopy plus battery plus host load. |
| 1:45-3:15 | Data | Layer-by-layer reveal in the app: roads, grid, parking lots, malls, WorldPop, TomTom flow; real counts on screen. Mention what was NOT available. |
| 3:15-4:30 | Demand model | Heatmap toggle demand vs unserved; spatial-CV chart (AUC 0.88); honesty slide. |
| 4:30-6:00 | Optimiser | Budget slider 0.5 -> 30 M; sites appear; Pareto curve; MILP vs naive (+44% at 8 M); per-site card (kWp, PV MWh, payback). |
| 6:00-7:15 | Engineering | Hourly dispatch day chart: PV -> EV -> host; battery LP result; Erlang-C charger count. |
| 7:15-8:45 | Business case | Cash flow, tornado sensitivity, the honest verdict (max-NPV plan +0.3 M on USD 8 M, coverage plan -0.5 M, payback 6-7 y, negative with queue-limited capacity), which sites break even first (hospitals, tier L), what flips it. |
| 8:45-9:30 | Impact and roadmap | CO2 15,100 t/yr at 8 M, 3-phase rollout, PPA with hosts, next data to obtain (real capex quotes, operator utilisation, MV grid, lot areas from satellite imagery). |
| 9:30-10:00 | Close | Team, repo, call to action. |
