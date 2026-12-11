"""Second review round (2026-12-10). All POST HOC.
 1. Roll-adjusted RBOB: the long-run gap uses a back-adjusted series local to each snapshot, so
    front-month roll jumps (summer/winter grade, up to 30c) do not lurch the target.
 2. Lagged anchor: intercept re-anchored on (s-35, s-7] so the latest RBOB move cannot leak in.
 3. RMSE-based benchmark spreads (std around a biased mean is too narrow).
 4. T1 decomposition: difference (speed) and sum (one-sided) of fall/rise mean errors.
 5. Wild-cluster bootstrap (Webb weights) for the few-cluster results.
 6. Oracle bounds pooled over h = 3..7 for both oracles.
 7. Monthly ladder at horizons 8..31 days.
 8. 13 July: score each contract against its own settlement value.
 9. Weekly Eq. (1) refit on 2026 EIA data (like-for-like speed comparison).
Run from repository root: uv run --with statsmodels --with scipy python analysis/review2.py
"""
import numpy as np, pandas as pd, json
from datetime import datetime, timedelta
from scipy.stats import norm
src = open("analysis/stage2.py").read().split("# ------------------------------------------------ monthly ladder snapshots")[0]
exec(src)  # killtest header (AAA, rb, rb_at, anchor, model_mean, lam, b, P...), Ad, rbd, mom_feats, TR*, fit_mom, path_mom
PK = X  # panel.pkl rows (daily + weekly) with ks/out/w
S = pd.read_parquet(D + "stage2_panel.parquet")
S = S.iloc[: len(PK)].copy()
assert (S.event.values == PK.event.values).all()
for c in ("ks", "out", "w"): S[c] = PK[c].values

# ------------------------------------------------ fast RBOB lookups
ridx = rb.index.values; rpx = rb.price.values; cum = rb.chg.fillna(0).cumsum().values
def _i(day): return np.searchsorted(ridx, np.datetime64(day), side="right") - 1
def rb_fast(day): i = _i(day); return rpx[i] if i >= 0 else np.nan
def radj(t, s):  # RBOB level at t expressed in the contract that is front at s (same-contract changes chained)
    it, is_ = _i(t), _i(s); return rpx[is_] - (cum[is_] - cum[it])

def anchor_ra(day):
    obs = AAA[(AAA.index > day - timedelta(days=28)) & (AAA.index <= day)]
    return np.mean([v - b * radj(t - timedelta(days=1), day) for t, v in obs.items()]) if len(obs) else np.nan
def anchor_lag(day, lag=7):
    obs = AAA[(AAA.index > day - timedelta(days=28 + lag)) & (AAA.index <= day - timedelta(days=lag))]
    return np.mean([v - b * rb_fast(t - timedelta(days=1)) for t, v in obs.items()]) if len(obs) else np.nan
def asym_mean(A, day, h, anc):
    a, R = anc(day), rb_fast(day); lu, ld = lam["ASYM"]
    for _ in range(h):
        g = a + b * R - A; A = A + (lu if g > 0 else ld) * g
    return A

S["mu_ASYMra"] = [asym_mean(r.A, r.s, r.h, anchor_ra) for r in S.itertuples()]
S["mu_ASYMlag"] = [asym_mean(r.A, r.s, r.h, anchor_lag) for r in S.itertuples()]

# roll-adjusted MOM_hl21: rebuild training rows with the roll-adjusted anchor, swap globals, reuse fit/path
TR_ra = []
for t in dA.dropna().index:
    f = mom_feats(t, Ad, dA, anchor_ra(t - timedelta(days=1)))
    if not np.isnan(f).any(): TR_ra.append((t, f, dA[t]))
_orig = (TRt, TRX, TRy, anchor)
TRt = np.array([x[0] for x in TR_ra], dtype="datetime64[ns]"); TRX = np.array([x[1] for x in TR_ra]); TRy = np.array([x[2] for x in TR_ra])
anchor = anchor_ra
fits = {s: fit_mom(s, hl=21) for s in S.s.unique()}
for o, suf in ((0, ""), (1, "_OR1"), (2, "_OR2")):
    S["mu_MOM_hl21ra" + suf] = [path_mom(fits[r.s], r.s, r.h, oracle=o) if fits[r.s] is not None and r.h > o else np.nan for r in S.itertuples()]
TRt, TRX, TRy, anchor = _orig

# ------------------------------------------------ scores with std- and rmse-based spreads
def brier(mu, s_, r): return float(((1 - norm.cdf((r.ks - mu) / s_)) - r.out) ** 2 @ r.w)
MODELS = ["ASYM", "ASYMra", "ASYMlag", "RW", "MOM_hl21", "MOM_hl21ra", "MOM_hl21_OR1", "MOM_hl21ra_OR1", "MOM_hl21_OR2", "MOM_hl21ra_OR2"]
for m in MODELS:
    e = S.y - S["mu_" + m]; S["e_" + m] = e
    g = e.groupby([S.series, S.h])
    for tag, sd in (("std", g.transform("std")), ("rmse", np.sqrt((e ** 2).groupby([S.series, S.h]).transform("mean")))):
        S[f"b{tag}_{m}"] = [brier(mu, s_, r) if np.isfinite(mu) and s_ > 0 else np.nan for r, mu, s_ in zip(S.itertuples(), S["mu_" + m], sd)]

def boot(df, f, key, n=2000, seed=11):
    rng_ = np.random.default_rng(seed); ks_ = df[key].unique(); g = {k: d for k, d in df.groupby(key)}
    bs = [f(pd.concat([g[k] for k in rng_.choice(ks_, len(ks_))])) for _ in range(n)]
    return f(df), *np.nanpercentile(bs, [2.5, 97.5])
fmtc = lambda x, s=100, p=2: f"{x[0]*s:+.{p}f} [{x[1]*s:+.{p}f},{x[2]*s:+.{p}f}]"

print("\n1-3. BENCHMARK VARIANTS (market minus model; event bootstrap)")
for tag, df in (("weekly h3-7", S[(S.series == "KXAAAGASW") & (S.h >= 3)]), ("daily", S[S.series == "KXAAAGASD"])):
    for m in ("ASYM", "ASYMra", "ASYMlag", "RW", "MOM_hl21", "MOM_hl21ra"):
        d = df.dropna(subset=["med", "e_" + m, "bstd_" + m, "brmse_" + m])
        mae = boot(d, lambda z: (z.e_mkt.abs() - z["e_" + m].abs()).mean(), "ev_id")
        bs = boot(d, lambda z: (z.brier_mkt - z["bstd_" + m]).mean(), "ev_id")
        br = boot(d, lambda z: (z.brier_mkt - z["brmse_" + m]).mean(), "ev_id")
        print(f"  {tag:11s} {m:11s} n={len(d):3d} MAE {d['e_'+m].abs().mean()*100:.2f} diff {fmtc(mae)} | Brier(std) {d['bstd_'+m].mean()*1e4:.0f} diff {fmtc(bs,1e4,0)} | Brier(rmse) {d['brmse_'+m].mean()*1e4:.0f} diff {fmtc(br,1e4,0)}")

print("\n4. T1 DECOMPOSITION, pooled daily+weekly h1-7, rows with a market median (as in the kill test); week bootstrap, cents")
d1 = S.dropna(subset=["e_mkt"])
for c in ("mkt", "ASYM", "ASYMra", "ASYMlag", "RW", "MOM_hl21", "MOM_hl21ra"):
    d = d1.dropna(subset=["e_" + c]); col = "e_" + c
    dif = boot(d, lambda z: z.loc[z.mom5 < 0, col].mean() - z.loc[z.mom5 > 0, col].mean(), "wk")
    sm_ = boot(d, lambda z: z.loc[z.mom5 < 0, col].mean() + z.loc[z.mom5 > 0, col].mean(), "wk")
    print(f"  {c:11s} n={len(d)} fall-rise {fmtc(dif)} | fall+rise {fmtc(sm_)} | fall {d.loc[d.mom5<0,col].mean()*100:+.2f} rise {d.loc[d.mom5>0,col].mean()*100:+.2f}")

# ------------------------------------------------ 5. wild-cluster bootstrap (Webb six-point weights)
WEBB = np.array([-np.sqrt(1.5), -1, -np.sqrt(.5), np.sqrt(.5), 1, np.sqrt(1.5)])
def wcr_mean_ci(d, cl, B=9999, seed=3, grid=None):
    """WCR bootstrap p-value for H0: mean(d)=delta; CI by test inversion over `grid`."""
    rng_ = np.random.default_rng(seed); codes, G = pd.factorize(cl); G = len(G); n = len(d)
    ng = np.bincount(codes, minlength=G).astype(float); W_ = rng_.choice(WEBB, size=(B, G))
    def tstat(sums, mean):  # CR1 t for mean from cluster sums
        res = sums - ng * mean; se = np.sqrt(G / (G - 1) * (res ** 2).sum(-1)) / n
        return se
    def pval(delta):
        u = d - delta; U = np.bincount(codes, weights=u, minlength=G)
        S0 = np.bincount(codes, weights=d, minlength=G); m0 = d.mean(); t0 = (m0 - delta) / tstat(S0, m0)
        Sb = ng * delta + W_ * U; mb = Sb.sum(1) / n; tb = (mb - delta) / tstat(Sb, mb[:, None])
        return (np.abs(tb) >= abs(t0)).mean(), t0
    p0, t0 = pval(0.0)
    ci = None
    if grid is not None:
        keep = [g for g in grid if pval(g)[0] >= 0.05]; ci = (min(keep), max(keep)) if keep else None
    return d.mean(), t0, p0, ci, G

def wcr_ols(y, Xm, cl, j, B=9999, seed=5):
    """WCR p-value for H0: beta_j = 0 (restricted residuals), CR1 t."""
    rng_ = np.random.default_rng(seed); codes, Gs = pd.factorize(cl); G = len(Gs); n, k = Xm.shape
    XtXi = np.linalg.inv(Xm.T @ Xm)
    def tj(yv):
        bt = XtXi @ Xm.T @ yv.T; e = yv.T - Xm @ bt  # (n,B)
        # cluster scores per draw
        meat = np.zeros((e.shape[1], k, k))
        for g in range(G):
            mk = codes == g; s_ = Xm[mk].T @ e[mk]  # (k,B)
            meat += np.einsum("ib,jb->bij", s_, s_)
        V = G / (G - 1) * (n - 1) / (n - k) * np.einsum("ij,bjk,kl->bil", XtXi, meat, XtXi)
        return bt[j] / np.sqrt(V[:, j, j]), bt[j]
    t0, b0 = tj(y[None, :]); t0, b0 = t0[0], b0[0]
    Xr = np.delete(Xm, j, 1); br_ = np.linalg.lstsq(Xr, y, rcond=None)[0]; fit_r = Xr @ br_; ur = y - fit_r
    W_ = rng_.choice(WEBB, size=(B, G))[:, codes]; ys = fit_r[None, :] + W_ * ur[None, :]
    tb, _ = tj(ys)
    return b0, t0, (np.abs(tb) >= abs(t0)).mean(), G

print("\n5. WILD-CLUSTER BOOTSTRAP (Webb weights, 9,999 draws)")
Wk37 = S[(S.series == "KXAAAGASW") & (S.h >= 3)].dropna(subset=["med"])
for m in ("MOM_hl21_OR1", "MOM_hl21ra_OR1"):
    d = Wk37.dropna(subset=["e_" + m]); diff = (d.e_mkt.abs() - d["e_" + m].abs()).values
    for cl in ("ev_id", "blk4"):
        mu, t0, p, ci, G = wcr_mean_ci(diff, d[cl].values, grid=np.arange(-0.03, 0.01, 0.0002))
        print(f"  OR1 MAE diff vs {m:15s} clusters={cl:5s} G={G:2d}: {mu*100:+.2f}c t={t0:.2f} p={p:.3f} CI {('[%+.2f, %+.2f]' % (ci[0]*100, ci[1]*100)) if ci else 'n/a'}")
for m in ("MOM_hl21",):
    d = Wk37.dropna(subset=["bstd_" + m]); diff = (d.brier_mkt - d["bstd_" + m]).values
    for cl in ("ev_id", "blk4"):
        mu, t0, p, ci, G = wcr_mean_ci(diff, d[cl].values, grid=np.arange(-0.025, 0.0, 0.0002))
        print(f"  Brier diff vs {m} clusters={cl} G={G}: {mu*1e4:+.0f} t={t0:.2f} p={p:.4f} CI {('[%+.0f, %+.0f]' % (ci[0]*1e4, ci[1]*1e4)) if ci else 'n/a'}")
print("  Encompassing: y-A on [1, market exp. change, MOM_hl21 exp. change]")
for tag, df in (("daily", S[S.series == "KXAAAGASD"]), ("weekly", S[S.series == "KXAAAGASW"])):
    d = df.dropna(subset=["med", "mu_MOM_hl21"])
    y = (d.y - d.A).values; Xm = np.c_[np.ones(len(d)), (d.med - d.A).values, (d.mu_MOM_hl21 - d.A).values]
    for cl in (("ev_id", "blk4") if tag == "weekly" else ("ev_id", "blk4")):
        for j, nm in ((1, "market"), (2, "MOM_hl21")):
            b0, t0, p, G = wcr_ols(y, Xm, d[cl].values, j)
            print(f"   {tag:6s} cl={cl:5s} G={G:3d} beta_{nm:8s} {b0:+.2f} t={t0:+.2f} WCR p={p:.4f}")
    r2 = 1 - ((y - Xm @ np.linalg.lstsq(Xm, y, rcond=None)[0]) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    print(f"   {tag:6s} n={len(d)} R2={r2:.2f} corr(mkt, MOM) exp. changes = {np.corrcoef(Xm[:,1], Xm[:,2])[0,1]:.2f}")

print("\n6. ORACLES POOLED h=3..7 (weekly, event bootstrap; blk4)")
for m in ("MOM_hl21_OR1", "MOM_hl21_OR2", "MOM_hl21ra_OR1", "MOM_hl21ra_OR2"):
    d = Wk37.dropna(subset=["e_" + m])
    r = boot(d, lambda z: (z.e_mkt.abs() - z["e_" + m].abs()).mean(), "ev_id"); r4 = boot(d, lambda z: (z.e_mkt.abs() - z["e_" + m].abs()).mean(), "blk4")
    rb_ = boot(d.dropna(subset=["bstd_" + m]), lambda z: (z.brier_mkt - z["bstd_" + m]).mean(), "ev_id")
    print(f"  {m:15s} n={len(d)} MAE mkt {d.e_mkt.abs().mean()*100:.2f} vs {d['e_'+m].abs().mean()*100:.2f}: {fmtc(r)} blk4 [{r4[1]*100:+.2f},{r4[2]*100:+.2f}] | Brier {fmtc(rb_,1e4,0)}")

# ------------------------------------------------ 7. monthly ladder, horizons 8..31
def pav(y):  # isotonic non-increasing (same as killtest.py)
    out = []
    for i, v in enumerate(y):
        out.append([v, 1.0, [i]])
        while len(out) > 1 and out[-2][0] < out[-1][0]:
            v2, w2, i2 = out.pop(); v1, w1, i1 = out.pop(); out.append([(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2, i1 + i2])
    r = [0.0] * len(y)
    for v, _, idx in out:
        for i in idx: r[i] = v
    return np.array(r)
C = json.load(open(D + "candles.json"))
LM = M[(M["_series"] == "KXAAAGASM") & (M["T"] >= "2026-01-01") & (M["T"] <= "2026-12-08")]
rows = []
for ev, g in LM.groupby("event_ticker"):
    T = g["T"].iloc[0]; y = AAA.get(T, np.nan)
    if np.isnan(y): continue
    g = g.assign(k=pd.to_numeric(g.floor_strike)).sort_values("k")
    for h in range(1, 32):
        sd = T - timedelta(days=h); snap = int(datetime(sd.year, sd.month, sd.day, 16, tzinfo=ET).timestamp())
        ks, mids = [], []
        for t, k in zip(g.ticker, g.k):
            cs = [c for c in (C.get(t) or []) if snap - 4 * 3600 < c[0] <= snap]
            if not cs: continue
            _, bid, ask, _, _ = cs[-1]
            if bid is None or ask is None or ask - bid > 0.10 or ask <= 0 or bid >= 1 or ask < bid: continue
            ks.append(k); mids.append((bid + ask) / 2)
        if len(ks) >= 4 and sd in AAA.index:
            ks = np.array(ks); Sv = pav(mids); med = np.nan
            if Sv[0] >= 0.5 >= Sv[-1] and (Sv < 0.5).any():
                j = int(np.argmax(Sv < 0.5))
                med = ks[j - 1] + (Sv[j - 1] - 0.5) / (Sv[j - 1] - Sv[j]) * (ks[j] - ks[j - 1]) if j > 0 and Sv[j - 1] != Sv[j] else ks[j]
            out = (y > ks).astype(float); w = np.gradient(ks)
            rows.append(dict(event=ev, T=T, s=sd, h=h, y=y, A=AAA[sd], ks=ks, out=out, w=w, med=med, brier_mkt=float(((Sv - out) ** 2 * w).sum())))
MM = pd.DataFrame(rows)
print(f"\n7. MONTHLY LADDER: {len(MM)} snapshots, {MM.event.nunique()} events; by h-bucket: " + str(pd.cut(MM.h, [0, 7, 14, 31]).value_counts().sort_index().to_dict()))
MM["mu_RW"] = MM.A
MM["mu_ASYM"] = [model_mean("ASYM", r.A, r.s, r.h) for r in MM.itertuples()]
MM["mu_MOM_hl21"] = [path_mom(f, r.s, r.h) if (f := fit_mom(r.s, hl=21)) is not None else np.nan for r in MM.itertuples()]
MM["bucket"] = pd.cut(MM.h, [0, 7, 14, 31], labels=["1-7", "8-14", "15-31"])
for m in ("RW", "ASYM", "MOM_hl21"):
    e = MM.y - MM["mu_" + m]; MM["e_" + m] = e
    sd = e.groupby(MM.h).transform("std")  # one spread per day-horizon, as in every other post hoc comparison
    MM["br_" + m] = [brier(mu, s_, r) if np.isfinite(mu) else np.nan for r, mu, s_ in zip(MM.itertuples(), MM["mu_" + m], sd)]
MM["e_mkt"] = MM.y - MM.med
for bk, d in MM.groupby("bucket", observed=True):
    line = f"  h {bk:5s} n={len(d):3d} ev={d.event.nunique():2d} | MAE mkt {d.e_mkt.abs().mean()*100:.1f}"
    for m in ("RW", "ASYM", "MOM_hl21"):
        dd = d.dropna(subset=["e_" + m, "med"])
        line += f" {m} {dd['e_'+m].abs().mean()*100:.1f}"
    line += " | Brier mkt %.0f" % (d.brier_mkt.mean() * 1e4)
    for m in ("RW", "ASYM", "MOM_hl21"):
        dd = d.dropna(subset=["br_" + m])
        r = boot(dd, lambda z: (z.brier_mkt - z["br_" + m]).mean(), "event")
        line += f" | -{m} {fmtc(r,1e4,0)}"
    print(line)

# One common sample: every forecast, the market's included, on the rows where MOM_hl21 exists (Table "Monthly ladder at longer horizons")
Mc = MM.dropna(subset=["med", "mu_MOM_hl21"]).copy()
for m in ("RW", "ASYM", "MOM_hl21"):
    for pre, sd in (("br_", Mc["e_" + m].groupby(Mc.h).transform("std")), ("brr_", np.sqrt((Mc["e_" + m] ** 2).groupby(Mc.h).transform("mean")))):
        Mc[pre + m] = [brier(mu, s_, r) for r, mu, s_ in zip(Mc.itertuples(), Mc["mu_" + m], sd)]
print("  COMMON SAMPLE (rows with a market median and a MOM_hl21 forecast)")
for bk, d in Mc.groupby("bucket", observed=True):
    line = f"  h {bk:5s} n={len(d):3d} ev={d.event.nunique():2d} | MAE mkt {d.e_mkt.abs().mean()*100:.1f}" + "".join(f" {m} {d['e_'+m].abs().mean()*100:.1f}" for m in ("RW", "ASYM", "MOM_hl21"))
    line += f" | Brier mkt {d.brier_mkt.mean()*1e4:.0f}"
    for m in ("RW", "ASYM", "MOM_hl21"):
        line += f" | -{m} {fmtc(boot(d, lambda z: (z.brier_mkt - z['br_' + m]).mean(), 'event'),1e4,0)}"
    print(line + f" | MAE -MOM_hl21 {fmtc(boot(d, lambda z: (z.e_mkt.abs() - z.e_MOM_hl21.abs()).mean(), 'event'),100,1)}"
          + f" | RMSE spreads: -MOM_hl21 {fmtc(boot(d, lambda z: (z.brier_mkt - z.brr_MOM_hl21).mean(), 'event'),1e4,0)}")

# ------------------------------------------------ 8. 13 July: each contract against its own settlement value
jul = M[M["T"] == "2026-07-13"].groupby("_series").ev.agg(["min", "max"])
print("\n8. 13 JULY settlement values by series:\n" + jul.to_string())
own = M[M["T"] == "2026-07-13"].groupby("_series").ev.median()
S2 = S.copy(); hit = S2["T"] == "2026-07-13"
for i in S2.index[hit]:
    yy = own.get(S2.at[i, "series"], S2.at[i, "y"]); r = S2.loc[i]
    S2.at[i, "y"] = yy; S2.at[i, "e_mkt"] = yy - r.med
    S2.at[i, "brier_mkt"] = float(((PK.loc[i, "S"] - (yy > r.ks).astype(float)) ** 2 * r.w).sum())
    S2.at[i, "e_MOM_hl21"] = yy - r.mu_MOM_hl21
    S2.at[i, "bstd_MOM_hl21"] = np.nan  # recomputed below
sdh = (S2.y - S2.mu_MOM_hl21).groupby([S2.series, S2.h]).transform("std")
S2.loc[hit, "bstd_MOM_hl21"] = [brier(r.mu_MOM_hl21, s_, r._replace(out=(r.y > r.ks).astype(float))) for r, s_ in zip(S2[hit].itertuples(), sdh[hit])]
print(f"  rows affected: {int(hit.sum())} ({S2[hit].series.value_counts().to_dict()})")
for tag, a_, b_ in (("weekly h3-7", S[(S.series == "KXAAAGASW") & (S.h >= 3)], S2[(S2.series == "KXAAAGASW") & (S2.h >= 3)]),
                    ("daily", S[S.series == "KXAAAGASD"], S2[S2.series == "KXAAAGASD"])):
    a_ = a_.dropna(subset=["med", "e_MOM_hl21"]); b_ = b_.dropna(subset=["med", "e_MOM_hl21"])
    print(f"  {tag}: MAE diff {(a_.e_mkt.abs()-a_.e_MOM_hl21.abs()).mean()*100:+.3f} -> {(b_.e_mkt.abs()-b_.e_MOM_hl21.abs()).mean()*100:+.3f}c; "
          f"Brier diff {(a_.brier_mkt-a_.bstd_MOM_hl21).mean()*1e4:+.2f} -> {(b_.brier_mkt-b_.bstd_MOM_hl21).mean()*1e4:+.2f}")

# ------------------------------------------------ 9. weekly Eq. (1) refit
import statsmodels.api as smx
e_w = weekly_frame()
print("\n9. WEEKLY EQ. (1), same specification (HAC 4 lags)")
for lo, hi in (("2023-06-01", "2025-12-31"), ("2026-01-01", "2026-12-31"), ("2026-03-23", "2026-12-31")):
    w = e_w[(e_w.d >= lo) & (e_w.d <= hi)].copy(); bb_, aa_ = np.polyfit(w.RB, w.R, 1)
    w["gap"] = (aa_ + bb_ * w.RB.shift(1)) - w.R.shift(1); w["dR"] = w.R.diff(); w = w.dropna()
    Z = np.c_[w.gap.clip(lower=0), w.gap.clip(upper=0)]
    f = smx.OLS(w.dR.values, Z).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
    ci = f.conf_int()
    print(f"  {lo}..{hi}: n={len(w)} b={bb_:.2f} lam+ {f.params[0]:.3f} [{ci[0,0]:.3f},{ci[0,1]:.3f}] lam- {f.params[1]:.3f} [{ci[1,0]:.3f},{ci[1,1]:.3f}] p(lam+=lam-)={f.wald_test(np.array([[1,-1]]), scalar=True).pvalue:.2f}")
S.drop(columns=["ks", "out", "w"]).to_parquet(D + "review2_panel.parquet")
