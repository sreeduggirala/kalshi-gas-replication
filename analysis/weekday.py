"""POST-HOC robustness: daily ladder (h = 1 always) by TARGET weekday, market vs MOM_hl21.
Breaks the weekly ladder's horizon/weekday confound from the other side. Reads stage2_panel.parquet."""
import numpy as np, pandas as pd
X = pd.read_parquet("data/stage2_panel.parquet")
d = X[X.series == "KXAAAGASD"].copy(); d["dow"] = d["T"].dt.day_name().str[:3]
rng = np.random.default_rng(1)
def boot(z, f, n=2000):
    g = {k: v for k, v in z.groupby("ev_id")}; ks = list(g)
    return np.percentile([f(pd.concat([g[k] for k in rng.choice(ks, len(ks))])) for _ in range(n)], [2.5, 97.5])
rows = []
for dow, z in d.groupby("dow"):
    zz = z.dropna(subset=["e_MOM_hl21", "e_mkt"])
    lo, hi = boot(zz, lambda q: (q.e_mkt.abs() - q.e_MOM_hl21.abs()).mean() * 100)
    rows.append(dict(target_dow=dow, n=len(z), mkt=z.e_mkt.abs().mean() * 100, RW=z.e_RW.abs().mean() * 100,
                     MOM_hl21=zz.e_MOM_hl21.abs().mean() * 100, ratio=zz.e_mkt.abs().mean() / zz.e_MOM_hl21.abs().mean(),
                     diff=f"{(zz.e_mkt.abs() - zz.e_MOM_hl21.abs()).mean() * 100:+.2f} [{lo:+.2f},{hi:+.2f}]",
                     mean_abs_move=(z.y - z.A).abs().mean() * 100))
R = pd.DataFrame(rows).set_index("target_dow").loc[["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]]
print("Daily ladder (h=1) by target weekday, MAE ¢; diff = market − MOM_hl21 (event bootstrap 95% CI)")
print(R.round(2).to_string())
