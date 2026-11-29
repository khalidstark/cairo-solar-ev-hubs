"""Spatial-block split-conformal intervals around the per-site EV-demand proxy, then NPV / break-even / rank uncertainty.

WHAT IS CALIBRATED (read before quoting any number):
 There is NO observed EV charging demand in this repo. The only held-out REAL signal is the installed public-charger
 capacity (TomTom EV Search + OSM, kW) within 3 km of each candidate. We therefore calibrate the *demand proxy*
 p_i (sum of modelled 2030 cell demand within 3 km, kWh/day) against that observable y_i = log(kW_3km + 22) with a
 log-log OLS fit and split-conformal absolute residuals. Blocks (5 km squares) are assigned wholesale to train /
 calibration / test, so coverage is measured on geography the model never saw.
 The interval COVERS: the error of the proxy as a predictor of where chargers were actually installed (revealed supply).
 It does NOT cover: error versus true kWh/day (utilisation is unobserved), supply that is not demand-driven (host
 choice, subsidies, operator strategy), saturation (a charger count caps at what operators built), or model-structure
 error in the 2030 fleet path. To turn it into a demand interval we ASSUME demand scales proportionally to the
 observable, i.e. multiplicative factor exp(+-q). That translation is an assumption, not a verified fact.
 Leakage caveat: the proxy uses cells.activity, an out-of-fold GBM trained on charger presence in 5 km blocks (03_cells.py);
 a structural-only variant (population, malls, compounds, roads; no charger labels) is reported as a leakage-free check.
Outputs: data/processed/conformal_demand.json (small), data/processed/site_rank_uncertainty.parquet
"""
import numpy as np, pandas as pd, pickle, json, sys, warnings
sys.path.insert(0, "scripts")
from model_lib import *
warnings.filterwarnings("ignore")
P = "data/processed/"; rng = np.random.default_rng(26)
Z = pickle.load(open(P + "solutions.pkl", "rb")); cells = Z["cells"]; D = Z["D"]; best = Z["best"]; Cs = Z["C"]
cand = pd.read_parquet(P + "candidates_raw.parquet")
cx = cells[["x", "y"]].values
# ---------- proxy and observable at all 1,667 candidates
def agg(vals, R=3000):
    out = np.zeros(len(cand))
    for i, (x, y) in enumerate(zip(cand.x.values, cand.y.values)):
        m = np.hypot(cx[:, 0] - x, cx[:, 1] - y) < R; out[i] = vals[m].sum()
    return out
cand["p_demand"] = agg(D)
# structural-only proxy (no charger labels): fit nothing, just pop*(1+malls+compounds) style index
cand["p_struct"] = agg(cells["pop"].values * (1 + cells.mall_s.values + cells.compounds_s.values + 0.5 * cells.host_s.values + cells.prim_len_s.values / 5000.0))
cand["obs_kw"] = cand.chg_kw_3km
ok = cand.p_demand > 0
d = cand[ok].reset_index(drop=True)
d["blk"] = (d.x // 5000).astype(int) * 10000 + (d.y // 5000).astype(int)
blocks = d.blk.unique(); print("sites", len(d), "5 km blocks", len(blocks))
y = np.log(d.obs_kw.values + 22.0)

def fit(xv, yv): b = np.polyfit(xv, yv, 1); return b
def conf_q(res, alpha): n = len(res); k = min(n, int(np.ceil((n + 1) * (1 - alpha)))); return np.sort(np.abs(res))[k - 1]

def block_split_experiment(col, alpha, reps=400, spatial=True):
    xv = np.log(d[col].values); cov = []; wid = []; cov_by_terc = []
    ids = d.blk.values
    for r in range(reps):
        if spatial:
            perm = rng.permutation(blocks); n = len(perm)
            tr = set(perm[: n // 2]); ca = set(perm[n // 2: 3 * n // 4]); te = set(perm[3 * n // 4:])
            mtr = np.isin(ids, list(tr)); mca = np.isin(ids, list(ca)); mte = np.isin(ids, list(te))
        else:  # naive random split, ignores geography
            u = rng.random(len(d)); mtr = u < .5; mca = (u >= .5) & (u < .75); mte = u >= .75
        b = fit(xv[mtr], y[mtr]); res_c = y[mca] - np.polyval(b, xv[mca]); q = conf_q(res_c, alpha)
        res_t = y[mte] - np.polyval(b, xv[mte]); cov.append((np.abs(res_t) <= q).mean()); wid.append(q)
        # conditional on tercile of the proxy (do wide-demand sites get under-covered?)
        t = np.quantile(xv[mtr], [1 / 3, 2 / 3]); g = np.digitize(xv[mte], t)
        cov_by_terc.append([(np.abs(res_t[g == k]) <= q).mean() if (g == k).sum() > 5 else np.nan for k in range(3)])
    return dict(coverage_mean=float(np.mean(cov)), coverage_sd=float(np.std(cov)), coverage_p05=float(np.percentile(cov, 5)),
                q_median=float(np.median(wid)), cov_by_proxy_tercile=np.nanmean(np.array(cov_by_terc), 0).round(3).tolist())
out = dict(n_sites=len(d), n_blocks=len(blocks), block_km=5)
for col in ("p_demand", "p_struct"):
    out[col] = {}
    for alpha in (0.1, 0.2):
        out[col][f"alpha{alpha}"] = dict(spatial_block=block_split_experiment(col, alpha), naive_random=block_split_experiment(col, alpha, spatial=False))
        s = out[col][f"alpha{alpha}"]
        print(f"{col:9s} target {1 - alpha:.0%}: spatial-block cov {s['spatial_block']['coverage_mean']:.3f} (sd {s['spatial_block']['coverage_sd']:.3f}, p05 {s['spatial_block']['coverage_p05']:.3f}) q={s['spatial_block']['q_median']:.2f} | naive random cov {s['naive_random']['coverage_mean']:.3f} | tercile {s['spatial_block']['cov_by_proxy_tercile']}")
# R^2 of the proxy for the observable (cross-fitted by block, 5 folds)
def oof_resid(col, K=5):
    xv = np.log(d[col].values); perm = rng.permutation(blocks); fold = {b: i % K for i, b in enumerate(perm)}; f = d.blk.map(fold).values; r = np.zeros(len(d)); pr = np.zeros(len(d))
    for k in range(K):
        b = fit(xv[f != k], y[f != k]); pr[f == k] = np.polyval(b, xv[f == k]); r[f == k] = y[f == k] - pr[f == k]
    return r, pr
res, pr = oof_resid("p_demand"); r2 = 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()
rank_corr = pd.Series(pr).corr(pd.Series(y), method="spearman")
out["oof_r2_log"] = float(r2); out["oof_spearman"] = float(rank_corr)
print(f"block-CV R2 (log kW) {r2:.3f}, Spearman {rank_corr:.3f}")
Q90 = conf_q(res, 0.1); Q80 = conf_q(res, 0.2); out["q90"] = float(Q90); out["q80"] = float(Q80)
out["mult90"] = [float(np.exp(-Q90)), float(np.exp(Q90))]; out["mult80"] = [float(np.exp(-Q80)), float(np.exp(Q80))]
print(f"final cross-fitted conformal half-width in log units: q80 {Q80:.2f} q90 {Q90:.2f}  -> demand factor 90%: x{np.exp(-Q90):.2f} .. x{np.exp(Q90):.2f}")

# ---------- per-site interval, NPV under interval, rank uncertainty (500 pre-selected sites)
S = Cs.set_index("cid"); S["d_hat"] = 0.5 * S.reach     # site demand proxy that feeds Ld (2030, kWh/day, uncapped)
pv, hod = load_pv(); PV_REF = pv.sum()
pick = best.loc[best.groupby("cid").score.idxmax()].reset_index(drop=True)   # best tier per site (as in the base case)
G = np.exp(np.linspace(-3.0, 3.0, 13))
def npv_grid(solar, cap_frac=0.6):
    rows = []
    for m in G:
        Ld = np.minimum(cap_frac * pick.cap_kwh.values, m * 0.5 * S.loc[pick.cid, "reach"].values)
        kwp = pick.kwp.values if solar else np.zeros(len(pick)); batt = pick.batt.values if solar else np.zeros(len(pick))
        ys = (S.loc[pick.cid, "pv_kwh_kwp"].values / PV_REF)
        sim = simulate(kwp, batt, Ld, pick.host.values, pick.pcap.values, ys, pv, hod)
        cap = np.array([capex(dict(tier=t, kwp=k, batt=b, d_grid=g)) for t, k, b, g in zip(pick.tier, kwp, batt, pick.d_grid)])
        mg = margin_year(sim, cap); ph = phi(Ld, pick.cap_kwh.values); tv = np.array([terminal(k) for k in kwp])
        rows.append(mg * ph - cap + tv / (1 + A["disc"]) ** A["years"])
    return np.array(rows).T      # sites x grid
# two readings of the upside: "as_modelled" keeps the repo rule Ld <= 0.6 cap (upside censored); "uncensored" lets load reach full deliverable cap
VARIANTS = {"as_modelled": 0.6, "uncensored": 1.0}
NPVV = {(var, v): npv_grid(v == "solar", cf) for var, cf in VARIANTS.items() for v in ("solar", "chargers_only")}
NPV = {v: NPVV[("as_modelled", v)] for v in ("solar", "chargers_only")}
i1 = int(np.argmin(abs(np.log(G))))
chk = np.abs(NPV["solar"][:, i1] - pick.score.values).max(); print(f"consistency with 07_optimise score at m=1: max abs diff {chk:.2f} USD")
def interp(M, mult):   # M sites x grid; mult sites (or sites x draws)
    lm = np.log(G); out = np.empty_like(mult, dtype=float)
    for s in range(M.shape[0]):
        out[s] = np.interp(np.log(mult[s]), lm, M[s])
    return out
site = pd.DataFrame(dict(cid=pick.cid, type=pick.host, tier=pick.tier, d_hat=S.loc[pick.cid, "d_hat"].values, Ld=pick.Ld.values))
site["d_lo90"] = site.d_hat * np.exp(-Q90); site["d_hi90"] = site.d_hat * np.exp(Q90)
res_pool = res.copy()
summary = {}
for (var, v) in NPVV:
    M = NPVV[(var, v)]; v0 = v; v = f"{v0}__{var}"; lo, md, hi = [interp(M, np.full(len(pick), f)) for f in (np.exp(-Q90), 1.0, np.exp(Q90))]
    lo80, hi80 = [interp(M, np.full(len(pick), f)) for f in (np.exp(-Q80), np.exp(Q80))]
    site[f"npv_{v}_lo"], site[f"npv_{v}_med"], site[f"npv_{v}_hi"] = lo, md, hi
    summary[v] = None
    summary[v] = dict(share_npv_pos_lower90=float((lo > 0).mean()), share_npv_pos_median=float((md > 0).mean()), share_npv_pos_upper90=float((hi > 0).mean()),
                      share_npv_pos_lower80=float((lo80 > 0).mean()), share_npv_pos_upper80=float((hi80 > 0).mean()),
                      median_site_npv_lo=float(np.median(lo)), median_site_npv_med=float(np.median(md)), median_site_npv_hi=float(np.median(hi)), n_sites=len(pick))
    # probability NPV>0 per site under residual-resampled demand (independent draws), then expected share
    N = 2000; eps = rng.choice(res_pool, size=(len(pick), N)); vals = interp(M, np.exp(eps))
    site[f"p_npv_pos_{v}"] = (vals > 0).mean(1); summary[v]["expected_share_npv_pos"] = float((vals > 0).mean())
    # ranking uncertainty (independent per-site draws and block-shared draws)
    for dep in ("indep", "block_shared"):
        if dep == "indep": e = rng.choice(res_pool, size=(len(pick), N))
        else:
            blk = ((Cs.set_index("cid").loc[pick.cid, "x"] // 5000).astype(int) * 10000 + (Cs.set_index("cid").loc[pick.cid, "y"] // 5000).astype(int)).values
            ub = np.unique(blk); be = rng.choice(res_pool, size=(len(ub), N)); e = be[np.searchsorted(ub, blk)]
        sc = interp(M, np.exp(e)); rank = (-sc).argsort(0).argsort(0) + 1     # 1 = best
        pt = (-md).argsort().argsort() + 1
        r = {}
        for k in (10, 25, 50):
            ptop = (rank <= k).mean(1); topset = np.where(pt <= k)[0]; rest = np.where(pt > k)[0]
            lo5 = np.percentile(sc, 5, axis=1); hi95 = np.percentile(sc, 95, axis=1)
            sep_overlap = int(sum(lo5[i] > hi95[rest].max() for i in topset))
            rk95 = np.percentile(rank, 95, axis=1)
            r[f"k{k}"] = dict(n_p_in_topk_ge_0_9=int((ptop[topset] >= .9).sum()), n_p_in_topk_ge_0_5=int((ptop[topset] >= .5).sum()), mean_p_pointtopk=float(ptop[topset].mean()),
                              n_rank_p95_le_k=int((rk95[topset] <= k).sum()), n_interval_nonoverlap_vs_rest=sep_overlap, n_outside_with_p_ge_0_2=int((ptop[rest] >= .2).sum()))
            if dep == "indep" and k == 25: site[f"p_top25_{v}"] = ptop; site[f"rank_p05_{v}"] = np.percentile(rank, 5, axis=1); site[f"rank_p95_{v}"] = np.percentile(rank, 95, axis=1); site[f"rank_pt_{v}"] = pt
        summary[v][f"rank_{dep}"] = r
    sv = summary[v]; print(v, {k: (round(x, 3) if isinstance(x, float) else x) for k, x in sv.items() if not k.startswith("rank")}); print("   rank k25 indep", sv["rank_indep"]["k25"], "\n   rank k25 block", sv["rank_block_shared"]["k25"])
out["site_level"] = summary
out["definitions"] = dict(demand_proxy="d_hat = 0.5 * reach (kWh/day, 2030 scale, access-weighted residual demand within 3.5 km); Ld = min(0.6 cap, d_hat); NPV = margin*phi - capex + discounted canopy residual (07_optimise score)",
                           interval="multiplicative exp(+-q) around d_hat; q = cross-fitted split-conformal quantile of |log observed charger kW - fitted|", top_k_ranking="rank by NPV (solar config, best tier per site)")
json.dump(out, open(P + "conformal_demand.json", "w"), indent=1)
site.round(3).to_parquet(P + "site_rank_uncertainty.parquet"); print("saved")
