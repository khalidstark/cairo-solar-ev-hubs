# Operations-research model

Code: `scripts/07_optimise.py` (MILP, HiGHS via `scipy.optimize.milp`), `scripts/model_lib.py` (dispatch, finance), `scripts/09_or_extras.py` (baseline, queueing, battery LP, phasing).

## 1. Capacitated maximal-covering location with technology choice
**Sets** I = 500 pre-selected candidate sites (from 1,667), T = {S, M, L} hub tiers, J = 2,955 demand cells (1 km), N_i = cells within 3.5 km of site i.
**Parameters**
- R_j: residual 2030 EV charging demand in cell j (kWh/day) = max(0, D_j - existing supply S_j). D_j is the modelled demand proxy; S_j spreads each existing charger's kW x 24 h x 10% utilisation (assumed) over cells within 3 km (competition).
- a_ij = exp(-d_ij/1.5 km) x acc_i: access weight (distance decay times road-access factor from distance to a primary road and TomTom FRC).
- cap_t (kWh/day deliverable: 22% of DC and 12% of AC nameplate over 24 h, assumed), c_it capex (chargers + canopy + battery + grid connection that grows with distance to grid), B budget.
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
Nine budgets (USD 0.5-30 M) x two objectives solved independently; the app's slider switches precomputed solutions. Coverage objective: about 3% of residual demand served at USD 0.5 M, 50% at 8 M, 91% saturated at about USD 20 M. Profit objective saturates at about USD 13.4 M (71 hubs): beyond that extra sites lose money.

## 3. Baseline comparison
Naive baseline: rank sites by population within 3 km, build tier M until the budget is spent, then give it the *optimal* demand assignment (LP). The MILP serves **+29% (USD 2 M), +25% (5 M), +44% (8 M), +77% (12 M)** more kWh/day than the naive population ranking (`web/data/or_extras.json`). The gain comes from accounting for existing chargers (competition), capacity and tier mix.

## 4. Queueing check on charger counts (Erlang-C, M/M/c)
Peak hour = 8% of daily energy, 30 kWh per DC session, 35 min mean occupancy, target P(wait) <= 20%. Result: tier M (2 DC) is adequate up to ~60% utilisation, and needs 3 DC at 100%; tier L (4 DC) is adequate to ~60%; tier S (1 DC) needs 2 DC from 60%. Table in `or_extras.json`.

## 5. Battery and solar dispatch LP
A daily LP (24 h; variables: grid, charge, discharge, SOC, PV used; 92% charge efficiency) on 73 sampled days for a representative 150 kWp / 250 kWh hospital hub. Flat tariff 2.74 EGP/kWh (EgyptERA April 2026, low voltage): battery saves USD 0 per year. Illustrative TOU (0.5x night, 2x 18-23 h; Egypt has no such tariff today): saves about USD 6.3 k/yr on USD 62.5 k capex (assumed USD 250/kWh), payback about 10 years. The siting optimiser therefore selects zero batteries; battery value in Cairo is resilience, not arbitrage.

## 6. Multi-period rollout
Fleet multiplier path (2027-2038) drives the yearly load; the 12 M max-coverage portfolio is phased in three tranches by served-kWh per dollar: phase 1 = 24 sites (USD 4.0 M), phase 2 = 21 (3.9 M), phase 3 = 51 (4.1 M). A true multi-period MILP (build year as a variable) is future work.

## Limits
Euclidean distance with decay (no network routing), single demand scenario inside the MILP (scenarios are tested on the fixed portfolio), no grid-capacity constraint (MV network unmapped), no flow-capturing (no OD volumes).

## 7. Hourly demand, queue-limited capacity and uncertainty (re-run 2026-11-30 on the audited inputs)
Code: `scripts/hourly_demand.py` (profiles, population-surface adapter, queue), `10_conformal_demand.py`, `11_hourly_effects.py`, `12_hourly_milp.py`. Results: `data/processed/conformal_demand.json`, `hourly_effects.json`, `hourly_milp_summary.json`, `hourly_options.parquet`. `profile_source = population_surface` in every current output. The `*_fallback.json` files are an earlier run with invented dwell-logic shapes and the pre-audit tariffs; they are kept for the record only.

**Hourly profile.** Each site takes the arrival shape of the functional unit that contains it in the shared population surface (`/Users/khalid/projects/_shared_data/population`, column `attr`, normalised to sum 1), clustered into 8 shapes by k-means; sites outside any unit keep the fixed double-peak shape. The surface shape comes from an OD-survey interview-time proxy with an assumed night floor and no counter validation, and it describes people arriving at a place, not EV plug-ins.

**Queue.** M(t)/M/c with a piecewise-constant hourly arrival rate, Kolmogorov forward equations by matrix exponential, periodic steady state; checked against Erlang C for a constant rate. DC share 70%, 30 kWh per session, 35 minutes (all assumed).

**Peak-hour capacity constraint.** Qmax_it = largest daily kWh with P(wait in the worst hour) <= 20%. Constraint 2 becomes sum_j x_ij <= min(cap_t, Qmax_it) y_it and constraint 3 uses the same capped capacity. Qmax (kWh/day): flat 8% peak S 253 / M 926 / L 2,597 against deliverable 444 / 887 / 2,154; hourly shapes S 119-208, M 438-768, L 1,236-2,180 by cluster (peak hour 8-14% of the day).

**Variants.** F = original; FQ = original economics plus the queue cap under a flat 8% peak (control); H = hourly shapes plus queue cap. HiGHS, relative gap target 1%, 90 s limit, budgets USD 2 / 5 / 8 / 12 M.
| USD 8 M | hubs | served kWh/day | NPV of the portfolio (re-simulated) | gap |
|---|---|---|---|---|
| F coverage | 61 | 71,153 | -0.39 M | 0.4% |
| FQ coverage | 55 | 72,864 | -0.22 M | 0.3% |
| H coverage | 38 | 62,847 | -1.14 M | 0.3% |
| F max-NPV | 36 | 77,553 | +0.30 M | 0.5% |
| H max-NPV | 34 | 66,408 | -0.67 M | 0.9% |
Gaps are at most 1.9% (F at USD 12 M). Under F, 13 of 61 hubs at USD 8 M need more DC units than installed to meet the queue target; under FQ and H none do. A portfolio chosen under F and re-assigned under H capacities serves 54.0 k kWh/day against 62.8 k for the H-optimal one (-14% at USD 8 M; -21% at 2 M, -15% at 5 M, -28% at 12 M).
*Baselines (H capacities):* the MILP's access-weighted coverage is +97 to +120% above the naive population-ranked tier-M portfolio and +14 to +30% above a served-per-capex greedy; in raw kWh it is +53 to +77% above naive, 6-7% below greedy at USD 2-8 M and +9% above at 12 M, because the MILP maximises distance-weighted coverage, not raw kWh. The profit-mode objective value (USD 2.4 M at 8 M under H) is a linearised quantity and overstates NPV; the re-simulated NPV is the -0.67 M above.

**Ranking and economics (500 pre-selected sites, best tier).** With solar: Spearman F vs H 0.90, top-10 / 25 / 50 overlap 5 / 14 / 29; median site NPV -27 k (F), -36 k (FQ), -48 k (H); no site positive. Chargers-only: Spearman 0.61, overlap 3 / 7 / 25; median +4 k (F) and -14 k (H); share positive 64% (F) and 14% (H).

**Break-even (steady load, chargers only, 12 y, 12%).** 640 kWh/day for a 2-DC hub with the flat shape. Sized to the queue target: 640 in the three flattest clusters, 830 in five, 1,010 in the peakiest (4 DC).

**Battery LP against the hourly profile.** USD 0 saving under the flat tariff; USD 6.3 k/yr under the illustrative ToU (payback 9.9 y), identical across shapes because the battery can also serve the flat host load.

**Conformal demand intervals (`10_conformal_demand.py`).** Calibration target: installed charger kW within 3 km, not demand. Spatial-block split conformal, 5 km blocks split 50/25/25, 400 repeats: coverage 87.9% at the 90% target, block-CV R2 0.06, Spearman 0.20, 90% interval x0.09 to x11.4. See `docs/BUSINESS_MODEL.md`.

## Limits added
The hourly shapes are a proxy; the queue cap uses DC sessions only (AC ignored); tier capex is not re-sized to the queue (tiers S/M/L keep 1/2/4 DC); hub load is a share of a 3.5 km reach that is not exclusive across hubs; MILP economics stay linear per kWh. The 8 M coverage portfolio has two versions: 63 hubs / 68,492 kWh/day / -0.51 M in the web app (`07_optimise.py`, `08_finalise.py`) and 61 / 71,153 / -0.39 M for variant F re-solved in `12_hourly_milp.py`; the first is the headline, the second is only the reference for the hourly comparison.
