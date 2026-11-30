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

## 7. Hourly demand, queue-aware capacity and uncertainty (added 2026-11-30)
Code: `scripts/hourly_demand.py` (hook), `10_conformal_demand.py`, `11_hourly_effects.py`, `12_hourly_milp.py`. Results: `data/processed/conformal_demand.json`, `hourly_effects.json`, `hourly_milp_summary.json`, `hourly_options.parquet`. Existing scripts 01-09 are unchanged.

**Hourly hook (`hourly_demand.py`).** (a) Profiles: a fallback 24-h shape per host type (mall, hospital, university, compound, fuel, parking) mixed 50/50 with the earlier shared double-peak shape. **Every shape is an assumption built from dwell logic; none is measured.** (b) An adapter `PopAdapter` loads `/Users/khalid/projects/_shared_data/population/pop_api.py` when `READY` exists there; at the time of these runs READY did not exist, so all numbers below use the fallback (label `profile_source = fallback_assumption` is written into the JSON). (c) M(t)/M/c queue: piecewise-constant hourly arrival rate, Kolmogorov forward equations by matrix exponential, periodic steady state; verified against Erlang C for a constant rate (0.11837 vs 0.11837). (d) Battery/PV dispatch LP (HiGHS) against any hourly EV profile.

**Peak-hour capacity constraint.** For site i, tier t: Qmax_it = largest daily kWh with P(wait in the worst hour) <= 20% (DC share 70%, 30 kWh, 35 min). Constraint 2 becomes sum_j x_ij <= min(cap_t, Qmax_it) y_it and constraint 3 uses the same capped capacity. Qmax (kWh/day): flat 8% peak S 253 / M 926 / L 2,597 against deliverable 444 / 887 / 2,154; host hourly shapes S 173-220, M 639-813, L 1,811-2,307. Tier S (1 DC) is therefore queue-limited even under the flat model. Per selected hub the script reports DC units needed for its served load at the 20% target.

**Variants.** F = original; FQ = original economics plus queue cap under the flat peak (control); H = host hourly shapes plus queue cap. Solved with HiGHS, relative gap target 1%, 90 s limit, budgets USD 2/5/8/12 M.
| Coverage, USD 8 M | hubs | served kWh/day | NPV of the portfolio (re-simulated) | gap |
|---|---|---|---|---|
| F | 58 | 72,801 | -1.14 M | 0.2% |
| FQ | 54 | 73,244 | -1.09 M | 0.3% |
| H | 46 | 72,455 | -1.16 M | 0.6% |
MILP gaps are <= 0.9% for F and H and 1.7% for FQ at USD 12 M (time limit). Under F, 9 of 58 hubs at USD 8 M need more DC units than installed to meet the queue target; under FQ and H none do (the optimiser moves to bigger tiers, fewer hubs). A portfolio chosen under F and then re-assigned under H capacities serves 66.4 k kWh/day against 72.5 k for the H-optimal one (-8.4% at USD 8 M; -4.7% at 5 M; -22% at 12 M).
*Baselines (H capacities):* the MILP's access-weighted coverage is +107-127% above the naive population-ranked tier-M portfolio and +28-45% above a served-per-capex greedy (+88-122% and +25-56% under F); in raw kWh served the MILP is +62-81% above naive (H), but only +11% and +22% above greedy at USD 8 and 12 M and **2-6% below greedy at USD 2-5 M**, because the MILP maximises distance-weighted coverage, not raw kWh. The profit-mode MILP objective (USD 2.9 M at 8 M under H) is a linearised value and overstates NPV; the re-simulated NPV of that portfolio is -0.71 M (-0.64 M under F), no site positive.

**Ranking and economics (500 pre-selected sites, best tier, solar config).** Spearman F vs H 0.85, top-10 overlap 5, top-25 8, top-50 18. The control FQ vs H gives 0.97, 10, 23, 41, so almost all ranking movement comes from the queue cap on tier S, not from the shape. Median site NPV -34 k (F), -43 k (FQ), -49 k (H). Chargers-only: share of sites with NPV > 0 falls from 6.2% to 1.4%. Battery LP: unchanged, USD 0 saving under the flat tariff, USD 5.1 k/yr under the illustrative ToU (payback 12.2 y), identical across profiles because the battery can also serve the 180 kW flat host load.

**Break-even (steady load, chargers only, 12 y, 12%).** 700 kWh/day for a 2-DC hub with the flat shape. With host hourly shapes: 700 for hospital/compound/fuel/parking, **910 for mall and university** (a 3rd DC is needed because Qmax of 2 DC is 639-654 kWh/day). Closed form, no canopy; the earlier repo numbers (550-1,200) used a different design.

**Conformal demand intervals (`10_conformal_demand.py`).** See `docs/BUSINESS_MODEL.md` section "Uncertainty and hourly evidence". The calibration target is installed charger kW within 3 km, not demand. Spatial-block split conformal: 5 km blocks split 50/25/25 into train/calibration/test, 400 repeats.

## Limits added
The hourly shapes are assumptions; the M(t)/M/c cap uses DC sessions only (AC ignored, as before); capex of tiers is not re-sized to the queue (tiers S/M/L keep 1/2/4 DC); hub load is still a share of a 3.5 km reach that is not exclusive across hubs; MILP economics stay linear per kWh.

## 8. Update: real population surface replaces the fallback profile (2026-11-30)
`/Users/khalid/projects/_shared_data/population/READY` now exists. `hourly_demand.py` adapter (`surface_shapes`, `cluster_shapes`) takes each site's arrival shape from the functional unit that contains it (`hourly_demand.parquet`, column `attr` = trip attraction, normalised to sum 1; 97.7% of candidates fall inside a unit, the rest keep the public shape), clusters the shapes into 8 (k-means) and uses them as the hourly profile; `profile_source = population_surface` in the output JSONs. The previous fallback results are kept as `*_fallback.json`. The surface shape is itself partly assumed (README: shape from the TfC OD survey interview time, night hours 0-5 an assumed floor, no counter validation), and it describes people arriving at a place, not EV dwell, so host-specific dwell is no longer in the profile.
Changes against the fallback numbers (F = original, H = hourly):
- Queue cap Qmax (kWh/day at 20% worst-hour wait): tier M 430-768 by cluster (fallback 639-813), tier L 1,216-2,180, tier S 117-208; the surface is peakier than the fallback in most units (peak hour 8-14% of the day).
- Break-even (2-DC chargers-only hub, 12 y, 12%): 910 kWh/day in 7 of 9 clusters, 1,110 in the peakiest (peak 14%), 700 in the flattest; fallback gave 700-910.
- Ranking vs flat (500 sites, solar): Spearman 0.93 (fallback 0.85), top-10/25/50 overlap 4/13/30 (fallback 5/8/18); chargers-only Spearman 0.73, top-25 overlap 8.
- Median site NPV (solar): -34 k (F) to -52 k (H) (fallback -49 k); chargers-only -10 k to -25 k (fallback -17 k); share of chargers-only sites with NPV>0: 6.2% to 0% (fallback 1.4%).
- MILP (USD 8 M, coverage): 58 hubs / 72,801 kWh/day (F) vs 41 hubs / 61,890 (H) (fallback H: 46 / 72,455); re-simulated portfolio NPV -1.14 M vs -2.08 M. F-optimal portfolio re-assigned under H capacities serves 11-13% less than the H-optimal one at USD 2-8 M and 27% less at 12 M (fallback 5-8%, 22%). Profit mode 8 M: H portfolio NPV -1.69 M (F -0.64 M). Gaps <= 1.7% (FQ at 12 M), H <= 0.9%. MILP vs greedy on access-weighted coverage +13 to +26% (H), but 6-7% fewer raw kWh than greedy at USD 2-8 M.
- Battery LP still USD 0 under the flat tariff and 12.2 y payback under the illustrative ToU, whatever the shape.
