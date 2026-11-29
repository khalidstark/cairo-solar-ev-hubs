# Solar EV Hubs for Greater Cairo: pitch pack (Track 2, Home & Community EV Charging + Solar)

## 1. Problem
Egypt's EV market is tiny but doubling (about 7,900 sold in 2025, ~18,500 licensed since 2021). Cairo's 457 mapped chargers are mostly 22 kW AC units in hotels and malls, 303 without an operator tag, only 95 with DC. Charging is concentrated where it is easy to install, not where drivers will need it, and grid power for fast charging adds load. Question: where should solar-canopy community hubs go, how big, and do they pay?

## 2. Data (all real, see DATA_SOURCES.md)
OSM Egypt (17,028 road ways, 950 parking lots, 1,039 malls and supermarkets, 408 hospitals/universities, 4,452 residential areas, 225 substations/plants, 307 power lines); TomTom EV Search (457 stations with connector kW) and Traffic Flow at 600 candidates; WorldPop (20.9 M people, 2,955 cells); PVGIS yield (54 points) and hourly series; Egyptian tariffs, fuel and fleet statistics from cited news. Not obtained: OpenChargeMap (key), Earth Engine building heights, medium-voltage grid, income statistics (proxy used).

## 3. Method
1. **Demand proxy.** A gradient-boosting model learns where chargers are from compounds, malls, hospitals, fuel stations, parking area, road class and population (spatial 5-km block CV, **AUC 0.88** versus 0.46 population-only and 0.80 mall+compound). Out-of-fold scores x sqrt(population) give relative EV activity per cell. Scaled to 11,100 EVs now, x7.5 in 2030. Honest limit: it learns where operators *chose* to build; it is a proxy, not observed demand.
2. **Competition.** Existing chargers (36.5 MW) are assigned to nearby cells at 10% utilisation to give unserved demand.
3. **Candidates**: 1,667 (mall/supermarket 696, parking 313, fuel 203, hospital 198, compound 169, university 88) with features: lot area, distance to grid and main road, TomTom road class, chargers within 1 and 3 km, population within 3 km, PV yield.
4. **Engineering.** Hourly dispatch for 3 tiers x canopy x battery options on 8,760 h of PVGIS data (PV to EV, then host, then battery).
5. **Optimisation.** Capacitated max-coverage MILP with tier choice and budget (HiGHS), plus max-NPV variant; Pareto over nine budgets; Erlang-C check on charger counts; battery LP; phased rollout (OR_MODEL.md).
6. **Finance and CO2.** Ramped 12-year cash flows, NPV/IRR/payback, 10-parameter sensitivity; CO2 versus petrol at 0.185 kg/km against a **0.45 t/MWh** grid factor (assumption; reduced by solar share).

## 4. Results (base case; the video should show these exact numbers)
| Budget | Sites (coverage objective) | Demand served kWh/day | Share of unserved 2030 demand | Pop. within 3 km of a charger | NPV | Median payback | CO2 saved 2030 |
|---|---|---|---|---|---|---|---|
| USD 5 M | 33 | 45,600 | 33% | 52% -> 64% | -0.7 M | 7.6 y | 11,300 t |
| USD 8 M | 54 | 70,500 | 51% | 52% -> 65% | -1.3 M | 7.8 y | 17,600 t |
| USD 12 M | 91 | 100,200 | 73% | 52% -> 66% | -2.3 M | 8.3 y | 25,400 t |
- Versus a naive "most populous areas first" plan, the MILP serves **29-69% more energy** for the same budget.
- Max-NPV portfolio at USD 8 M: 37 sites (28 hospitals), payback 7.1 y, IRR 10%, NPV -0.7 M.
- Demand-weighted coverage 76% -> 88%.
- Battery never selected under the flat tariff; canopy is a net drag of USD 20-120 k NPV per site at today's EGP 2.2 grid price, and pays if the operator's grid price is near EGP 3.3/kWh.
- **Challenge:** at base assumptions no portfolio has positive NPV at a 12% USD discount rate; payback 7-8 years. It flips with +20% prices, -30% capex, or 8% discount rate. See BUSINESS_MODEL.md.

## 5. Business model
Charging-as-a-service margin (about USD 0.05/kWh net), host revenue share 12%, PV sold to host behind the meter, optional dwell-retail and fleet subscriptions. Canopy financed through a host PPA. Phase gates on measured utilisation. Partner with a licensed operator (Infinity, Electra) to avoid resale-licence risk.

## 6. Ten-minute video storyboard
| Time | Scene | Content |
|---|---|---|
| 0:00-0:45 | Hook | Night-time map of Cairo; 457 charger dots, mostly clustered in New Cairo, Zamalek, Sheikh Zayed. "Where will the next 100,000 EVs charge?" |
| 0:45-1:45 | Problem and market | EV counts, tariff rise, petrol EGP 24; why solar canopy plus battery plus host load. |
| 1:45-3:15 | Data | Layer-by-layer reveal in the app: roads, grid, parking lots, malls, WorldPop, TomTom flow; real counts on screen. Mention what was NOT available. |
| 3:15-4:30 | Demand model | Heatmap toggle demand vs unserved; spatial-CV chart (AUC 0.88); honesty slide. |
| 4:30-6:00 | Optimiser | Budget slider 0.5 -> 30 M; sites appear; Pareto curve; MILP vs naive (+47% at 8 M); per-site card (kWp, PV MWh, payback). |
| 6:00-7:15 | Engineering | Hourly dispatch day chart: PV -> EV -> host; battery LP result; Erlang-C charger count. |
| 7:15-8:45 | Business case | Cash flow, tornado sensitivity, the honest verdict (NPV slightly negative, payback 7-8 y), which sites break even first (hospitals, tier L), what flips it. |
| 8:45-9:30 | Impact and roadmap | CO2 17,600 t/yr at 8 M, 3-phase rollout, PPA with hosts, next data to obtain (MV grid, OpenChargeMap, building heights). |
| 9:30-10:00 | Close | Team, repo, call to action. |
