"""Post hoc robustness requested in review (2026-12-09). NOT pre-specified.
 A. Scheduled state tax changes / blend switches: (i) drop forecasts whose window touches a scheduled date,
    (ii) give MOM_hl21 the realized tax calendar (adds expected national-average effect; favours the model).
 B. Restrict to snapshots on/after the first daily-ladder snapshot (complete daily AAA series).
 C. Was there rockets-and-feathers asymmetry in 2026? Daily asymmetric ECM on 2026 AAA vs RBOB.
Run from repository root:  uv run python analysis/robust_sched.py
"""
import numpy as np, pandas as pd, statsmodels.api as sm
from datetime import timedelta
from scipy.stats import norm
src = open("analysis/killtest.py").read().split("# ---------------------------------------------------------------- ladders")[0]
exec(src)  # AAA, rb, rb_at, anchor, D, b ...

X = pd.read_parquet(D + "stage2_panel.parquet")
P = pd.read_pickle(D + "panel.pkl")
assert (P.event.values == X.event.values[: len(P)]).all() and (P.s.values == X.s.values[: len(P)]).all()
X = X.iloc[: len(P)].copy()  # daily + weekly (monthly rows lack strike arrays here; not needed)
for c in ("ks", "out", "w"): X[c] = P[c].values

# ---------------------------------------------------------------- A. calendar
# State shares: EIA SEDS 2024 motor gasoline consumption (MGTCP) / U.S. total.
SH = dict(GA=0.0357, IN=0.0217, KY=0.0159, NC=0.0375, OH=0.0345, UT=0.0095)
# (date the change takes effect, state, change in state tax $/gal; negative = cut)
TAX = [("2026-03-20", "GA", -0.333),   # HB 1199 (Bradt & Taylor 2026)
       ("2026-04-08", "IN", -0.187),   # gasoline use tax suspended (EO 26-09; B&T avg posted GUT)
       ("2026-05-06", "IN", -0.360),   # excise added (EO 26-11)
       ("2026-05-11", "KY", -0.100),   # EO 2026-235
       ("2026-06-03", "GA", +0.333),   # excise reinstated (B&T)
       ("2026-06-11", "KY", +0.100),   # cut ends (extended to Jun 30 in some counties)
       ("2026-07-01", "UT", -0.056),   # HB 575, 15% cut to 31.9c
       ("2026-09-29", "GA", -0.333),   # second suspension (EO 09.28.26.01; secondary sources)
       ("2026-10-04", "OH", -0.385),   # HB 519
       ("2026-10-10", "NC", -0.410),   # SL 2026-62 (HB 3)
       ("2026-12-01", "NC", +0.410),   # suspension ends Nov 30
       ("2026-12-05", "IN", +0.625)]   # both taxes resume (37c excise + 25.5c GUT)
OTHER = ["2026-05-01", "2026-06-01", "2026-09-15",  # summer/winter RVP transition dates
         "2026-07-01"]                                # July 1 indexed rate changes (many states)
TAX = [(pd.Timestamp(d), s, x) for d, s, x in TAX]
DATES = sorted({d for d, _, _ in TAX} | {pd.Timestamp(d) for d in OTHER})

def adj(s, T, rho):
    return sum(SH[st] * dx * rho for d, st, dx in TAX if s < d <= T)
def touched(s, T, pad=3):
    return any(s - timedelta(days=pad) < d <= T + timedelta(days=pad) for d in DATES)

X["touch"] = [touched(r.s, r.T) for r in X.itertuples()]
sd_hl = (X.y - X.mu_MOM_hl21).groupby([X.series, X.h]).transform("std")
def brier(mu, s_, r): return float(((1 - norm.cdf((r.ks - mu) / s_)) - r.out) ** 2 @ r.w)
for rho in (0.64, 1.0):
    k = f"MOMsched{int(rho*100)}"
    X["mu_" + k] = X.mu_MOM_hl21 + [adj(r.s, r.T, rho) for r in X.itertuples()]
    e = X.y - X["mu_" + k]; sd = e.groupby([X.series, X.h]).transform("std")
    X["e_" + k] = e
    X["br_" + k] = [brier(m, s_, r) if np.isfinite(m) else np.nan for r, m, s_ in zip(X.itertuples(), X["mu_" + k], sd)]

def boot(df, stat, key="blk4", n=2000, seed=11):
    rng = np.random.default_rng(seed); ks_ = df[key].unique(); g = {k: d for k, d in df.groupby(key)}
    bs = [stat(pd.concat([g[k] for k in rng.choice(ks_, len(ks_))])) for _ in range(n)]
    return stat(df), *np.nanpercentile(bs, [2.5, 97.5])
def line(df, m, tag):
    d = df.dropna(subset=["med", "br_" + m, "e_" + m])
    if len(d) < 10: print(f"  {tag:46s} {m:12s} n={len(d)} (too few)"); return
    mae = boot(d, lambda z: (z.e_mkt.abs() - z["e_" + m].abs()).mean(), "ev_id")
    br = boot(d, lambda z: (z.brier_mkt - z["br_" + m]).mean(), "ev_id")
    br4 = boot(d, lambda z: (z.brier_mkt - z["br_" + m]).mean(), "blk4")
    print(f"  {tag:46s} {m:12s} n={len(d):3d} ev={d.ev_id.nunique():3d} | MAE mkt {d.e_mkt.abs().mean()*100:.2f} vs {d['e_'+m].abs().mean()*100:.2f}"
          f"  diff {mae[0]*100:+.2f} [{mae[1]*100:+.2f},{mae[2]*100:+.2f}] | Brier diff {br[0]*1e4:+.0f} ev[{br[1]*1e4:+.0f},{br[2]*1e4:+.0f}] blk4[{br4[1]*1e4:+.0f},{br4[2]*1e4:+.0f}]")

W = X[X.series == "KXAAAGASW"]; Dd = X[X.series == "KXAAAGASD"]
print("A. SCHEDULED CHANGES  (touch = a tax/blend/July-1 date within (s-3, T+3])")
print(f"   share touched: weekly h3-7 {W[W.h>=3].touch.mean():.2f}, daily {Dd.touch.mean():.2f}")
mx = X.assign(a64=[adj(r.s, r.T, 0.64) for r in X.itertuples()])
print(f"   |schedule adj| at rho=.64, weekly h3-7: mean {mx[(mx.series=='KXAAAGASW')&(mx.h>=3)].a64.abs().mean()*100:.2f}c, max {mx.a64.abs().max()*100:.2f}c; nonzero share {(mx.a64!=0).mean():.2f}")
for tag, df in (("weekly h3-7, all", W[W.h >= 3]), ("weekly h3-7, untouched", W[(W.h >= 3) & ~W.touch]),
                ("daily, all", Dd), ("daily, untouched", Dd[~Dd.touch])):
    for m in ("MOM_hl21", "MOMsched64", "MOMsched100"):
        line(df, m, tag)
# oracle on untouched
for tag, df in (("weekly h3-7, all", W[W.h >= 3]), ("weekly h3-7, untouched", W[(W.h >= 3) & ~W.touch])):
    or1 = [c[2:] for c in X.columns if c.startswith("e_") and c.endswith("_OR1") and not c.startswith("e_RW")]
    d = df.dropna(subset=["med"])
    bo = min(or1, key=lambda m: d["e_" + m].abs().mean() if d["e_" + m].notna().sum() else np.inf)
    line(df, bo, tag + " vs best OR1")
# T1 analogue on untouched (direction-dependence), pooled daily+weekly h1-7
def t1(df, col):
    f = lambda z: z.loc[z.mom5 < 0, col].mean() - z.loc[z.mom5 > 0, col].mean()
    return boot(df.dropna(subset=[col]), f, "wk")
U = X[~X.touch]
for col in ("e_mkt", "e_ASYM", "e_RW"):
    e, lo, hi = t1(U, col); print(f"  T1 untouched {col:7s}: {e*100:+.2f} [{lo*100:+.2f},{hi*100:+.2f}]  n={U[col].notna().sum()}")

# ---------------------------------------------------------------- B. complete daily AAA
s0 = Dd.s.min()
print(f"\nB. SNAPSHOTS ON/AFTER {s0.date()} (first daily-ladder snapshot)")
L = X[X.s >= s0]; WL = L[L.series == "KXAAAGASW"]
for tag, df in (("weekly h1-7", WL), ("weekly h3-7", WL[WL.h >= 3]), ("daily", L[L.series == "KXAAAGASD"])):
    for m in ("ASYM", "RW", "MOM_hl21"):
        line(df, m, tag)
for col in ("e_mkt", "e_ASYM", "e_RW"):
    e, lo, hi = t1(L, col); print(f"  T1 late {col:7s}: {e*100:+.2f} [{lo*100:+.2f},{hi*100:+.2f}]")
dropped = X[X.s < s0]
print(f"  dropped {len(dropped)} snapshots ({dropped.series.value_counts().to_dict()})")

# ---------------------------------------------------------------- C. 2026 asymmetry
print("\nC. ROCKETS AND FEATHERS IN 2026 (daily AAA vs RBOB, complete daily series)")
Ad = AAA[AAA.index >= s0 - timedelta(days=1)].asfreq("D").dropna()
idx = Ad.index[1:]
R1 = np.array([rb_at(t - timedelta(days=1)) for t in idx])
A1 = Ad.shift(1).loc[idx].values
bb, aa = np.polyfit(R1, A1, 1)
g = aa + bb * R1 - A1
dA = Ad.diff().loc[idx].values
dR = np.array([rb_at(t - timedelta(days=1)) - rb_at(t - timedelta(days=2)) for t in idx])
dAl = Ad.diff().shift(1).loc[idx].values
Z = pd.DataFrame(dict(gp=np.maximum(g, 0), gn=np.minimum(g, 0), dAl=dAl,
                      dRp=np.maximum(dR, 0), dRn=np.minimum(dR, 0))).dropna()
yv = pd.Series(dA, index=range(len(dA))).loc[Z.index]
f = sm.OLS(yv, sm.add_constant(Z)).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
print(f"  long run A = {aa:.3f} + {bb:.3f} R   (n={len(Z)}, {idx.min().date()}..{idx.max().date()})")
print(f.summary().tables[1])
print("  Wald lambda+ = lambda-:", f.wald_test("gp = gn", scalar=True))
print("  Wald dR+ = dR-       :", f.wald_test("dRp = dRn", scalar=True))
for nm in ("gp", "gn"):
    lam = f.params[nm]; print(f"  {nm}: daily speed {lam:.4f}  half-life {np.log(0.5)/np.log(1-lam):.1f} d" if 0 < lam < 1 else f"  {nm}: {lam:.4f}")
# weekly EIA, 2026 only, same spec as the pre-sample fit
wf = pd.read_csv(D + "gasregw.csv")
print("  (pre-sample weekly fit: lambda+ 0.240, lambda- 0.225 per week)")
