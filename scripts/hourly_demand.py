"""Hourly (time-varying) charging demand hook: profiles -> M(t)/M/c queue sizing -> battery dispatch LP.

Three parts, importable by 11_hourly_effects.py / 12_hourly_milp.py:
 1. PROFILES. A documented FALLBACK diurnal shape per host type (all ASSUMPTIONS, labelled, none measured in Cairo) and an
    adapter that switches to the shared population-surface API when /Users/khalid/projects/_shared_data/population/READY exists.
 2. QUEUE. M(t)/M/c with piecewise-constant hourly arrival rate, solved exactly by the Kolmogorov forward equations
    (matrix exponential per hour, truncated state space, periodic steady state by iterating whole days). Returns P(wait) per hour.
    `max_daily_kwh` finds the largest daily energy a c-charger bank can serve with P(wait in the worst hour) <= target, i.e. the
    peak-hour capacity constraint used by the MILP.
 3. DISPATCH. Daily battery/PV LP (HiGHS) against an arbitrary hourly EV profile + host profile.
Nothing in this file is observed demand. See docs/OR_MODEL.md section 7.
"""
import os, sys, math, importlib, numpy as np
from functools import lru_cache
from scipy.linalg import expm
from scipy.optimize import linprog
POP_DIR = "/Users/khalid/projects/_shared_data/population"
H24 = np.arange(24)

# ---------------------------------------------------------------- 1. profiles (fallback = ASSUMPTION)
def _n(v): v = np.asarray(v, float); return v / v.sum()
def _bump(c, w, amp=1.0): return amp * np.exp(-0.5 * ((H24 - c + 12) % 24 - 12) ** 2 / w ** 2)   # circular gaussian bump at hour c
PUBLIC = _n([.01, .01, .01, .01, .01, .02, .03, .04, .05, .06, .06, .07, .07, .06, .05, .05, .05, .06, .07, .08, .07, .05, .03, .02])  # sibling model_lib.EV_SHAPE (assumed double peak)
FALLBACK = {   # label: every row is an ASSUMPTION built from dwell logic of the host (no Cairo measurement); mixed 50/50 with PUBLIC below
 "public":     PUBLIC,
 "mall":       _n(0.02 + _bump(13, 2.5, .5) + _bump(20, 2.5, 1.0)),            # shopping: lunch hump + evening peak, closed ~02-09
 "hospital":   _n(0.25 + _bump(8, 1.5, .8) + _bump(15.5, 1.5, .7) + _bump(18, 1.5, .5)),   # 24 h site: shift changes 07-08 and 15-16, visiting 16-20
 "university": _n(0.03 + _bump(9.5, 2.0, 1.0) + _bump(14, 2.5, .8)),            # teaching day 08-16
 "compound":   _n(0.08 + _bump(19.5, 2.5, 1.0) + _bump(1, 3, .5) + _bump(7, 1.5, .3)),    # residents: evening arrival + overnight top-up
 "fuel":       _n(0.15 + _bump(8, 1.5, .6) + _bump(13, 2, .5) + _bump(18, 2, .8)),      # road flow: commute shoulders, ride-hail/taxi spread
 "parking":    PUBLIC,
}
HOST_MIX = 0.5   # weight of the host-specific shape vs the generic public shape (ASSUMPTION)

class PopAdapter:
    """Loads the shared population/time-of-day surface when READY exists; otherwise reports unavailable.
    The actual call signature is read from /Users/khalid/projects/_shared_data/population/README.md (see `hourly_shape`)."""
    def __init__(self, d=POP_DIR): self.d = d; self.mod = None
    def available(self): return os.path.exists(os.path.join(self.d, "READY"))
    def load(self):
        if not self.available(): return None
        if self.mod is None:
            sys.path.insert(0, self.d); self.mod = importlib.import_module("pop_api")
        return self.mod
    def hourly_shape(self, lat, lon, kind=None):
        """Return a 24-vector (sums to 1) or None. Only meaningful once README.md documents the real API."""
        m = self.load()
        if m is None: return None
        fn = getattr(m, "hourly_shape", None) or getattr(m, "hourly_profile", None)
        if fn is None: raise NotImplementedError("pop_api has no hourly_shape/hourly_profile: adapt PopAdapter.hourly_shape to README.md")
        v = np.asarray(fn(lat, lon), float); return v / v.sum()
POP = PopAdapter()

# ---- real surface helpers (population_surface); attraction curve = arrivals at destination, the right driver for destination chargers
_SURF = {}
def surface_shapes(lat, lon, field="attr"):
    """(n x 24 shapes summing to 1, unit ids) from the population surface for points; NaN rows where no unit within 300 m. None if surface unavailable."""
    m = POP.load()
    if m is None: return None
    import geopandas as gpd
    if field not in _SURF:
        h = m.load_hourly().pivot(index="unit_id", columns="hour", values=field); _SURF[field] = h.div(h.sum(axis=1), axis=0)
    g = gpd.GeoDataFrame(geometry=gpd.points_from_xy(np.asarray(lon), np.asarray(lat)), crs=4326); uid = m.assign_units(g).values
    out = np.full((len(uid), 24), np.nan); ok = uid >= 0; out[ok] = _SURF[field].reindex(uid[ok]).values; return out, uid
def cluster_shapes(S, K=8, seed=0):
    """k-means the shapes; rows with NaN get the PUBLIC fallback centroid (index K). Returns labels, centroids (K+1 x 24)."""
    from sklearn.cluster import KMeans
    ok = ~np.isnan(S).any(1); km = KMeans(K, n_init=5, random_state=seed).fit(S[ok]); lab = np.full(len(S), K); lab[ok] = km.labels_
    C = np.vstack([km.cluster_centers_ / km.cluster_centers_.sum(1, keepdims=True), PUBLIC]); return lab, C
def shape_for(host, lat=None, lon=None):
    """24-vector shape (sum 1) for one site. Real surface if available, else FALLBACK mix. Returns (shape, source_label)."""
    try:
        s = POP.hourly_shape(lat, lon, host) if lat is not None else None
    except Exception: s = None
    if s is not None: return s, "pop_api"
    h = FALLBACK.get(host, PUBLIC); return _n(HOST_MIX * h + (1 - HOST_MIX) * PUBLIC), "fallback_assumption"

# ---------------------------------------------------------------- 2. M(t)/M/c queue
def _gen(lam, mu, c, K):
    n = c + K + 1; Q = np.zeros((n, n))
    for i in range(n - 1): Q[i, i + 1] = lam
    for i in range(1, n): Q[i, i - 1] = min(i, c) * mu
    Q[np.diag_indices(n)] = -Q.sum(1); return Q
def mtmc_wait(lam_hr, mu, c, K=None, sub=4, days=14):
    """lam_hr: 24 arrival rates (sessions/h), mu: service rate (1/h), c: servers.
    Returns (p_wait_by_hour[24], arrival_weighted_p_wait, mean_queue_len_by_hour): P(all c busy at an arrival in that hour), PASTA within a piecewise-constant hour."""
    lam_hr = np.asarray(lam_hr, float); K = K or int(max(30, 8 * (lam_hr.max() / mu)))   # buffer large enough that truncation is immaterial
    n = c + K + 1; dt = 1.0 / sub; Pm = {}
    for l in np.unique(np.round(lam_hr, 9)): Pm[l] = expm(_gen(l, mu, c, K) * dt)
    pi = np.zeros(n); pi[0] = 1.0; busy = np.zeros(n); busy[c:] = 1.0; qlen = np.maximum(np.arange(n) - c, 0)
    for d in range(days):
        pw = np.zeros(24); ql = np.zeros(24)
        for h in range(24):
            P = Pm[np.round(lam_hr[h], 9)]
            for _ in range(sub):
                pw[h] += pi @ busy / sub; ql[h] += pi @ qlen / sub; pi = pi @ P
        if d >= 3 and np.abs(pi - pi0).max() < 1e-9: break
        pi0 = pi.copy()
    aw = (pw * lam_hr).sum() / max(lam_hr.sum(), 1e-12)
    return pw, aw, ql
def lam_profile(kwh_day, shape, dc_share=0.7, sess_kwh=30.0):
    """DC session arrivals per hour from daily energy and a 24-h shape."""
    return kwh_day * dc_share * np.asarray(shape) / sess_kwh
def max_daily_kwh(shape, c, target=0.20, sess_min=35.0, dc_share=0.7, sess_kwh=30.0, crit="peak", hi=None):
    """Largest daily kWh (all chargers, DC share carried by c DC units) with worst-hour (crit='peak') or arrival-weighted
    ('avg') P(wait) <= target in the periodic M(t)/M/c steady state. Bisection on the scale of the profile."""
    mu = 60.0 / sess_min; lo = 0.0; hi = hi or c * mu * sess_kwh / dc_share * 24.0   # 100% plug utilisation is the upper bracket
    for _ in range(40):
        mid = 0.5 * (lo + hi); pw, aw, _ = mtmc_wait(lam_profile(mid, shape, dc_share, sess_kwh), mu, c)
        v = pw.max() if crit == "peak" else aw
        if v <= target: lo = mid
        else: hi = mid
        if hi - lo < max(0.5, 0.003 * hi): break
    return lo
def chargers_needed(kwh_day, shape, target=0.20, sess_min=35.0, dc_share=0.7, sess_kwh=30.0, crit="peak", cmax=40):
    mu = 60.0 / sess_min; lam = lam_profile(kwh_day, shape, dc_share, sess_kwh)
    for c in range(1, cmax):
        pw, aw, _ = mtmc_wait(lam, mu, c); v = pw.max() if crit == "peak" else aw
        if v <= target: return c
    return cmax
FLAT_SHAPE = np.full(24, 1 / 24.0)
def erlang_peak_shape(peak=0.08):
    """The flat-model assumption (peak hour = 8% of daily energy, constant-rate Erlang C) expressed as a 24-h shape: the peak hour carries `peak`, others share the rest equally."""
    s = np.full(24, (1 - peak) / 23.0); s[19] = peak; return s

# ---------------------------------------------------------------- 3. battery / PV dispatch LP against an hourly profile
def day_lp(pv_kw_day, ev_kwh24, host_kw24, price24, batt, eta=0.92, eta_d=0.98):
    """One-day LP, minimise grid cost. vars: g, c, d, e, pu per hour. Returns (cost, grid_kwh_total, pv_used_kwh)."""
    n = 24; load = np.asarray(ev_kwh24) + np.asarray(host_kw24); p = np.asarray(pv_kw_day)
    cost = np.r_[price24, np.zeros(4 * n)]; Aeq = np.zeros((2 * n, 5 * n)); beq = np.zeros(2 * n)
    for h in range(n):
        Aeq[h, h] = 1; Aeq[h, 2 * n + h] = eta_d; Aeq[h, 4 * n + h] = 1; Aeq[h, n + h] = -1; beq[h] = load[h]
        Aeq[n + h, 3 * n + h] = 1; Aeq[n + h, n + h] = -eta; Aeq[n + h, 2 * n + h] = 1 / eta_d
        if h > 0: Aeq[n + h, 3 * n + h - 1] = -1
    bounds = [(0, None)] * n + [(0, batt / 2)] * n + [(0, batt / 2)] * n + [(0, batt)] * n + [(0, float(p[h])) for h in range(n)]
    r = linprog(cost, A_eq=Aeq, b_eq=beq, bounds=bounds, method="highs")
    return (r.fun, r.x[:n].sum(), r.x[4 * n:].sum()) if r.status == 0 else (np.nan, np.nan, np.nan)
def battery_value(pv_kwh_per_kwp_hourly, kwp, batt, ev_daily_kwh, shape, host_kw24, price24, days=range(0, 365, 5)):
    """Annual grid-cost saving (EGP) of a battery of size `batt` vs none, hourly profile `shape`."""
    ds = list(days); tot = {0.0: 0.0, batt: 0.0}
    for b in tot:
        for d in ds:
            tot[b] += day_lp(pv_kwh_per_kwp_hourly[d * 24:(d + 1) * 24] * kwp, ev_daily_kwh * np.asarray(shape), host_kw24, price24, b)[0]
    return (tot[0.0] - tot[batt]) * 365 / len(ds)
