# Business model, stress-tested

Model code: `scripts/model_lib.py`, `scripts/08_finalise.py`. All numbers in USD at EGP 53.8 per USD unless stated. **Bold = assumption without a primary source.** The honest headline comes first.

## Verdict
- **Today (2026) the idea does not pay.** Greater Cairo already has 457 mapped charging stations (36.5 MW nameplate) for roughly 11,000 EVs and about 39 MWh/day of public-charging demand (modelled). That is about 85 kWh/day per station, against 550-1,200 kWh/day needed to break even on a new hub. Existing chargers are largely idle.
- **It becomes marginal around 2029-2030** when the modelled fleet is 5-7x today's. At the base assumptions the recommended portfolios have **simple payback 7.1-7.8 years, IRR 8-10% in USD, and portfolio NPV slightly negative at a 12% USD discount rate** (for example USD 8 M of capex: NPV -0.7 M for the max-NPV portfolio, -1.3 M for the max-coverage portfolio; 12-year horizon, canopy residual value counted).
- **The solar canopy is the weak part, not the chargers.** A 150 kWp canopy costs about USD 127 k and saves 262 MWh/yr x USD 0.041/kWh (grid at EGP 2.2) = about USD 10.7 k/yr: a 12-year payback. It reaches an 8-year payback only if the grid price paid by the operator is about EGP 3.3/kWh or the canopy costs about USD 570/kWp. Chargers without canopy are close to break-even at 55-65% utilisation (median NPV of tier L without solar: -USD 9 k to -17 k per site against -USD 55 k to -138 k with it).
- **Batteries do not pay** under Egypt's flat commercial tariff (the dispatch LP saves nothing); with an illustrative time-of-use tariff payback is ~12 years. The optimiser chooses zero battery. Sell batteries as outage resilience, not arbitrage.
- **What flips the sign** (portfolio NPV change on the USD 8 M max-NPV portfolio, `web/data/sensitivity.json`): prices +20% (+2.4 M), capex -30% (+2.8 M), discount rate 8% (+1.9 M), host share 0% (+1.2 M), grid price EGP 1.6 (+1.0 M), demand +50% (+0.8 M). What kills it: capex +30% (-2.8 M), EGP depreciating to 70 with prices fixed in EGP (-1.9 M), DC price -20% (-2.0 M), demand -50% (-1.8 M).
- **Which sites break even first**: large tier-L hubs in high-demand cells co-located with a host that consumes power through the day. The max-NPV portfolio is 28 hospitals of 37 sites (24-hour load absorbs PV), then malls. Best individual sites reach 6.7-7 year payback and IRR 11-12%. Fuel stations and malls win under max-coverage because of road access and demand.

## Revenue streams
1. **Charging margin per kWh.** Retail AC EGP 3.4 and DC EGP 6.55 per kWh after the Sept 2025 tariff rise ([Ahram](https://english.ahram.org.eg/News/552747.aspx)); modelled 70% DC energy share = EGP 5.6/kWh = USD 0.104. Grid cost **EGP 2.2/kWh** (EgyptERA commercial top bracket was 1.80 in 2024; [EgyptERA](https://egyptera.org/en/Tarrif2024N.aspx); current schedule not retrieved). Net after 5% payment/OCPP fees and 12% host share: about USD 0.05 per kWh.
2. **Solar self-consumption for the host.** PV energy not used by chargers is sold to the host (mall, hospital, university, compound) at 90% of grid price. Export is valued at zero because net-metering terms for this class are unconfirmed.
3. **Host revenue share.** 12% of charging gross margin goes to the site owner (assumption; sensitivity 0-25%).
4. **Dwell-time retail and subscriptions**: not modelled (no data). Treat as upside; mall and hospital hosts have the longest dwell. Fleet/ride-hail subscriptions would raise utilisation, the dominant lever.

## Cost
Per site (tier M: 2 DC 60 kW + 4 AC 22 kW; tier L: 4 DC 90 kW + 4 AC 22 kW), **USD**: AC 22 kW 1,500; DC 60 kW 18,000; DC 90 kW 26,000; canopy PV 850/kWp (market reports cite roughly USD 1,100/kW generic Egyptian installs and EGP 14-19 k/kW; canopy structure adds cost); LFP battery 250/kWh; grid connection 8,000 + 4/m to nearest mapped HV asset + 60/kVA transformer. Opex 2.5% of capex per year. Median capex without canopy: tier M USD 69 k, tier L 146 k; with canopy 128 k and 263 k.

## Utilisation needed to break even
Gross margin about USD 0.05/kWh net. For an 8-year payback without canopy: tier M needs about 560 kWh/day (63% of 887 deliverable), tier L about 1,180 kWh/day (55% of 2,154). A canopy adds a drag of USD 20-120 k NPV per site at today's tariffs (`or_extras.json`, `type_tier_npv`), so the requirement is higher.

## Egypt's EV market (the real constraint)
About 18,500 EVs licensed 2021-25 ([Majalla](https://en.majalla.com/node/331722)), 7,900 sold in 2025 ([Cabinet IDSC via TV BRICS](https://tvbrics.com/en/news/egypt-leads-africa-in-electric-vehicle-sales-as-continent-s-market-accelerates/)); sources conflict (Almanassa cites ~8,500 licensed, EVs under 0.1% of the fleet). Cairo holds 25.7% of 11.05 M licensed vehicles ([CAPMAS via Scenenow](https://scenenow.com/News/Egypt-Reaches-11-Million-Licensed-Vehicles-in-2025)). **Model: 60% of EVs in Greater Cairo (11,100), 2.2 kWh/day public charging per EV (30% of ~7 kWh/day), fleet x7.5 by 2030 (about 40% yearly sales growth) and x37 by 2038 (about 420,000 EVs in Greater Cairo, 4% of today's 11 M national fleet).** If adoption is half as fast, NPV falls by about USD 1.8 M on the 8 M portfolio.

## Tariff and regulatory rules (unverified, needs counsel)
EV charging tariffs are set by the Ministry of Electricity (Decree 14/2022, Ministerial Decision 101/2025). The sources I found disagree on whether the AC 3.4 / DC 6.55 figures are the retail price or the operator's grid price, and I could not confirm whether third-party resale of solar electricity to EV drivers needs an EgyptERA licence. Both are in `docs/NEEDS_USER.md`. Private-owner behind-the-meter solar for own and host consumption is the safest structure; selling to the public through a licensed operator partner (Infinity, Electra) is the low-risk route.

## Competitors
Infinity (Infinity Power with Hassan Allam and government partners): 200 stations and 700+ points across 16 governorates ([Zawya](https://www.zawya.com/en/press-release/companies-news/infinity-expands-to-16-governorates-reaching-200-ev-charging-stations-with-more-than-700-charging-points-enymk0o8)); 106 of the 457 mapped Cairo stations carry its brand. Others: Raya Auto + Sungrow "Electra" (up to 180 kW DC, [Ahram](https://english.ahram.org.eg/NewsContent/3/16/557207/Business/Energy/Raya-Auto,-Sungrow-launch-Electra-to-develop-Egypt.aspx)), EVBox (30), Schneider (15), carmaker and hotel chargers. 303 of 457 stations have no operator tag. Median existing station is 44 kW; only 95 have DC. Differentiator: DC fast power inside hosts with long dwell, plus solar-backed running costs, not coverage alone.

## Financing and grants (not verified)
Candidates to check: green-finance lines at Egyptian banks (CBE-backed), EBRD/IFC/AfDB, EU and GIZ e-mobility programmes, host-financed canopy (PPA with the mall or hospital so the hub owner carries only charger capex), vendor leasing. Using a PPA structure removes about half of the capex for the weakest-returning component.

## Risks
Currency (EGP fell 38% in 2024 per one report; tariffs are in EGP, capex in USD: -USD 1.9 M at fx 70); tariff regulation changes; low early utilisation and stranded assets (phase the build, 22 of 91 sites first); grid-connection delays (MV network unmapped); theft and maintenance; ambiguity in resale law; a demand proxy that is modelled, not observed.

## Recommended path
1. Phase 1 (2027): about 20 tier-L/M hubs at hospitals and malls from the top of the NPV ranking, chargers first, canopy sized to host load (not full lot).
2. Seek a PPA with each host for the canopy; negotiate rev share at or below 10%.
3. Trigger phases 2-3 on measured utilisation above 35%.
4. Re-run the model when the April 2026 EgyptERA tariff and Decree 101 text are confirmed.
