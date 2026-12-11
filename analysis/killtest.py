"""Rockets-and-feathers kill test. See PREREG.md (frozen before candle data was viewed)."""
import json, re, sys, numpy as np, pandas as pd
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from scipy.stats import norm
sys.path.insert(0, "analysis")
from rbob import front
from model import weekly_frame, fit

ET = ZoneInfo("America/New_York")
D = "data/"
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- AAA series (settlement values)
M = pd.DataFrame(json.load(open(D + "markets.json"))).drop_duplicates("ticker")  # the live and historical endpoints overlap
M = M[M["_series"].str.contains("AAAGAS") & (M.expiration_value.astype(str) != "")]
M["T"] = pd.to_datetime(M.event_ticker.str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0], format="%y%b%d")
M["ev"] = pd.to_numeric(M.expiration_value, errors="coerce")
aaa = M.dropna(subset=["ev"]).groupby("T").ev.agg(["median", "min", "max", "size"])
bad = aaa[(aaa["max"] - aaa["min"]) > 1e-9]
print(f"AAA dates {len(aaa)} ({aaa.index.min().date()}..{aaa.index.max().date()}); inconsistent dates {len(bad)}")
AAA = aaa["median"]

# ---------------------------------------------------------------- RBOB + model params
rb = front(D + "rb_statistics.parquet")
P = fit(weekly_frame())
print("pre-sample fit", {k: round(float(v), 4) for k, v in P.items()})
lam = {"ASYM": (1 - (1 - P["lam_up_w"]) ** (1 / 7), 1 - (1 - P["lam_dn_w"]) ** (1 / 7)),
       "SYM": ((1 - (1 - P["lam_sym_w"]) ** (1 / 7)),) * 2}
b = P["b"]

def rb_at(day):  # last settle on or before `day`
    x = rb.price[rb.index <= day]; return x.iloc[-1] if len(x) else np.nan
def rb_mom5(day):  # same-contract cumulative change over last 5 trading days
    return rb.chg[rb.index <= day].iloc[-5:].sum()
def anchor(day):
    obs = AAA[(AAA.index > day - timedelta(days=28)) & (AAA.index <= day)]
    return np.mean([v - b * rb_at(t - timedelta(days=1)) for t, v in obs.items()]) if len(obs) else np.nan
def model_mean(kind, A, day, h):
    a, R = anchor(day), rb_at(day); lu, ld = lam[kind]
    for _ in range(h):
        g = a + b * R - A; A = A + (lu if g > 0 else ld) * g
    return A

# ---------------------------------------------------------------- ladders at snapshots
C = json.load(open(D + "candles.json"))
L = M[M["_series"].isin(["KXAAAGASD", "KXAAAGASW"]) & (M["T"] >= "2026-01-01") & (M["T"] <= "2026-12-08")]
rows = []
def pav(y):  # isotonic non-increasing
    y = list(y); w = [1.0] * len(y); blocks = [[v, 1.0, [i]] for i, v in enumerate(y)]
    out = []
    for blk in blocks:
        out.append(blk)
        while len(out) > 1 and out[-2][0] < out[-1][0]:
            v2, w2, i2 = out.pop(); v1, w1, i1 = out.pop()
            out.append([(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2, i1 + i2])
    r = [0.0] * len(y)
    for v, _, idx in out:
        for i in idx: r[i] = v
    return np.array(r)

for (ser, ev), g in L.groupby(["_series", "event_ticker"]):
    T = g["T"].iloc[0]; y = AAA.get(T, np.nan)
    if np.isnan(y): continue
    g = g.assign(k=pd.to_numeric(g.floor_strike)).sort_values("k")
    first = pd.to_datetime(g.open_time, format="ISO8601").min().tz_convert(ET).date()
    s = max(first, (T - timedelta(days=7)).date())
    while s < T.date():
        snap = int(datetime(s.year, s.month, s.day, 16, tzinfo=ET).timestamp())
        ks, mids = [], []
        for t, k in zip(g.ticker, g.k):
            cs = [c for c in (C.get(t) or []) if snap - 4 * 3600 < c[0] <= snap]
            if not cs: continue
            _, bid, ask, _, _ = cs[-1]
            if bid is None or ask is None or ask - bid > 0.10 or ask <= 0 or bid >= 1 or ask < bid: continue
            ks.append(k); mids.append((bid + ask) / 2)
        sd = pd.Timestamp(s)
        if len(ks) >= 6 and sd in AAA.index:
            ks = np.array(ks); S = pav(mids); out = (y > ks).astype(float)
            w = np.gradient(ks) if len(ks) > 1 else np.ones(1)
            med = np.nan
            if S[0] >= 0.5 >= S[-1]:
                j = np.argmax(S < 0.5) if (S < 0.5).any() else len(S) - 1
                med = ks[j - 1] + (S[j - 1] - 0.5) / (S[j - 1] - S[j]) * (ks[j] - ks[j - 1]) if j > 0 and S[j - 1] != S[j] else ks[j]
            rows.append(dict(series=ser, event=ev, T=T, s=sd, h=(T - sd).days, y=y, A=AAA[sd], ks=ks, S=S, out=out, w=w,
                             med=med, brier_mkt=float(((S - out) ** 2 * w).sum()), mom5=rb_mom5(sd)))
        s += timedelta(days=1)
X = pd.DataFrame(rows).sort_values(["s", "h"]).reset_index(drop=True)
print(f"usable snapshots: {len(X)}  daily={sum(X.series=='KXAAAGASD')}  weekly-events={X[X.series=='KXAAAGASW'].event.nunique()}")

# ---------------------------------------------------------------- real-time model distributions
errs = {k: {} for k in ("ASYM", "SYM", "RW")}  # kind -> h -> list[(T, err)]
fallback = lambda h: P["sd_rw_w"] / np.sqrt(7) * np.sqrt(h)
for kind in ("ASYM", "SYM", "RW"):
    mus, bs = [], []
    for r in X.itertuples():
        mu = r.A if kind == "RW" else model_mean(kind, r.A, r.s, r.h)
        past = [e for T, e in errs[kind].get(r.h, []) if T <= r.s]
        sig = np.std(past) if len(past) >= 20 else fallback(r.h)
        Sm = 1 - norm.cdf((r.ks - mu) / sig)
        mus.append(mu); bs.append(float(((Sm - r.out) ** 2 * r.w).sum()))
        errs[kind].setdefault(r.h, []).append((r.T, r.y - mu))
    X["mu_" + kind] = mus; X["brier_" + kind] = bs
X["e_mkt"] = X.y - X.med
for k in ("ASYM", "SYM", "RW"): X["e_" + k] = X.y - X["mu_" + k]
X["wk"] = X["T"].dt.strftime("%G-%V")
X.drop(columns=["ks", "S", "out", "w"]).to_parquet(D + "snapshots.parquet"); X.to_pickle(D + "panel.pkl")

# ---------------------------------------------------------------- tests
def boot(df, stat, n=2000):
    wks = df.wk.unique(); g = {w: d for w, d in df.groupby("wk")}
    est = stat(df); bs = []
    for _ in range(n):
        d = pd.concat([g[w] for w in rng.choice(wks, len(wks))])
        try: bs.append(stat(d))
        except Exception: pass
    lo, hi = np.nanpercentile(bs, [2.5, 97.5]); return est, lo, hi
def t1(col):
    return lambda d: d[d.mom5 < 0][col].mean() - d[d.mom5 > 0][col].mean()
def fmt(x): return f"{x[0]*100:+.2f}¢ [{x[1]*100:+.2f}, {x[2]*100:+.2f}]"
def report(df, tag):
    d1 = df.dropna(subset=["e_mkt"])
    print(f"\n### {tag}: n={len(df)} (median-defined {len(d1)}), weeks={df.wk.nunique()}, falling={int((df.mom5<0).sum())} rising={int((df.mom5>0).sum())}")
    for c in ("e_mkt", "e_ASYM", "e_RW"):
        print(f"  T1 {c:7s} mean err falling−rising: {fmt(boot(d1, t1(c)))}   | mean err falling {d1[d1.mom5<0][c].mean()*100:+.2f}¢ rising {d1[d1.mom5>0][c].mean()*100:+.2f}¢")
    for k in ("ASYM", "SYM", "RW"):
        e = boot(df, lambda d: (d.brier_mkt - d["brier_" + k]).mean())
        print(f"  T2 Brier mkt−{k:4s}: {e[0]*1e4:+.3f} [{e[1]*1e4:+.3f}, {e[2]*1e4:+.3f}] e-4   (mkt {df.brier_mkt.mean()*1e4:.3f}, {k} {df['brier_'+k].mean()*1e4:.3f})")
    print(f"  MAE median: mkt {d1.e_mkt.abs().mean()*100:.2f}¢  ASYM {d1.e_ASYM.abs().mean()*100:.2f}¢  RW {d1.e_RW.abs().mean()*100:.2f}¢")

report(X, "PRIMARY pooled h=1..7, daily+weekly")
report(X[X.series == "KXAAAGASD"], "daily ladder only (h=1)")
report(X[X.series == "KXAAAGASW"], "weekly ladder only")
report(X[X.s <= "2026-05-31"], "rise period (snapshot ≤ 2026-05-31)")
report(X[X.s > "2026-05-31"], "decline period")
for h in sorted(X.h.unique()):
    d = X[X.h == h]
    if len(d) >= 30: report(d, f"h={h}")

# ================================================================ POST-HOC (NOT pre-registered, non-gating)
# Stronger real-time benchmark: AR(2) on daily dAAA + 3 lags of same-contract dRBOB + ECM gap,
# OLS re-estimated each snapshot on past daily AAA only (min 40 obs). Iterated h steps, future dRB = 0.
print("\n================ POST-HOC: momentum/ECM benchmark (MOM) — not pre-registered")
Ad = AAA[AAA.index >= "2026-01-01"].asfreq("D")
dA = Ad.diff()
rbd = rb.chg.reindex(pd.date_range(Ad.index.min() - timedelta(days=10), Ad.index.max(), freq="D")).fillna(0.0)
def feats(t, A_hist, dA_hist):
    g = anchor(t - timedelta(days=1)) + b * rb_at(t - timedelta(days=1)) - A_hist[t - timedelta(days=1)]
    return [1.0, dA_hist.get(t - timedelta(days=1), np.nan), dA_hist.get(t - timedelta(days=2), np.nan),
            rbd.get(t - timedelta(days=1), 0.0), rbd.get(t - timedelta(days=2), 0.0), rbd.get(t - timedelta(days=3), 0.0), g]
FE = {}
for t in dA.dropna().index:
    try: FE[t] = (feats(t, Ad, dA), dA[t])
    except Exception: pass
FE = {t: v for t, v in FE.items() if not np.isnan(v[0]).any() and not np.isnan(v[1])}
mom_mu, mom_b, errsM = [], [], {}
for r in X.itertuples():
    tr = [v for t, v in FE.items() if t <= r.s]
    if len(tr) < 40: mom_mu.append(np.nan); mom_b.append(np.nan); continue
    Xa = np.array([v[0] for v in tr]); ya = np.array([v[1] for v in tr])
    beta = np.linalg.lstsq(Xa, ya, rcond=None)[0]
    A_hist = Ad[Ad.index <= r.s].copy(); dA_hist = A_hist.diff()
    t = r.s
    for _ in range(r.h):
        t = t + timedelta(days=1)
        f = np.array(feats(t, A_hist, dA_hist)); f[3:6] = [rbd.get(t - timedelta(days=k), 0.0) if t - timedelta(days=k) <= r.s else 0.0 for k in (1, 2, 3)]
        f[6] = anchor(r.s) + b * rb_at(r.s) - A_hist[t - timedelta(days=1)]  # nothing after the snapshot
        d = float(f @ beta); A_hist[t] = A_hist[t - timedelta(days=1)] + d; dA_hist[t] = d
    mu = A_hist[t]
    past = [e for T, e in errsM.get(r.h, []) if T <= r.s]
    sig = np.std(past) if len(past) >= 20 else fallback(r.h)
    Sm = 1 - norm.cdf((r.ks - mu) / sig)
    mom_mu.append(mu); mom_b.append(float(((Sm - r.out) ** 2 * r.w).sum()))
    errsM.setdefault(r.h, []).append((r.T, r.y - mu))
X["mu_MOM"], X["brier_MOM"] = mom_mu, mom_b
X["e_MOM"] = X.y - X.mu_MOM
Y = X.dropna(subset=["brier_MOM"])
def report2(df, tag):
    d1 = df.dropna(subset=["e_mkt"])
    e = boot(df, lambda d: (d.brier_mkt - d.brier_MOM).mean())
    t = boot(d1, t1("e_MOM"))
    print(f"### {tag}: n={len(df)}  Brier mkt {df.brier_mkt.mean()*1e4:.2f} MOM {df.brier_MOM.mean()*1e4:.2f} ASYM {df.brier_ASYM.mean()*1e4:.2f} | "
          f"mkt−MOM {e[0]*1e4:+.2f} [{e[1]*1e4:+.2f}, {e[2]*1e4:+.2f}] | MAE mkt {d1.e_mkt.abs().mean()*100:.2f}¢ MOM {d1.e_MOM.abs().mean()*100:.2f}¢ | "
          f"T1 MOM {fmt(t)}  T1 mkt {fmt(boot(d1, t1('e_mkt')))}")
report2(Y, "pooled (MOM-available)")
report2(Y[Y.series == "KXAAAGASD"], "daily h=1")
report2(Y[Y.series == "KXAAAGASW"], "weekly")
for h in (1, 3, 5, 7): report2(Y[Y.h == h], f"h={h}")
# information test (encompassing) at h=1 daily and weekly pooled: y-A on (med-A) and (MOM-A)
import statsmodels.api as sm
for tag, d in (("daily h=1", Y[(Y.series == "KXAAAGASD")].dropna(subset=["med"])), ("weekly", Y[Y.series == "KXAAAGASW"].dropna(subset=["med"]))):
    Z = sm.add_constant(np.c_[d.med - d.A, d.mu_MOM - d.A]); fit_ = sm.OLS(d.y - d.A, Z).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.wk)[0]})
    print(f"encompassing {tag}: n={len(d)} coef[const, mkt, MOM]={np.round(fit_.params,3)} t={np.round(fit_.tvalues,2)} R2={fit_.rsquared:.3f}")
X.drop(columns=["ks", "S", "out", "w"]).to_parquet(D + "snapshots.parquet"); X.to_pickle(D + "panel.pkl")
