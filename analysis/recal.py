"""POST-HOC: is the market's miscalibration predictable from its own past errors?
Real-time recalibration of each ladder using only snapshots whose target resolved before the snapshot,
same group (daily h=1 / weekly h1-3 / weekly h4-7 / monthly), trailing 56 days, min 15 obs.
  bias  = mean(y - median) over the window
  lam   = median(|y - median| / halfIQR)   (=1 if the 50% interval is calibrated)
  recalibrated survival S'(k) = S(c + (k - c - bias) / lam),  c = market median
Scored on the market's own strike grid (ladder Brier) vs the raw market."""
import numpy as np, pandas as pd
from datetime import timedelta
X = pd.read_pickle("data/panel.pkl")
P2 = pd.read_parquet("data/stage2_panel.parquet")[["event", "s", "h", "series"]]
grp = lambda r: "daily" if r.series == "KXAAAGASD" else ("wk1-3" if r.h <= 3 else "wk4-7")
X["grp"] = [grp(r) for r in X.itertuples()]
X["wk"] = X["T"].dt.strftime("%G-%V")
def q(ks, S, p):  # value where S(k) = 1-p, i.e. F = p
    F = 1 - S
    if not (F[0] <= p <= F[-1]) or F[-1] == F[0]: return np.nan
    return float(np.interp(p, F, ks))
X["q25"] = [q(r.ks, r.S, .25) for r in X.itertuples()]; X["q75"] = [q(r.ks, r.S, .75) for r in X.itertuples()]
X["hiqr"] = (X.q75 - X.q25) / 2
X["e"] = X.y - X.med; X["z"] = (X.e.abs() / X.hiqr).where(X.hiqr > 0)
def S_at(ks, S, x): return np.interp(x, ks, S, left=S[0], right=S[-1])
out = {v: [] for v in ("raw", "bias", "width", "both")}; pars = []
for r in X.itertuples():
    past = X[(X.grp == r.grp) & (X["T"] <= r.s) & (X["T"] > r.s - timedelta(days=56))].dropna(subset=["e", "z"])
    if len(past) >= 15 and np.isfinite(r.med):
        b, lam = past.e.mean(), float(np.clip(past.z.median(), 0.3, 3.0))
    else:
        b, lam = 0.0, 1.0
    c = r.med if np.isfinite(r.med) else float(np.interp(0.5, (1 - r.S), r.ks))
    for v, (bb, ll) in {"raw": (0, 1), "bias": (b, 1), "width": (0, lam), "both": (b, lam)}.items():
        Sp = S_at(r.ks, r.S, c + (r.ks - c - bb) / ll)
        out[v].append(float(((Sp - r.out) ** 2 * r.w).sum()))
    pars.append((b, lam, len(past) >= 15))
for v in out: X["br_" + v] = out[v]
X["bias_hat"], X["lam_hat"], X["recal_on"] = zip(*pars)
wk_order = {w: i for i, w in enumerate(sorted(X.wk.unique()))}; X["blk4"] = X.wk.map(lambda w: wk_order[w] // 4)
rng = np.random.default_rng(5)
def boot(d, f, key, n=2000):
    g = {k: v for k, v in d.groupby(key)}; ks = list(g)
    b = [f(pd.concat([g[k] for k in rng.choice(ks, len(ks))])) for _ in range(n)]; return f(d), *np.percentile(b, [2.5, 97.5])
print("Recalibration (post hoc). Brier ×1e-4, recalibrated − raw (negative = recalibration helps). Only snapshots with ≥15 past obs.")
for g_, d in [("ALL", X)] + list(X.groupby("grp")):
    d = d[d.recal_on]
    if len(d) < 20: continue
    line = f"  {g_:6s} n={len(d):3d} ev={d.event.nunique():3d} raw {d.br_raw.mean()*1e4:6.1f} | median λ̂ {d.lam_hat.median():.2f} mean biaŝ {d.bias_hat.mean()*100:+.2f}¢ |"
    for v in ("bias", "width", "both"):
        e1 = boot(d, lambda z: (z["br_" + v] - z.br_raw).mean() * 1e4, "event")
        e4 = boot(d, lambda z: (z["br_" + v] - z.br_raw).mean() * 1e4, "blk4")
        line += f" {v} {e1[0]:+.1f} ev[{e1[1]:+.1f},{e1[2]:+.1f}] 4wk[{e4[1]:+.1f},{e4[2]:+.1f}] |"
    print(line)
# coverage after 'both'
def cov50(d, v):
    c = []
    for r in d.itertuples():
        b, lam = (r.bias_hat, r.lam_hat) if v == "both" else (0, 1)
        cc = r.med if np.isfinite(r.med) else np.nan
        if not np.isfinite(cc) or not np.isfinite(r.q25): continue
        lo, hi = cc + b + (r.q25 - cc) * lam, cc + b + (r.q75 - cc) * lam
        c.append(lo <= r.y <= hi)
    return np.mean(c), len(c)
for g_, d in X[X.recal_on].groupby("grp"):
    print(f"  50% coverage {g_:6s}: raw {cov50(d,'raw')[0]:.2f}  recalibrated {cov50(d,'both')[0]:.2f}  (n={cov50(d,'raw')[1]})")
X[["series", "event", "s", "h", "grp", "br_raw", "br_bias", "br_width", "br_both", "bias_hat", "lam_hat", "recal_on"]].to_parquet("data/recal_panel.parquet")
