"""Hourly-demand effects on economics: re-evaluates every site x tier x solar/battery option with (a) the original flat/shared
EV shape, (b) the same shape plus an M(t)/M/c queue cap (apples-to-apples control), (c) host-specific hourly shapes plus the
M(t)/M/c queue cap. Reports break-even kWh/day, site ranking change, NPV, battery LP under the hourly profile.
Fallback profile is an ASSUMPTION (hourly_demand.py); if /Users/khalid/projects/_shared_data/population/READY exists the adapter is used.
Outputs: data/processed/hourly_options.parquet, data/processed/hourly_effects.json
"""
import numpy as np, pandas as pd, pickle, json, sys, warnings
sys.path.insert(0, "scripts")
from model_lib import *
import hourly_demand as hd
warnings.filterwarnings("ignore")
P = "data/processed/"
Z = pickle.load(open(P + "solutions.pkl", "rb")); C = Z["C"]; best0 = Z["best"]
pv, hod = load_pv(); PV_REF = pv.sum()
src = "population_surface" if hd.POP.available() else "fallback_assumption"; print("hourly profile source:", src)

def simulate_h(kwp, batt, L, host_type, pcap, ys, pv, hod, shape, eta_c=0.92, eta_d=0.98):
    """model_lib.simulate with a per-config 24-h EV shape (n x 24) instead of the global EV_SHAPE."""
    n = len(kwp); hp = np.stack([HOST_PROF[h] for h in host_type]); soc = np.zeros(n); pmax = batt / 2.0
    out = {k: np.zeros(n) for k in ("ev", "pv_ev", "pv_host", "bat_ev", "bat_host", "grid_ev", "host_total", "pv_total", "spill")}
    for t in range(8760):
        h = hod[t]; p = pv[t] * kwp * ys; ev = np.minimum(L * shape[:, h], pcap); host = hp[:, h]
        pe = np.minimum(p, ev); r = p - pe; ph = np.minimum(r, host); r -= ph
        ch = np.minimum(np.minimum(r, pmax), (batt - soc) / eta_c); soc += ch * eta_c; spill = r - ch
        av = np.minimum(soc * eta_d, pmax); de = np.minimum(ev - pe, av); av -= de; dh = np.minimum(host - ph, av); soc -= (de + dh) / eta_d
        out["ev"] += ev; out["pv_ev"] += pe; out["pv_host"] += ph; out["bat_ev"] += de; out["bat_host"] += dh; out["grid_ev"] += ev - pe - de
        out["host_total"] += host; out["pv_total"] += p; out["spill"] += spill
    return out

# ---------- queue caps Qmax[host, tier] (daily kWh servable at P(wait in worst hour) <= 20%)
hosts = sorted(C.type.unique()); FLATQ = hd.erlang_peak_shape(0.08)
if hd.POP.available():      # real surface: arrival shape of the functional unit containing each site, clustered (k-means, 8) + public fallback for unassigned sites
    S_site, _uid = hd.surface_shapes(C.lat.values, C.lon.values); LAB, CENT = hd.cluster_shapes(S_site, 8); np.save(P + "hourly_shape_centroids.npy", CENT)
    print("sites without a surface unit (public fallback):", int((LAB == 8).sum()))
    site_cl = dict(zip(C.index, LAB)); cl_names = [f"cluster{k}" for k in range(len(CENT))]
else:
    shapes = {h: hd.shape_for(h)[0] for h in hosts}; CENT = np.stack([shapes[h] for h in hosts]); cl_names = hosts; site_cl = dict(zip(C.index, [hosts.index(t) for t in C.type]))
NC = len(CENT); QM = {}; QF = {}
for t, T in TIERS.items():
    QF[t] = hd.max_daily_kwh(FLATQ, T["dc"])
    for k in range(NC): QM[(k, t)] = hd.max_daily_kwh(CENT[k], T["dc"])
print("Qmax flat (peak=8%):", {t: round(v) for t, v in QF.items()}, " deliverable cap:", {t: round(T["cap_kwh"]) for t, T in TIERS.items()})
print("Qmax hourly by shape cluster:", {cl_names[k]: {t: round(QM[(k, t)]) for t in TIERS} for k in range(NC)}, "peak share", np.round(CENT.max(1), 3).tolist())

# ---------- rebuild the 07_optimise option set exactly
ys_arr = (C.pv_kwh_kwp / PV_REF).values; cf = []
for i, r in C.iterrows():
    for t, T in TIERS.items():
        kmax = min(T["maxkwp"], r.lot_m2 * 0.55 / 5.5)
        if kmax < T["minkwp"]: continue
        for sf in (0.0, 0.5, 1.0):
            for b in (0, 0.5, 1.0):
                if sf == 0 and b > 0: continue
                cf.append(dict(i=i, cid=r.cid, tier=t, sf=sf, kwp=kmax * sf, batt=T["batt"] * b, host=r["type"], d_grid=r.d_grid_m, pcap=T["kw"] * 0.9, reach=r.reach))
cf = pd.DataFrame(cf); cf["cap_kwh"] = cf.tier.map(lambda t: TIERS[t]["cap_kwh"])
cf["capex"] = [capex(dict(tier=r.tier, kwp=r.kwp, batt=r.batt, d_grid=r.d_grid)) for r in cf.itertuples()]
cf["tv"] = [terminal(k) for k in cf.kwp]; ys = ys_arr[cf.i.values]
cf["cl"] = cf.i.map(site_cl).astype(int); shape_flat = np.tile(EV_SHAPE, (len(cf), 1)); shape_h = CENT[cf.cl.values]
def evaluate(label, shape, qcap):
    qc = np.minimum(cf.cap_kwh.values, qcap) if qcap is not None else cf.cap_kwh.values
    Ld = np.minimum(np.minimum(0.6 * cf.cap_kwh.values, 0.5 * cf.reach.values), qc)
    sim = simulate_h(cf.kwp.values, cf.batt.values, Ld, cf.host.values, cf.pcap.values, ys, pv, hod, shape)
    mg = margin_year(sim, cf.capex.values); ph = phi(Ld, qc)
    cf[f"Ld_{label}"] = Ld; cf[f"cap_{label}"] = qc; cf[f"score_{label}"] = mg * ph - cf.capex.values + cf.tv.values / (1 + A["disc"]) ** A["years"]
    cf[f"pvev_{label}"] = sim["pv_ev"] / np.maximum(sim["ev"], 1e-9)
evaluate("F", shape_flat, None)                                                    # original
evaluate("FQ", shape_flat, np.array([QF[t] for t in cf.tier]))                     # original + queue cap (flat 8% peak)
evaluate("H", shape_h, np.array([QM[(k, t)] for k, t in zip(cf.cl, cf.tier)]))   # host hourly shapes + M(t)/M/c queue cap
# consistency with the stored 07_optimise result
bchk = cf[cf.sf > 0].loc[cf[cf.sf > 0].groupby(["cid", "tier"]).score_F.idxmax()].set_index(["cid", "tier"]).score_F
b0 = best0.set_index(["cid", "tier"]).score; print("flat re-computation vs stored 07 score: max abs diff", float((bchk - b0.reindex(bchk.index)).abs().max()))
cf.to_parquet(P + "hourly_options.parquet")

# ---------- per (site,tier): best solar option and no-solar option, three variants
def pick(df, solar, label):
    d = df[df.sf > 0] if solar else df[df.sf == 0]
    return d.loc[d.groupby(["cid", "tier"])[f"score_{label}"].idxmax()].set_index(["cid", "tier"])
res = {"profile_source": src}
def site_best(solar, label):
    d = pick(cf, solar, label); return d.groupby("cid")[f"score_{label}"].max(), d
rank = {}
for solar in (True, False):
    nm = "solar" if solar else "chargers_only"
    sc = {l: site_best(solar, l)[0] for l in ("F", "FQ", "H")}; S = pd.DataFrame(sc).dropna()
    r = {}
    for a, b in (("F", "H"), ("FQ", "H"), ("F", "FQ")):
        row = dict(spearman=float(S[a].corr(S[b], method="spearman")))
        for k in (10, 25, 50, 100): row[f"top{k}_overlap"] = int(len(set(S[a].nlargest(k).index) & set(S[b].nlargest(k).index)))
        r[f"{a}_vs_{b}"] = row
    r["median_site_npv"] = {l: float(S[l].median()) for l in S}; r["share_npv_pos"] = {l: float((S[l] > 0).mean()) for l in S}
    r["n_sites_best_tier_changes_F_to_H"] = int((site_best(solar, "F")[1].reset_index().loc[lambda x: x.groupby("cid").score_F.idxmax()].set_index("cid").tier != site_best(solar, "H")[1].reset_index().loc[lambda x: x.groupby("cid").score_H.idxmax()].set_index("cid").tier).sum())
    rank[nm] = r; print(nm, json.dumps(r, indent=1))
res["ranking"] = rank
res["queue_cap_kwh_day"] = dict(flat_peak8=QF, hourly={cl_names[k]: {t: QM[(k, t)] for t in TIERS} for k in range(NC)}, deliverable={t: T["cap_kwh"] for t, T in TIERS.items()})
res["mean_pv_to_ev_share_best_solar"] = {l: float(pick(cf, True, l)[f"pvev_{l}"].mean()) for l in ("F", "FQ", "H")}

# ---------- break-even kWh/day per hub (steady load, 12 y at 12%, no PV, chargers only), by host shape
ann = (1 - (1 + A["disc"]) ** -A["years"]) / A["disc"]; dgm = float(C.d_grid_m.median())
def hub_capex(n_dc, dckw=60):
    kw = 4 * 22 + n_dc * dckw; return 4 * A["capex_ac"] + n_dc * (A["capex_dc60"] if dckw == 60 else A["capex_dc90"]) + A["conn_fixed"] + A["conn_per_m"] * dgm + A["xfmr_per_kw"] * kw * 0.6, kw
def be_curve(shape_vec, host, qmax_by_c=None, fixed_c=None, grid=np.arange(20, 3001, 10.0)):
    npv = []; cs = []
    for Lk in grid:
        c = fixed_c if fixed_c else next((cc for cc in sorted(qmax_by_c) if qmax_by_c[cc] >= Lk), None)
        if c is None: npv.append(np.nan); cs.append(np.nan); continue
        cpx, kw = hub_capex(c)
        e = Lk * 365.0; s = {"ev": np.array([e]), "grid_ev": np.array([e]), "pv_host": np.zeros(1), "bat_host": np.zeros(1), "spill": np.zeros(1), "pv_ev": np.zeros(1), "bat_ev": np.zeros(1)}   # no PV/battery: closed form, no sim needed
        npv.append(margin_year(s, np.array([cpx]))[0] * ann - cpx); cs.append(c)
    npv = np.array(npv); k = np.where(npv >= 0)[0]
    return (float(grid[k[0]]) if len(k) else None), (int(cs[k[0]]) if len(k) else None)
cmax = 12
Qflat = {c: hd.max_daily_kwh(FLATQ, c) for c in range(1, cmax + 1)}
be = {"fixed_2DC_no_queue": {}, "queue_sized_flat8": {}, "queue_sized_hourly": {}}
be["fixed_2DC_no_queue"]["shared_EV_SHAPE"] = be_curve(EV_SHAPE, "mall", fixed_c=2)
be["queue_sized_flat8"]["flat_peak8"] = be_curve(FLATQ, "mall", Qflat)
for k in range(NC):
    Qh = {c: hd.max_daily_kwh(CENT[k], c) for c in range(1, cmax + 1)}
    be["queue_sized_hourly"][cl_names[k] + f"_peak{CENT[k].max():.3f}"] = be_curve(CENT[k], "mall", Qh)
res["break_even_kwh_day"] = {k: {kk: dict(kwh_day=v[0], dc_units=v[1]) for kk, v in d.items()} for k, d in be.items()}
print("break-even (kWh/day, DC units):", json.dumps(res["break_even_kwh_day"]))
# modelled demand context: median 2030 d_hat and top sites
res["context"] = dict(median_d_hat_2030=float((0.5 * C.reach).median()), p90_d_hat_2030=float((0.5 * C.reach).quantile(.9)), median_Ld_flat=float(pick(cf, True, "F").Ld_F.median()))

# ---------- battery LP under the hourly profile (representative hospital-hosted tier-M hub, 150 kWp / 250 kWh)
price_flat = np.full(24, A["grid_cost"]); price_tou = price_flat.copy(); price_tou[18:23] *= 2.0; price_tou[0:6] *= 0.5
L0 = 532.0; bl = {}
for nm, shp in (("shared_EV_SHAPE", EV_SHAPE), ("hourly_peakiest_cluster", CENT[int(CENT.max(1).argmax())]), ("hourly_flattest_cluster", CENT[int(CENT.max(1).argmin())])):
    for tn, pr in ((f"flat {A['grid_cost']}", price_flat), ("illustrative TOU", price_tou)):
        sav = hd.battery_value(pv, 150, 250, L0, shp, HOST_PROF["hospital"], pr) / A["fx"]
        bl[f"{nm}|{tn}"] = dict(saving_usd_yr=float(sav), payback_yr=float(250 * A["capex_kwh"] / sav) if sav > 1 else None)
res["battery_lp_hourly"] = bl; print(json.dumps(bl, indent=1))
json.dump(res, open(P + "hourly_effects.json", "w"), indent=1, default=float); print("saved")
