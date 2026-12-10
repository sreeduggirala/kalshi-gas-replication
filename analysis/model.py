"""Pre-sample asymmetric partial-adjustment model, EIA weekly regular retail vs RBOB front settle.
dR_w = lam_up * gap+ + lam_dn * gap- ,  gap = (a + b*RB_{prev trading day before survey}) - R_{w-1}
Estimated 2023-06..2025-12 only."""
import numpy as np, pandas as pd, sys
sys.path.insert(0, "analysis")
from rbob import front

def weekly_frame():
    e = pd.read_csv("data/gasregw.csv", parse_dates=["observation_date"]).rename(columns={"observation_date": "d", "GASREGW": "R"})
    rb = front("data/rb_statistics.parquet").price
    # RBOB settle on last trading day strictly before the Monday survey
    e["RB"] = [rb[rb.index < d].iloc[-1] if (rb.index < d).any() else np.nan for d in e.d]
    return e.dropna()

def fit(e, lo="2023-06-01", hi="2025-12-31"):
    w = e[(e.d >= lo) & (e.d <= hi)].copy()
    b, a = np.polyfit(w.RB, w.R, 1)  # Engle-Granger levels regression
    w["gap"] = (a + b * w.RB.shift(1)) - w.R.shift(1)
    w["dR"] = w.R.diff()
    w = w.dropna()
    up, dn = w.gap.clip(lower=0), w.gap.clip(upper=0)
    X = np.c_[up, dn]; lam = np.linalg.lstsq(X, w.dR, rcond=None)[0]
    lam_s = np.linalg.lstsq(w[["gap"]].values, w.dR, rcond=None)[0][0]
    res = w.dR - X @ lam
    return dict(a=a, b=b, lam_up_w=lam[0], lam_dn_w=lam[1], lam_sym_w=lam_s, sd_w=res.std(), sd_rw_w=w.dR.std(), n=len(w))

if __name__ == "__main__":
    e = weekly_frame(); p = fit(e); print(p)
    for k in ("lam_up_w", "lam_dn_w", "lam_sym_w"):
        print(k, "daily", 1 - (1 - p[k]) ** (1 / 7))
    # half-lives in days
    for k in ("lam_up_w", "lam_dn_w"):
        print(k, "half-life days", 7 * np.log(.5) / np.log(1 - p[k]))
