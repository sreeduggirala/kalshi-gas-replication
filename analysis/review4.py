"""Fourth review round (2026-12-11). All POST HOC.
 A. Size of moves: realized change on the market's expected change, with mean errors and mean PIT.
 B. Benchmark spreads: standard deviation against root mean squared error, every benchmark.
 C. Weekly ladders thinned to ten-cent strikes.
 D. The daily ladder as a nowcast: correlation and sign of the expected change.

Run from the repository root, after killtest.py and stage2.py: uv run --frozen python analysis/review4.py
"""
import numpy as np, pandas as pd
from scipy.stats import norm

P = pd.read_pickle("data/panel.pkl")
X = pd.read_parquet("data/stage2_panel.parquet").iloc[: len(P)].copy()  # daily and weekly rows
assert (X.event.values == P.event.values).all() and (X.s.values == P.s.values).all()
for c in ("ks", "S", "out", "w"): X[c] = P[c].values
W, Dl = X[X.series == "KXAAAGASW"], X[X.series == "KXAAAGASD"]

def boot(d, f, key, n=2000, seed=11):
    rng = np.random.default_rng(seed); g = {k: v for k, v in d.groupby(key)}; ks = list(g)
    return np.percentile([f(pd.concat([g[k] for k in rng.choice(ks, len(ks))])) for _ in range(n)], [2.5, 97.5])
def est(d, f, scale=1.0, p=2):
    e, b = boot(d, f, "ev_id"), boot(d, f, "blk4")
    return f"{f(d)*scale:+.{p}f} ev[{e[0]*scale:+.{p}f},{e[1]*scale:+.{p}f}] blk4[{b[0]*scale:+.{p}f},{b[1]*scale:+.{p}f}]"
def pit(r):  # as in stage2.py: outcomes beyond the quoted strikes take the edge value
    F = 1 - r.S; return float(np.interp(r.y, r.ks, F, left=F[0], right=F[-1]))
slope = lambda z: np.polyfit(z.med - z.A, z.y - z.A, 1)[0]

print("A. SIZE OF MOVES: y - A on med - A (slope 1 = right size on average, above 1 = market moves too small)")
X["pit"] = [pit(r) for r in X.itertuples()]
W, Dl = X[X.series == "KXAAAGASW"], X[X.series == "KXAAAGASD"]
for tag, d in (("daily", Dl), ("weekly h1-3", W[W.h <= 3]), ("weekly h4-7", W[W.h >= 4])):
    m = d.dropna(subset=["med"])
    print(f"  {tag:12s} n={len(m):3d} slope {est(m, slope)} | mean error c {est(m, lambda z: z.e_mkt.mean(), 100)} | y below median {(m.e_mkt < 0).mean():.2f}, y below A {(m.y < m.A).mean():.2f}"
          f" | mean PIT (n={len(d)}) {est(d, lambda z: z.pit.mean())}")
for tag, d in (("daily", Dl), ("weekly", W)): print(f"  forecast windows over which AAA fell, {tag}: {(d.y < d.A).mean():.2f}")
h4 = W[W.h == 4].dropna(subset=["med"])
print(f"  weekly h4: y below median in {int((h4.e_mkt < 0).sum())} of {len(h4)}")

print("\nB. BENCHMARK SPREADS: model Brier with std minus with RMSE, 1e-4")
def brier(mu, s_, r): return float(((1 - norm.cdf((r.ks - mu) / s_)) - r.out) ** 2 @ r.w)
models = ["RW", "SYM", "ASYM", "ASYMr45", "ASYMr90", "MOM_exp", "MOM_w30", "MOM_w60", "MOM_w90", "MOM_hl21", "MOM_hl45", "POOL"]
for tag, d in (("daily", Dl), ("weekly h1-7", W), ("weekly h3-7", W[W.h >= 3])):
    line = []
    for m in models:
        e = X.y - X["mu_" + m]; g = [X.series, X.h]
        sd, rm = e.groupby(g).transform("std"), np.sqrt((e ** 2).groupby(g).transform("mean"))
        q = d[d["mu_" + m].notna()]
        line.append((m, np.mean([brier(r["mu_" + m], sd[i], r) - brier(r["mu_" + m], rm[i], r) for i, r in q.iterrows()]) * 1e4))
    print(f"  {tag:12s} " + " ".join(f"{m} {v:+.1f}" for m, v in line) + f" | largest {max(abs(v) for _, v in line):.1f}")

print("\nC. THINNED WEEKLY LADDERS, one day ahead: only strikes at multiples of ten cents")
def median(ks, S):
    if len(ks) < 2 or not (S[0] >= 0.5 >= S[-1]) or not (S < 0.5).any(): return np.nan
    j = int(np.argmax(S < 0.5))
    return ks[j - 1] + (S[j - 1] - 0.5) / (S[j - 1] - S[j]) * (ks[j] - ks[j - 1]) if j > 0 else ks[j]
h1 = W[W.h == 1].dropna(subset=["med"]).copy()
h1["thin"] = [median(r.ks[np.round(r.ks * 100).astype(int) % 10 == 0], r.S[np.round(r.ks * 100).astype(int) % 10 == 0]) for r in h1.itertuples()]
t = h1.dropna(subset=["thin"])
print(f"  median still defined in {len(t)} of {len(h1)}: MAE {t.e_mkt.abs().mean()*100:.2f}c on the full grid, {(t.y - t.thin).abs().mean()*100:.2f}c thinned")

print("\nD. DAILY LADDER AS A NOWCAST")
m = Dl.dropna(subset=["med"]); u, v = m.med - m.A, m.y - m.A
print(f"  n={len(m)} correlation {np.corrcoef(u, v)[0, 1]:.2f} | same sign {(np.sign(u) == np.sign(v)).mean():.2f} of all, {(np.sign(u) == np.sign(v))[v != 0].mean():.2f} where AAA moved")
