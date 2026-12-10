"""Power check for the R3 equivalence margins, run against 2026 interval WIDTHS (not point estimates).
Power = P(90% CI inside ±m | true effect 0, 2026 bootstrap sd), 4-week target-week blocks."""
import pandas as pd, numpy as np
from scipy.stats import norm
X = pd.read_parquet("data/stage2_panel.parquet"); X = X[X.series != "KXAAAGASM"].dropna(subset=["e_mkt"])
X["e_c"] = X.e_mkt * 100
wk = sorted(X.wk.unique()); o = {w: i for i, w in enumerate(wk)}; X["blk4"] = X.wk.map(lambda w: o[w] // 4)
X["e_sc"] = X.e_mkt / X.groupby(["series", "h"]).e_MOM_hl21.transform(lambda e: e.abs().mean())
rng = np.random.default_rng(2)
def ci(d, col, n=4000):
    f = lambda z: z[z.mom5 < 0][col].mean() - z[z.mom5 > 0][col].mean()
    g = {k: v for k, v in d.groupby("blk4")}; ks = list(g)
    b = np.array([f(pd.concat([g[k] for k in rng.choice(ks, len(ks))])) for _ in range(n)])
    return f(d), *np.percentile(b, [5, 95]), b.std()
for tag, d, col, m in [("pooled ¢ (rejected)", X, "e_c", 0.5), ("R3a daily ¢", X[X.series == "KXAAAGASD"], "e_c", 0.5),
                       ("weekly ¢", X[X.series == "KXAAAGASW"], "e_c", 0.5), ("R3b pooled scaled", X, "e_sc", 0.25),
                       ("weekly scaled", X[X.series == "KXAAAGASW"], "e_sc", 0.25)]:
    e, lo, hi, sd = ci(d, col); pw = max(0.0, 2 * norm.cdf((m - 1.645 * sd) / sd) - 1) if m > 1.645 * sd else 0.0
    print(f"{tag:20s} n={len(d):3d} est {e:+.3f} 90%CI [{lo:+.3f},{hi:+.3f}] half-width {1.645*sd:.3f} margin ±{m} power@0 {pw:.2f}")
