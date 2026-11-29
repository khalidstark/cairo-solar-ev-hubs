# Operations-research model

Code: `scripts/07_optimise.py` (MILP, HiGHS via `scipy.optimize.milp`), `scripts/model_lib.py` (dispatch, finance), `scripts/09_or_extras.py` (baseline, queueing, battery LP, phasing).

## 1. Capacitated maximal-covering location with technology choice
**Sets** I = 500 pre-selected candidate sites (from 1,667), T = {S, M, L} hub tiers, J = 2,955 demand cells (1 km), N_i = cells within 3.5 km of site i.
**Parameters**
- R_j: residual 2030 EV charging demand in cell j (kWh/day) = max(0, D_j - existing supply S_j). D_j is the modelled demand proxy; S_j spreads each existing charger's kW x 24 h x 10% utilisation over cells within 3 km (competition).
- a_ij = exp(-d_ij/1.5 km) x acc_i: access weight (distance decay times road-access factor from distance to a primary road and TomTom FRC).
- cap_t (kWh/day deliverable: 22% of DC and 12% of AC nameplate over 24 h), c_it capex (chargers + canopy + battery + grid connection that grows with distance to grid), B budget.
- The canopy/battery configuration inside each (i,t) is pre-chosen by an hourly dispatch simulation (8,760 h, PVGIS) maximising NPV.

**Variables** y_it in {0,1}: build tier t at site i. x_ij >= 0: kWh/day of cell j's demand served by site i.

**Max-coverage objective**: max sum a_ij x_ij
**Max-NPV objective**: max sum_i u_i sum_j x_ij - sum_it (c_it - TV_it) y_it, with u_i the discounted lifetime margin per kWh/day (from the dispatch simulation and the 2027-2038 fleet ramp) and TV the canopy residual value.

**Constraints**
1. sum_t y_it <= 1 for each i.
2. sum_j x_ij <= sum_t cap_t y_it (capacity).
3. sum_j x_ij >= u_min sum_t cap_t y_it, u_min = 0.30 (no white elephants).
4. sum_i x_ij <= R_j (demand cannot be over-served).
5. sum_it c_it y_it <= B.

This is a capacitated maximal covering / p-median hybrid with distance-weighted assignment. Because x is continuous, the integer part is only y (about 1,435 binaries); HiGHS solves each budget in 1-60 s, relative gap target 1%.

## 2. Pareto frontier
Nine budgets (USD 0.5-30 M) x two objectives solved independently; the app's slider switches precomputed solutions. Coverage objective: about 3% of residual demand served at USD 0.5 M, 51% at 8 M, 91% saturated at ~USD 20 M. Profit objective saturates at ~USD 12.5 M (about 56-62 hubs): beyond that extra sites lose money.

## 3. Baseline comparison
Naive baseline: rank sites by population within 3 km, build tier M until the budget is spent, then give it the *optimal* demand assignment (LP). The MILP serves **+29% (USD 2 M), +30% (5 M), +47% (8 M), +69% (12 M)** more kWh/day than the naive population ranking (`web/data/or_extras.json`). The gain comes from accounting for existing chargers (competition), capacity and tier mix.

## 4. Queueing check on charger counts (Erlang-C, M/M/c)
Peak hour = 8% of daily energy, 30 kWh per DC session, 35 min mean occupancy, target P(wait) <= 20%. Result: tier M (2 DC) is adequate up to ~60% utilisation, and needs 3 DC at 100%; tier L (4 DC) is adequate to ~60%; tier S (1 DC) needs 2 DC from 60%. Table in `or_extras.json`.

## 5. Battery and solar dispatch LP
A daily LP (24 h; variables: grid, charge, discharge, SOC, PV used; 92% charge efficiency) on 73 sampled days for a representative 150 kWp / 250 kWh hospital hub. Flat tariff 2.2 EGP/kWh: battery saves USD 0 per year. Illustrative TOU (0.5x night, 2x 18-23 h; Egypt has no such commercial tariff today): saves ~USD 5.1 k/yr on USD 62.5 k capex, payback ~12 years. The siting optimiser therefore selects zero batteries; battery value in Cairo is resilience, not arbitrage.

## 6. Multi-period rollout
Fleet multiplier path (2027-2038) drives the yearly load; the 12 M max-coverage portfolio is phased in three tranches by served-kWh per dollar: phase 1 = 22 sites (USD 3.8 M), phase 2 = 23 (3.9 M), phase 3 = 46 (4.3 M). A true multi-period MILP (build year as a variable) is future work.

## Limits
Euclidean distance with decay (no network routing), single demand scenario inside the MILP (scenarios are tested on the fixed portfolio), no grid-capacity constraint (MV network unmapped), no flow-capturing (no OD volumes).
