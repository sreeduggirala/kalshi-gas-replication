"""Stage 2 (post-kill-test, NOT pre-registered; all exploratory/robustness):
 A. inference clustered by event vs by target week
 B. horizon profile on the weekly ladder vs fixed, adaptive, and ORACLE-nowcast benchmarks
 C. calibration (PIT / central-interval coverage) of the market ladder
Benchmark distributions use EX-POST per-(model,h) error sd (favours the benchmarks)."""
import sys, json, numpy as np, pandas as pd
from datetime import datetime
from datetime import timedelta
from scipy.stats import norm
import statsmodels.api as sm
src = open("analysis/killtest.py").read().split("# ---------------------------------------------------------------- ladders")[0]
exec(src)
X = pd.read_pickle(D + "panel.pkl")
X["ev_id"] = X.event
Ad = AAA[AAA.index >= "2026-01-01"].asfreq("D"); dA = Ad.diff()
rbd = rb.chg.reindex(pd.date_range("2025-12-01", Ad.index.max() + timedelta(days=10), freq="D")).fillna(0.0)

# ------------------------------------------------ linear daily models (MOM family, ASYM-roll)
def mom_feats(t, A, dAh, anc):
    g = anc + b * rb_at(t - timedelta(days=1)) - A[t - timedelta(days=1)]
    return [1.0, dAh.get(t - timedelta(days=1), np.nan), dAh.get(t - timedelta(days=2), np.nan),
            rbd.get(t - timedelta(days=1), 0.0), rbd.get(t - timedelta(days=2), 0.0), rbd.get(t - timedelta(days=3), 0.0), g]
TR = []
for t in dA.dropna().index:
    f = mom_feats(t, Ad, dA, anchor(t - timedelta(days=1)))
    if not np.isnan(f).any(): TR.append((t, f, dA[t]))
TRt = np.array([x[0] for x in TR], dtype="datetime64[ns]"); TRX = np.array([x[1] for x in TR]); TRy = np.array([x[2] for x in TR])

def fit_mom(s, window=None, hl=None, minobs=40):
    m = TRt <= np.datetime64(s)
    if window: m &= TRt > np.datetime64(s - timedelta(days=window))
    if m.sum() < min(minobs, window or minobs): return None
    Xa, ya = TRX[m], TRy[m]
    if hl:
        age = (np.datetime64(s) - TRt[m]).astype("timedelta64[D]").astype(float); w = np.sqrt(0.5 ** (age / hl))
        Xa, ya = Xa * w[:, None], ya * w
    return np.linalg.lstsq(Xa, ya, rcond=None)[0]

def path_mom(beta, s, h, oracle=0):
    """oracle=k: the model is handed the next k AAA prints not yet public at the 16:00 ET snapshot
    (AAA(s) is published the morning of s, so these are AAA(s+1..s+k))."""
    A = Ad[Ad.index <= s].copy(); start = s
    for j in range(1, int(oracle) + 1):
        nxt = s + timedelta(days=j)
        if nxt not in Ad.index or np.isnan(Ad[nxt]): return np.nan
        A[nxt] = Ad[nxt]; start = nxt; h -= 1
    dAh = A.diff(); anc = anchor(s); t = start
    for _ in range(h):
        t = t + timedelta(days=1)
        f = np.array(mom_feats(t, A, dAh, anc))
        f[3:6] = [rbd.get(t - timedelta(days=k), 0.0) if t - timedelta(days=k) <= s else 0.0 for k in (1, 2, 3)]
        f[6] = anc + b * rb_at(s) - A[t - timedelta(days=1)]  # hold RBOB at the snapshot settlement: no future prices
        d = float(f @ beta); A[t] = A[t - timedelta(days=1)] + d; dAh[t] = d
    return A[t]

def asym_roll(s, h, window=90, oracle=0):
    """Daily asymmetric ECM fully re-estimated (a, b, λ±) on the trailing window."""
    idx = [t for t in Ad.index if s - timedelta(days=window) < t <= s and not np.isnan(Ad[t])]
    if len(idx) < 30: return np.nan
    R = np.array([rb_at(t - timedelta(days=1)) for t in idx]); A_ = Ad[idx].values
    bb, aa = np.polyfit(R, A_, 1)
    gap = aa + bb * R[:-1] - A_[:-1]; dy = np.diff(A_)
    lu, ld = np.linalg.lstsq(np.c_[gap.clip(min=0), gap.clip(max=0)], dy, rcond=None)[0]
    A = Ad[s]; Rn = rb_at(s); n = h
    for j in range(1, int(oracle) + 1):
        nxt = s + timedelta(days=j)
        if nxt not in Ad.index or np.isnan(Ad[nxt]): return np.nan
        A = Ad[nxt]; n -= 1
    for _ in range(n):
        g = aa + bb * Rn - A; A += (lu if g > 0 else ld) * g
    return A


# ------------------------------------------------ monthly ladder snapshots (breaks horizon/weekday confound)
C = json.load(open(D + "candles.json"))
def pav(y):
    out = []
    for i, v in enumerate(y):
        out.append([v, 1.0, [i]])
        while len(out) > 1 and out[-2][0] < out[-1][0]:
            v2, w2, i2 = out.pop(); v1, w1, i1 = out.pop(); out.append([(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2, i1 + i2])
    r = [0.0] * len(y)
    for v, _, idx in out:
        for i in idx: r[i] = v
    return np.array(r)
LM = M[(M["_series"] == "KXAAAGASM") & (M["T"] >= "2026-01-01") & (M["T"] <= "2026-12-08")]
rowsM = []
for ev, g in LM.groupby("event_ticker"):
    T = g["T"].iloc[0]; y = AAA.get(T, np.nan)
    if np.isnan(y): continue
    g = g.assign(k=pd.to_numeric(g.floor_strike)).sort_values("k")
    for h in range(1, 8):
        sd = T - timedelta(days=h); snap = int(datetime(sd.year, sd.month, sd.day, 16, tzinfo=ET).timestamp())
        ks, mids = [], []
        for t, k in zip(g.ticker, g.k):
            cs = [c for c in (C.get(t) or []) if snap - 4 * 3600 < c[0] <= snap]
            if not cs: continue
            _, bid, ask, _, _ = cs[-1]
            if bid is None or ask is None or ask - bid > 0.10 or ask <= 0 or bid >= 1 or ask < bid: continue
            ks.append(k); mids.append((bid + ask) / 2)
        if len(ks) >= 4 and sd in AAA.index:
            ks = np.array(ks); S = pav(mids); med = np.nan
            if S[0] >= 0.5 >= S[-1] and (S < 0.5).any():
                j = int(np.argmax(S < 0.5))
                med = ks[j - 1] + (S[j - 1] - 0.5) / (S[j - 1] - S[j]) * (ks[j] - ks[j - 1]) if j > 0 and S[j - 1] != S[j] else ks[j]
            out = (y > ks).astype(float); w = np.gradient(ks) if len(ks) > 1 else np.ones(1)
            rowsM.append(dict(series="KXAAAGASM", event=ev, T=T, s=sd, h=h, y=y, A=AAA[sd], ks=ks, S=S, out=out, w=w, med=med,
                              brier_mkt=float(((S - out) ** 2 * w).sum()), mom5=rb_mom5(sd), wk=T.strftime("%G-%V")))
XM = pd.DataFrame(rowsM)
print(f"monthly snapshots: {len(XM)} from {XM.event.nunique() if len(XM) else 0} events (>=4 quoted strikes)")
X = pd.concat([X, XM], ignore_index=True); X["ev_id"] = X.event
specs = {"MOM_exp": dict(), "MOM_w30": dict(window=30), "MOM_w60": dict(window=60), "MOM_w90": dict(window=90),
         "MOM_hl21": dict(hl=21), "MOM_hl45": dict(hl=45)}
cache = {}
for r in X.itertuples():
    for k, kw in specs.items():
        if (k, r.s) not in cache: cache[(k, r.s)] = fit_mom(r.s, **kw)
for k in specs:
    for o in (0, 1, 2):
        suf = {0: "", 1: "_OR1", 2: "_OR2"}[o]
        X["mu_" + k + suf] = [path_mom(cache[(k, r.s)], r.s, r.h, oracle=o) if cache[(k, r.s)] is not None and r.h > o else np.nan for r in X.itertuples()]
for w in (45, 90):
    for o in (0, 1, 2):
        suf = {0: "", 1: "_OR1", 2: "_OR2"}[o]
        X[f"mu_ASYMr{w}{suf}"] = [asym_roll(r.s, r.h, w, oracle=o) if r.h > o else np.nan for r in X.itertuples()]
for o in (1, 2):
    X[f"mu_RW_OR{o}"] = [Ad.get(r.s + timedelta(days=o), np.nan) if r.h > o else np.nan for r in X.itertuples()]
# fixed pre-registered models for monthly rows (recompute ASYM/RW means; killtest did not score monthly)
mm = X.series == "KXAAAGASM"
X.loc[mm, "mu_RW"] = X.loc[mm, "A"]
X.loc[mm, "mu_ASYM"] = [model_mean("ASYM", r.A, r.s, r.h) for r in X[mm].itertuples()]
# equal-weighted pool of the ten real-time models; missing wherever any of them is missing
X["mu_POOL"] = X[["mu_" + m for m in ["RW", "ASYM", "ASYMr45", "ASYMr90", *specs]]].mean(axis=1, skipna=False)
models = [c[3:] for c in X.columns if c.startswith("mu_") and c not in ("mu_SYM", "mu_MOM")]
for m in models:
    e = X.y - X["mu_" + m]; sd = e.groupby([X.series, X.h]).transform("std")
    X["e_" + m] = e
    X["br_" + m] = [float(((1 - norm.cdf((r.ks - mu) / s_)) - r.out) ** 2 @ r.w) if np.isfinite(mu) and np.isfinite(s_) and s_ > 0 else np.nan
                    for r, mu, s_ in zip(X.itertuples(), X["mu_" + m], sd)]
X["e_mkt"] = X.y - X.med
wk_order = {w: i for i, w in enumerate(sorted(X.wk.unique()))}
for L in (2, 4): X[f"blk{L}"] = X.wk.map(lambda w: wk_order[w] // L)

def boot(df, stat, key, n=2000, seed=11):
    rng_ = np.random.default_rng(seed); ks_ = df[key].unique(); g = {k: d for k, d in df.groupby(key)}
    bs = [stat(pd.concat([g[k] for k in rng_.choice(ks_, len(ks_))])) for _ in range(n)]
    return stat(df), *np.nanpercentile(bs, [2.5, 97.5])
def ci(df, stat, keys=("ev_id", "wk", "blk2", "blk4"), scale=1.0, f="{:+.2f}"):
    out = []
    for k in keys:
        e, lo, hi = boot(df, stat, k); out.append(f"{k}[{f.format(lo*scale)},{f.format(hi*scale)}]")
    return f.format(e * scale) + "  " + " ".join(out)

# ================================================= A. clustering / block length
print("\nA. INFERENCE — Brier market − benchmark (×1e-4), CIs by event / target-week / 2-week / 4-week blocks")
for tag, df in (("weekly ladder", X[X.series == "KXAAAGASW"]), ("daily+weekly", X[X.series != "KXAAAGASM"])):
    for m in ("ASYM", "MOM_exp"):
        d = df.dropna(subset=["br_" + m])
        print(f"  {tag:13s} vs {m:8s} n={len(d)} ev={d.ev_id.nunique()} wk={d.wk.nunique()}: " + ci(d, lambda z: (z.brier_mkt - z["br_" + m]).mean(), scale=1e4, f="{:+.0f}"))
W = X[(X.series == "KXAAAGASW")].dropna(subset=["med", "mu_MOM_exp"])
for cl in ("ev_id", "blk2", "blk4"):
    Z = sm.add_constant(np.c_[W.med - W.A, W.mu_MOM_exp - W.A])
    f = sm.OLS(W.y - W.A, Z).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(W[cl])[0]})
    print(f"  encompassing weekly, cluster={cl} G={W[cl].nunique()}: mkt {f.params.iloc[1]:.2f} (t={f.tvalues.iloc[1]:.1f})  MOM {f.params.iloc[2]:.2f} (t={f.tvalues.iloc[2]:.1f})")
def coef(z):
    Z = sm.add_constant(np.c_[z.med - z.A, z.mu_MOM_exp - z.A]); return sm.OLS(z.y - z.A, Z).fit().params.iloc[1]
print("  pairs-cluster bootstrap, market coefficient: " + ci(W, coef))

# ================================================= B. horizon profile
fixed = ["RW", "ASYM", "MOM_exp"]
adapt = [m for m in models if "_OR" not in m and m not in fixed + ["POOL"]]
or1 = [m for m in models if m.endswith("_OR1")]; or2 = [m for m in models if m.endswith("_OR2")]
def profile(ser, label):
    print(f"\nB. HORIZON PROFILE — {label}. MAE ¢ of median (market) / mean (models).")
    print("   Real-time: RW, ASYM (pre-reg), MOM_exp, and adaptive MOM_w30/60/90, MOM_hl21/45, ASYMr45/90.")
    print("   BOUNDS (not forecasts): OR1/OR2 = model handed the next 1/2 unpublished AAA prints; 'best' = chosen ex post.")
    rows = []
    for h in range(1, 8):
        d = X[(X.series == ser) & (X.h == h)].dropna(subset=["med"])
        if len(d) < 5: continue
        r = {"h": h, "n": len(d), "weekday": d.s.dt.day_name().mode()[0][:3] if ser != "KXAAAGASM" else "mixed", "mkt": d.e_mkt.abs().mean() * 100}
        for m in fixed: r[m] = d["e_" + m].abs().mean() * 100
        ba = min(adapt, key=lambda m: d["e_" + m].abs().mean()); r["best adaptive (bound)"] = f"{ba} {d['e_'+ba].abs().mean()*100:.2f}"
        for tag, fam, mino in (("OR1", or1, 2), ("OR2", or2, 3)):
            if h < mino: continue
            bo = min(fam, key=lambda m: d["e_" + m].abs().mean() if d["e_" + m].notna().sum() else np.inf)
            dd = d.dropna(subset=["e_" + bo])
            e, lo, hi = boot(dd, lambda z: (z.e_mkt.abs() - z["e_" + bo].abs()).mean(), "ev_id")
            r[f"best {tag} (bound)"] = f"{bo.replace('_'+tag,'')} {dd['e_'+bo].abs().mean()*100:.2f}"
            r[f"mkt−{tag} MAE [event CI]"] = f"{e*100:+.2f} [{lo*100:+.2f},{hi*100:+.2f}]"
        rows.append(r)
    P = pd.DataFrame(rows).set_index("h"); pd.set_option("display.width", 320); pd.set_option("display.max_columns", 40)
    print(P.round(2).to_string())
profile("KXAAAGASW", "weekly ladder (h ≡ weekday)")
profile("KXAAAGASM", "monthly ladder (month-end targets: weekday varies with h)")
for ser, lab in (("KXAAAGASW", "weekly"), ("KXAAAGASM", "monthly")):
    for tag, fam, hmin in (("OR1", or1, 3), ("OR2", or2, 4)):
        d = X[(X.series == ser) & (X.h >= hmin)].dropna(subset=["med"])
        if not len(d): continue
        bo = min(fam, key=lambda m: d["e_" + m].abs().mean() if d["e_" + m].notna().sum() else np.inf)
        dd = d.dropna(subset=["e_" + bo])
        print(f"\n  POOLED {lab} h≥{hmin} vs ex-post-best {tag} bound ({bo}): n={len(dd)} ev={dd.ev_id.nunique()} MAE mkt {dd.e_mkt.abs().mean()*100:.2f}¢ vs {dd['e_'+bo].abs().mean()*100:.2f}¢")
        print("     MAE diff ¢: " + ci(dd, lambda z: (z.e_mkt.abs() - z["e_" + bo].abs()).mean(), scale=100))
        d2 = dd.dropna(subset=["br_" + bo])
        print("     Brier diff ×1e-4: " + ci(d2, lambda z: (z.brier_mkt - z["br_" + bo]).mean(), scale=1e4, f="{:+.0f}"))
d = X[X.series == "KXAAAGASD"]
print("\n  daily ladder h=1 MAE: mkt %.2f¢; RW %.2f; MOM_exp %.2f; best adaptive (bound) %.2f; RW_OR1 would be 0 by construction" % (
    d.e_mkt.abs().mean() * 100, d.e_RW.abs().mean() * 100, d.e_MOM_exp.abs().mean() * 100, min(d["e_" + m].abs().mean() for m in adapt) * 100))

# ================================================= C. calibration
print("\nC. CALIBRATION (PIT from the market ladder; y beyond quoted strikes -> edge value)")
def pit(r):
    F = 1 - r.S; return float(np.interp(r.y, r.ks, F, left=F[0], right=F[-1]))
X["pit"] = [pit(r) for r in X.itertuples()]
for tag, d in (("daily h=1", X[X.series == "KXAAAGASD"]), ("weekly h=1-3", X[(X.series == "KXAAAGASW") & (X.h <= 3)]),
               ("weekly h=4-7", X[(X.series == "KXAAAGASW") & (X.h >= 4)]), ("monthly h=1-7", X[X.series == "KXAAAGASM"])):
    if not len(d): continue
    p = d.pit
    cov = {f"{int(c*100)}%": ((p >= (1 - c) / 2) & (p <= 1 - (1 - c) / 2)).mean() for c in (0.5, 0.8, 0.9)}
    outside = np.mean([(r.y < r.ks.min()) or (r.y > r.ks.max()) for r in d.itertuples()])
    e50 = boot(d.assign(c50=((p >= .25) & (p <= .75)).astype(float)), lambda z: z.c50.mean(), "ev_id" if tag.startswith("daily") else "wk")
    print(f"  {tag:13s} n={len(d)} coverage " + " ".join(f"{k} {v:.2f}" for k, v in cov.items()) + f" (50% CI [{e50[1]:.2f},{e50[2]:.2f}])"
          + f" | PIT quintiles {np.histogram(p, bins=5, range=(0, 1))[0].tolist()} | y beyond strikes {outside:.2f} | mean PIT {p.mean():.2f}")
X.drop(columns=["ks", "S", "out", "w"]).to_parquet(D + "stage2_panel.parquet")
