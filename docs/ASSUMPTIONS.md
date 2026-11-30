# Input register: what is real and what is assumed

Audit of 2026-11-30. Every input the model uses is listed with one tag:

- **V** verified: the source was fetched and read on 2026-11-30 (URL given).
- **R** reported: taken from a cited news article or secondary source; the primary document was not obtained.
- **M** measured dataset: an open dataset or API response used as delivered (details in `DATA_SOURCES.md`).
- **A** assumed: no source. It is a modelling choice and must be read as such wherever it appears.

Values are as coded in `scripts/model_lib.py`, `scripts/07_optimise.py`, `scripts/04_candidates.py` and `scripts/hourly_demand.py`.

## Prices, exchange rate, emissions

| Input | Value | Tag | Source or reason it stays assumed |
|---|---|---|---|
| Exchange rate | EGP 54.7 per USD | V | Mid-rate 54.69 on 2026-11-30, https://open.er-api.com/v6/latest/USD. Cross-check: Central Bank of Egypt table for 29 Nov 2026 as shown by https://www.globalexchangerates.org/cb_eg/ gives 0.0183 USD per EGP (54.6). Was 53.8 (news quote of 15 Nov). |
| Retail charging price | AC EGP 3.97, DC EGP 7.67 per kWh | V | Infinity's published prices, Masrawy 2026-08-07, https://www.masrawy.com/autos/autos_news/details/2026/8/7/3029336 (page read). One operator; other operators' prices were not found. Was 3.4 / 6.55 (the September 2025 values). |
| Supply price to the station | EGP 2.74 per kWh | V | EgyptERA "Electricity Tariff Starting From April 2026", low voltage, other users: 274 pt/kWh, https://egyptera.org/en/TarrifApril2026.aspx. Decision 101/2025 sets the station's supply price to the tariff of other subscribers at its connection voltage and caps retail at 1.45 x (AC) and 2.8 x (DC) of it (R: Masrawy 2025-09-03, https://www.masrawy.com/autos/autos_news/details/2025/9/3/2847968, where the low-voltage purchase price was 234 pt and retail 339.3 / 655.2 pt). 274 x 1.45 = 397 and 274 x 2.8 = 767 match Infinity's prices. Was 2.2 (assumed). |
| Connection voltage of a hub | low voltage | A | A hub on medium voltage would pay 255 pt/kWh (same EgyptERA table) and its retail cap would fall in proportion. Sensitivity row "Supply price EGP 2.55". |
| Host tariff (value of surplus solar) | EGP 2.79 per kWh | V / A | Value: EgyptERA April 2026 commercial bracket above 1,000 kWh a month, 279 pt/kWh (same page). Assumed: that every host is billed on that bracket. A host on medium voltage pays 255 pt; a 3 pt/kWh consumption stamp is ignored. |
| Price the host pays for surplus solar | 90% of its tariff | A | No Egyptian on-site PPA price found. |
| Solar exported to the grid | valued at zero | A | Net-metering terms for this class were not confirmed. |
| Grid emission factor | 0.563 kg CO2e per kWh | V | Egypt 2025, lifecycle carbon intensity of electricity, Ember via Our World in Data, https://ourworldindata.org/grapher/carbon-intensity-electricity (CSV fetched). Lifecycle basis, so it is conservative when set against tailpipe-only petrol. Was 0.45 (assumed). The sibling rooftop repo uses 0.381 (EEHC annual report, secondary citation); that figure could not be verified on 2026-11-30. |
| Petrol car emissions | 0.185 kg CO2 per km | A | 8 l/100 km (assumed) x 2.31 kg CO2 per litre of petrol (standard combustion factor). |
| EV consumption | 0.18 kWh per km | A | Typical value, no Egyptian measurement. |
| Petrol price | EGP 24 per litre | R | Ahram, https://english.ahram.org.eg/News/580080.aspx. Not used in any result. |
| Earlier tariff, for the record | AC 169 / 189 pt, DC 375 pt, supply 121.3 pt | V | Ministerial Decree 14 of 2022, primary text, https://egyptera.org/en/download/pdf/DecNo14_2022.pdf (read). It confirms the structure: the published figures are retail prices to vehicles, and the supply price is separate. Not used in the model. |

## Fleet and demand

| Input | Value | Tag | Source or reason it stays assumed |
|---|---|---|---|
| EVs licensed in Egypt, 2021-25 | 18,500 | R | Majalla, https://en.majalla.com/node/331722. The count includes plug-in hybrids and range extenders licensed as EVs. No 2026 total was found on 2026-11-30. |
| Share of EVs in Greater Cairo | 60% (11,100 at the end of 2025) | A | No EV count by governorate exists. Cairo alone has 25.7% of all licensed vehicles (R, CAPMAS via Scenenow). |
| Fleet growth | x1.6 in 2026 (17,760), x7.5 in 2030 (83,250), x37 in 2038, all on the end-2025 stock | A | About 40% yearly sales growth from 7,900 sales in 2025 (R, TV BRICS). No published forecast was used. |
| Public charging per EV | 2.2 kWh a day | A | 30% of about 7 kWh a day. No Egyptian charging survey. |
| Where demand sits | activity score x sqrt(population), scaled to the fleet | A (proxy) | A classifier of where chargers were installed (M inputs: OSM, WorldPop, charger list). It is a proxy with almost no skill against installed kW (see `BUSINESS_MODEL.md`). There is no observed charging demand. |
| Use of existing chargers | 10% of nameplate over 24 h | A | No utilisation data is published. Sets how much demand counts as already served. |
| Reach of a charger or hub | 3 km / 3.5 km, weight exp(-d / 1.5 km), straight-line | A | No routing or origin-destination data. |
| Road-access factor | 0.7-1.0 by distance to a main road, x1.1 on TomTom road class FRC0-2 | A (weights) / M (road class) | Weights are a choice. Road class is from TomTom. |
| Share of energy on DC | 70% | A | |
| Hourly charging shape (base model) | fixed double-peak curve | A | No measured load curve. |
| Hourly shapes (scripts 11-12) | shared population surface, 8 clusters | M / A | The surface is built from an OD survey proxy with an assumed night floor; it describes people arriving, not plug-ins. The older invented shapes are kept only in `*_fallback.json`. |

## Sites

| Input | Value | Tag | Source or reason it stays assumed |
|---|---|---|---|
| Existing chargers | 464 stations, 36.9 MW | M | TomTom EV Search 457, Open Charge Map export 4 more, OSM 3 more. 254 of 258 operational Open Charge Map points in the box match a TomTom station within 120 m. |
| Rated power where a source gives none | 22 kW per connector | A | Applies to 3 OSM stations and Open Charge Map points without a kW value. |
| Candidate sites | 1,667 | M | OSM objects. |
| Lot area, mapped | OSM parking polygons within 150 m | M | 376 of 1,667 candidates. |
| Lot area, not mapped | mall 3,000, hospital 2,000, university 3,000, compound 1,500, fuel 700 m2 | A | 1,291 of 1,667 candidates. Flag `lot_src = assumed`, shown on the site card. `data/processed/lots_satellite.csv` (cid, lot_m2, source) overrides this with an area measured on satellite imagery when it exists; see the status note in `DATA_SOURCES.md`. |
| Share of a lot under canopy, panel density | 55%, 5.5 m2 per kWp | A | |
| Distance to grid | nearest OSM substation or 66-500 kV line | M (proxy) | The medium-voltage network is not mapped, so this overstates the true connection distance. |
| Traffic at the site | TomTom Flow Segment Data, one snapshot | M | 519 candidates queried on Monday 2026-11-30, 15:55-16:02 EET; all 500 pre-selected sites have data. Road class and free-flow speed are stable; the current-speed ratio is one moment only and is shown, not used. |
| PV yield | PVGIS 5.3, nearest of 54 grid points; hourly 2020 series for central Cairo | M | |

## Costs and finance (all assumed)

| Input | Value | Tag | Reason |
|---|---|---|---|
| AC 22 kW charger | USD 1,500 | A | No Egyptian installed price found. |
| DC 60 kW / 90 kW charger | USD 18,000 / 26,000 | A | Same. |
| Canopy PV | USD 850 per kWp | A | Sources conflict about fourfold (EGP 14-19 k/kW against USD 1,100/kW). A real EPC quote is needed. |
| Battery | USD 250 per kWh | A | Never selected by the model. |
| Grid connection | USD 8,000 + USD 4 per m + USD 60 per kVA | A | No distribution-company price list obtained. |
| Opex | 2.5% of capex a year | A | |
| Payment and platform fees | 5% of revenue | A | |
| Host revenue share | 12% of charging margin | A | |
| Discount rate, horizon | 12% in USD, 12 years | A | |
| PV degradation | 0.5% a year | A | |
| Canopy residual value | half of the remaining share of a 25-year life | A | |
| Tariffs in later years | constant in USD | A | Sensitivity row tests EGP 70 per USD with prices fixed in EGP. |

## Engineering and optimiser (all assumed)

| Input | Value | Tag | Reason |
|---|---|---|---|
| Hub tiers | S 1 DC 60 kW + 2 AC; M 2 DC 60 kW + 4 AC; L 4 DC 90 kW + 4 AC | A | Design choice. |
| Deliverable energy of a hub | 22% of DC and 12% of AC nameplate over 24 h | A | No utilisation data. |
| Hub load used to size canopy and battery | min(60% of capacity, half of reach) | A | |
| Canopy size per tier | up to 60 / 150 / 400 kWp | A | |
| Host building load | mall 150 kW, hospital 180 kW, university 120 kW, compound 60 kW, fuel 15 kW, with assumed daily shapes | A | No meter data. Decides how much surplus solar the host can absorb. |
| Minimum utilisation of a built hub | 30% | A | |
| Queue check | 30 kWh per DC session, 35 minutes, peak hour 8% of the day, wait probability at most 20% | A | |
| Battery efficiency | 92% charge, 98% discharge | A | |
| Time-of-use tariff in the battery test | 0.5 x at night, 2 x at 18-23 h | A (illustrative) | Egypt has no such tariff for this class. |
