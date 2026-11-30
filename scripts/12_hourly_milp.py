"""Re-run the capacitated hub-siting MILP with the hourly-demand economics and the M(t)/M/c peak-hour capacity.
Usage: python scripts/12_hourly_milp.py F|FQ|H      (one variant per process, run in parallel)   then   python scripts/12_hourly_milp.py summary
 F  = original option set (reproduces 07_optimise; capacity = deliverable kWh/day of the tier)
 FQ = same economics, capacity also capped by M(t)/M/c queue limit under the flat 8%-peak shape (control: isolates the queue cap)
 H  = host-specific hourly shape: economics (PV coincidence, queue-capped load) and capacity cap_eff = min(deliverable, Qmax[host,tier])
Peak-hour capacity constraint (per site/tier): sum_j x_ij <= cap_eff_it * y_it, where cap_eff_it is the largest daily kWh with P(wait in the worst hour) <= 20%.
Also reports the charger count each selected hub needs for its served load at the queue target, MIP gap and dual bound, naive/greedy baselines,
and cross-evaluation (flat-optimal portfolio re-assigned under H capacities).
Outputs: data/processed/hourly_milp_<variant>.json, data/processed/hourly_milp_summary.json
"""
import numpy as np, pandas as pd, pickle, json, sys, math, time, warnings
from scipy.optimize import milp, LinearConstraint, Bounds, linprog
from scipy.sparse import lil_matrix, csr_matrix
sys.path.insert(0, "scripts")
from model_lib import *
import hourly_demand as hd
warnings.filterwarnings("ignore")
P = "data/processed/"; BUD = [2, 5, 8, 12]
if sys.argv[1] == "summary":
    out = {v: json.load(open(P + f"hourly_milp_{v}.json")) for v in ("F", "FQ", "H")}
    # true (non-linearised) NPV of each selected portfolio: re-simulate each hub at its served load under that variant's economics
    CENTS = np.load(P + "hourly_shape_centroids.npy"); Zs = pickle.load(open(P + "solutions.pkl", "rb")); Cs = Zs["C"].set_index("cid"); pv_, hod_ = load_pv(); cfo = pd.read_parquet(P + "hourly_options.parquet")
    import importlib.util; spec = importlib.util.spec_from_file_location("h11", "scripts/11_hourly_effects.py")
    def simh(*a, **k): raise RuntimeError
    for v in out:
        dd = cfo[cfo.sf > 0]; op = dd.loc[dd.groupby(["cid", "tier"])[f"score_{v}"].idxmax()].set_index(["cid", "tier"])
        for key, o in out[v].items():
            if not isinstance(o, dict) or "sel" not in o or not o["sel"]: continue
            rows = [op.loc[(s_["cid"], s_["tier"])] for s_ in o["sel"]]; L = np.array([s_["served"] for s_ in o["sel"]]); L = np.maximum(L, 1.0)
            kwp = np.array([r_.kwp for r_ in rows]); bt = np.array([r_.batt for r_ in rows]); host = np.array([r_.host for r_ in rows]); pc = np.array([r_.pcap for r_ in rows]); capq = np.array([r_[f"cap_{v}"] for r_ in rows]); cpx = np.array([r_.capex for r_ in rows]); tv = np.array([r_.tv for r_ in rows])
            ys_ = np.array([Cs.loc[s_["cid"], "pv_kwh_kwp"] for s_ in o["sel"]]) / PV_REF if False else np.array([Cs.loc[s_["cid"], "pv_kwh_kwp"] for s_ in o["sel"]]) / pv_.sum()
            shp = np.tile(EV_SHAPE, (len(rows), 1)) if v != "H" else np.stack([CENTS[int(r_.cl)] for r_ in rows])
            L2 = np.minimum(L, capq)
            hp = np.stack([HOST_PROF[h] for h in host]); soc = np.zeros(len(L2)); pmax = bt / 2.0; acc = {k: np.zeros(len(L2)) for k in ("ev", "pv_ev", "pv_host", "bat_ev", "bat_host", "grid_ev", "spill")}
            for t in range(8760):
                h = hod_[t]; p = pv_[t] * kwp * ys_; ev = np.minimum(L2 * shp[:, h], pc); host_ = hp[:, h]; pe = np.minimum(p, ev); r2 = p - pe; ph = np.minimum(r2, host_); r2 -= ph
                ch = np.minimum(np.minimum(r2, pmax), (bt - soc) / 0.92); soc += ch * 0.92; sp = r2 - ch; av = np.minimum(soc * 0.98, pmax); de = np.minimum(ev - pe, av); av -= de; dh = np.minimum(host_ - ph, av); soc -= (de + dh) / 0.98
                acc["ev"] += ev; acc["pv_ev"] += pe; acc["pv_host"] += ph; acc["bat_ev"] += de; acc["bat_host"] += dh; acc["grid_ev"] += ev - pe - de; acc["spill"] += sp
            mg = margin_year(acc, cpx); ph_ = phi(L2, capq); npv_true = mg * ph_ - cpx + tv / (1 + A["disc"]) ** A["years"]
            o["npv_true_total"] = float(npv_true.sum()); o["n_npv_true_pos"] = int((npv_true > 0).sum())
    json.dump(out, open(P + "hourly_milp_summary.json", "w"), indent=1, default=float)
    for mode in ("coverage", "profit"):
        for b in BUD:
            print(mode, b, {v: (out[v][f"{mode}_{b}"]["n"], round(out[v][f"{mode}_{b}"]["served"]), round(out[v][f"{mode}_{b}"]["objective"] / 1e6, 3), round(out[v][f"{mode}_{b}"].get("npv_true_total", 0) / 1e6, 3), round(out[v][f"{mode}_{b}"]["gap"] or 0, 4)) for v in out})
    sys.exit()
V = sys.argv[1]
Z = pickle.load(open(P + "solutions.pkl", "rb")); C = Z["C"]; R = Z["R"]; cells = Z["cells"]    # repo-internal pipeline output
cf = pd.read_parquet(P + "hourly_options.parquet"); import os; CENT = np.load(P + "hourly_shape_centroids.npy") if os.path.exists(P + "hourly_shape_centroids.npy") else None; cx = cells[["x", "y"]].values
sc, cap, Ld = f"score_{V}", f"cap_{V}", f"Ld_{V}"
d = cf[cf.sf > 0]; opts = d.loc[d.groupby(["cid", "tier"])[sc].idxmax()].reset_index(drop=True)     # best solar option per site x tier, as in 07
opts["tvd"] = opts.tv / (1 + A["disc"]) ** A["years"]
opts["unit_margin"] = (opts[sc] + opts.capex - opts.tvd) / opts[Ld]        # lifetime margin USD per kWh/day of 2030 load (flat-per-kWh approximation, as in 07)
opts["capq"] = opts[cap]
sites = sorted(opts.cid.unique()); sidx = {c: k for k, c in enumerate(sites)}; Ci = C.set_index("cid")
pairs = {}
for c in sites:
    r = Ci.loc[c]; dist = np.hypot(cx[:, 0] - r.x, cx[:, 1] - r.y); js = np.where(dist <= 3500)[0]; js = js[R[js] > 0]
    pairs[c] = (js, np.exp(-dist[js] / 1500) * r.acc)
xv = [(sidx[c], j, a) for c in sites for j, a in zip(*pairs[c])]; nx = len(xv); ny = len(opts)
umax = opts.groupby("cid").unit_margin.max()
ysite = {}
for q, o in enumerate(opts.itertuples()): ysite.setdefault(sidx[o.cid], []).append(q)
xs = {}; cj = {}
for k, (s, j, a) in enumerate(xv): xs.setdefault(s, []).append(k); cj.setdefault(j, []).append(k)
print(V, "options", ny, "x-vars", nx, flush=True)
def build(budget, mode):
    N = ny + nx; cvec = np.zeros(N)
    for k, (s, j, a) in enumerate(xv): cvec[ny + k] = -(a if mode == "coverage" else umax[sites[s]])
    if mode == "profit": cvec[:ny] = (opts.capex - opts.tvd).values
    nrow = len(sites) * 3 + len(cj) + 1; M = lil_matrix((nrow, N)); ub = np.zeros(nrow); r = 0
    for s in range(len(sites)):
        for q in ysite[s]: M[r, q] = 1
        ub[r] = 1; r += 1
        for k in xs.get(s, []): M[r, ny + k] = 1
        for q in ysite[s]: M[r, q] = -opts.capq[q]
        ub[r] = 0; r += 1
        for k in xs.get(s, []): M[r, ny + k] = -1
        for q in ysite[s]: M[r, q] = A["umin"] * opts.capq[q]
        ub[r] = 0; r += 1
    for j, ks in cj.items():
        for k in ks: M[r, ny + k] = 1
        ub[r] = R[j]; r += 1
    M[r, :ny] = opts.capex.values; ub[r] = budget; r += 1
    return cvec, csr_matrix(M[:r]), np.full(r, -np.inf), ub[:r]
def solve(budget, mode, tl=90, gap=0.01):
    cvec, M, lb, ub = build(budget, mode); t0 = time.time()
    res = milp(cvec, constraints=LinearConstraint(M, lb, ub), integrality=np.r_[np.ones(ny), np.zeros(nx)], bounds=Bounds(0, np.r_[np.ones(ny), np.full(nx, np.inf)]), options=dict(time_limit=tl, mip_rel_gap=gap))
    if res.x is None: return dict(n=0, served=0, objective=0, gap=None, status=int(res.status))
    y = res.x[:ny] > 0.5; sel = opts[y].copy(); xs_ = res.x[ny:]; served = {}
    for k, (s, j, a) in enumerate(xv):
        if xs_[k] > 1e-6: served[sites[s]] = served.get(sites[s], 0) + xs_[k]
    sel["served"] = sel.cid.map(served).fillna(0)
    # charger count needed for the served load at the queue target (host hourly shape if H, else flat peak shape)
    need = []
    for r_ in sel.itertuples():
        shp = CENT[int(r_.cl)] if V == "H" else hd.erlang_peak_shape(0.08)
        need.append(hd.chargers_needed(max(r_.served, 1.0), shp))
    sel["dc_needed"] = need; sel["dc_installed"] = sel.tier.map(lambda t: TIERS[t]["dc"])
    npv_obj = float((sel.unit_margin * sel.served - sel.capex + sel.tvd).sum())     # NPV under this variant's economics at the served loads
    return dict(n=int(len(sel)), served=float(sel.served.sum()), served_pct_resid=float(sel.served.sum() / R.sum()), capex=float(sel.capex.sum()), npv_model=npv_obj,
                objective=float(-res.fun), gap=float(res.mip_gap) if getattr(res, "mip_gap", None) is not None else None, dual_bound=float(-res.mip_dual_bound) if getattr(res, "mip_dual_bound", None) is not None else None, status=int(res.status), sec=round(time.time() - t0, 1),
                tiers=sel.tier.value_counts().to_dict(), mean_dc_installed=float(sel.dc_installed.mean()), n_hubs_underqueued=int((sel.dc_needed > sel.dc_installed).sum()),
                sel=sel[["cid", "tier", "served", "dc_needed"]].round(1).to_dict("records"))
def assign(cids, qidx, mode="coverage"):
    """given fixed selected options (rows of opts), best assignment LP under this variant's capacities."""
    pos = {c: i for i, c in enumerate(cids)}; xl = []
    for c in cids:
        for j, a in zip(*pairs[c]): xl.append((pos[c], j, a))
    nxl = len(xl); capv = opts.capq.values[qidx]; w = np.array([a if mode == "coverage" else umax[cids[s]] for s, j, a in xl])
    Mx = lil_matrix((len(cids) + len(cells), nxl))
    for k, (s, j, a) in enumerate(xl): Mx[s, k] = 1; Mx[len(cids) + j, k] = 1
    r = linprog(-w, A_ub=csr_matrix(Mx), b_ub=np.r_[capv, R], bounds=(0, None), method="highs")
    srv = np.zeros(len(cids))
    for k, (s, j, a) in enumerate(xl): srv[s] += r.x[k]
    return srv, float(-r.fun)
out = {}
for mode in ("coverage", "profit"):
    for b in BUD:
        out[f"{mode}_{b}"] = solve(b * 1e6, mode); o = out[f"{mode}_{b}"]
        print(f"{V:2s} {mode:8s} ${b:>2}M -> {o['n']:3d} hubs served {o['served']:7.0f} kWh/d obj {o['objective'] / 1e6:7.3f}M gap {o['gap']} {o.get('sec')}s underqueued {o.get('n_hubs_underqueued')}", flush=True)
# baselines (coverage objective, same capacities): naive population rank at tier M, and greedy served-per-capex over all site x tier options
base = {}
for b in BUD:
    idxM = opts.index[opts.tier == "M"]; pool = C.sort_values("pop_3km", ascending=False); chosen = []; spent = 0; cpx = opts.set_index(["cid", "tier"]).capex
    for r_ in pool.itertuples():
        if (r_.cid, "M") in cpx.index and spent + cpx[(r_.cid, "M")] <= b * 1e6: chosen.append(r_.cid); spent += cpx[(r_.cid, "M")]
    qi = [opts.index[(opts.cid == c) & (opts.tier == "M")][0] for c in chosen]; sv, naive_w = assign(chosen, qi); naive = sv.sum()
    o2 = opts.copy(); o2["eff"] = np.minimum(o2.capq, 0.5 * o2.cid.map(Ci.reach)) / o2.capex; o2 = o2.sort_values("eff", ascending=False); ch2 = []; qi2 = []; sp = 0; used = set()
    for q, r_ in o2.iterrows():
        if r_.cid in used or sp + r_.capex > b * 1e6: continue
        ch2.append(r_.cid); qi2.append(q); sp += r_.capex; used.add(r_.cid)
    sv2, greedy_w = assign(ch2, qi2); greedy = sv2.sum(); m = out[f"coverage_{b}"]["served"]; mo = out[f"coverage_{b}"]["objective"]
    base[b] = dict(naive_pop_served=float(naive), naive_sites=len(chosen), greedy_eff_served=float(greedy), greedy_sites=len(ch2), milp_served=m, uplift_vs_naive_pct=float((m / naive - 1) * 100), uplift_vs_greedy_pct=float((m / greedy - 1) * 100), milp_cov_obj=mo, naive_cov_obj=naive_w, greedy_cov_obj=greedy_w, obj_uplift_vs_naive_pct=float((mo / naive_w - 1) * 100), obj_uplift_vs_greedy_pct=float((mo / greedy_w - 1) * 100)); print(V, b, base[b], flush=True)
out["baselines_coverage"] = base
# cross-evaluation: portfolio chosen under F re-assigned with THIS variant's capacities (only meaningful for V=H)
if V == "H":
    import os
    for _ in range(600):            # F runs in a parallel process: wait for its result file
        if os.path.exists(P + "hourly_milp_F.json"): break
        time.sleep(5)
    time.sleep(2); Fj = json.load(open(P + "hourly_milp_F.json")) if os.path.exists(P + "hourly_milp_F.json") else None
    if Fj:
        cross = {}
        for mode in ("coverage",):
            for b in BUD:
                sel = Fj[f"{mode}_{b}"]["sel"]; cids = [s["cid"] for s in sel]
                qi = [opts.index[(opts.cid == s["cid"]) & (opts.tier == s["tier"])][0] for s in sel]; srv, _w = assign(cids, qi, mode)
                cross[f"{mode}_{b}"] = dict(flat_portfolio_served_under_H=float(srv.sum()), H_optimal_served=out[f"{mode}_{b}"]["served"], flat_portfolio_served_under_F=Fj[f"{mode}_{b}"]["served"])
                print("cross", b, cross[f"{mode}_{b}"])
        out["cross_eval"] = cross
json.dump(out, open(P + f"hourly_milp_{V}.json", "w"), default=float)
