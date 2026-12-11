"""Third review round (2026-12-10). All POST HOC.
 A. Snapshot rule: time of day, spread cap, minimum strikes, quote staleness.
 B. Spring (through 31 May) against later months, and the seven-day horizon alone.
 C. Equal-weighted pool of the ten real-time models.

Run from the repository root: uv run --frozen python analysis/review3.py
"""
import contextlib, io, json
import numpy as np, pandas as pd
from datetime import datetime, timedelta
from scipy.stats import norm

src = open("analysis/stage2.py").read().split("# ------------------------------------------------ monthly ladder snapshots")[0]
with contextlib.redirect_stdout(io.StringIO()):
    # killtest header: M, AAA, rb, rb_at, anchor, lam, b, ET, D ...
    # plus Ad, rbd, mom_feats, TR*, fit_mom, asym_roll
    exec(src)
C = json.load(open(D + "candles.json"))
L = M[M["_series"].isin(["KXAAAGASD", "KXAAAGASW"]) & (M["T"] >= "2026-01-01") & (M["T"] <= "2026-12-08")]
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
SPECS = {"MOM_exp": {}, "MOM_w30": dict(window=30), "MOM_w60": dict(window=60), "MOM_w90": dict(window=90),
         "MOM_hl21": dict(hl=21), "MOM_hl45": dict(hl=45)}

# ------------------------------------------------ benchmark means
_fit, _mu, _anc, _rb = {}, {}, {}, {}
def rbc(day):
    if day not in _rb: _rb[day] = rb_at(day)
    return _rb[day]
def anc_at(day):
    if day not in _anc: _anc[day] = anchor(day)
    return _anc[day]
def mom_mean(spec, s, h, last):
    """Iterate MOM forward h days. `last` = date of the latest RBOB settle the forecaster has seen."""
    key = (spec, s, h, last)
    if key in _mu: return _mu[key]
    if (spec, s) not in _fit: _fit[(spec, s)] = fit_mom(s, **SPECS[spec])
    beta = _fit[(spec, s)]
    if beta is None: _mu[key] = np.nan; return np.nan
    A1 = Ad[s]; d1 = Ad[s] - Ad.get(s - timedelta(days=1), np.nan)
    d2 = Ad.get(s - timedelta(days=1), np.nan) - Ad.get(s - timedelta(days=2), np.nan)
    anc = anc_at(s); t = s
    for _ in range(h):
        t = t + timedelta(days=1)
        R = rbc(min(t - timedelta(days=1), last))
        lag = [rbd.get(t - timedelta(days=k), 0.0) if t - timedelta(days=k) <= last else 0.0 for k in (1, 2, 3)]
        step = float(np.array([1.0, d1, d2, *lag, anc + b * R - A1]) @ beta)
        A1, d2, d1 = A1 + step, d1, step
    _mu[key] = A1
    return A1
def asym_mean(A, s, h, last):
    a, R = anc_at(s), rbc(last); lu, ld = lam["ASYM"]
    for _ in range(h):
        g = a + b * R - A; A = A + (lu if g > 0 else ld) * g
    return A

# ------------------------------------------------ ladders under an arbitrary snapshot rule
def ladders(hour=16, cap=0.10, nmin=6, stale=4):
    rows = []
    for (ser, ev), g in L.groupby(["_series", "event_ticker"]):
        T = g["T"].iloc[0]; y = AAA.get(T, np.nan)
        if np.isnan(y): continue
        g = g.assign(k=pd.to_numeric(g.floor_strike)).sort_values("k")
        first = pd.to_datetime(g.open_time, format="ISO8601").min().tz_convert(ET).date()
        s = max(first, (T - timedelta(days=7)).date())
        while s < T.date():
            snap = int(datetime(s.year, s.month, s.day, hour, tzinfo=ET).timestamp()); ks, mids = [], []
            for t, k in zip(g.ticker, g.k):
                cs = [c for c in (C.get(t) or []) if snap - stale * 3600 < c[0] <= snap]
                if not cs: continue
                _, bid, ask, _, _ = cs[-1]
                if bid is None or ask is None or ask - bid > cap or ask <= 0 or bid >= 1 or ask < bid: continue
                ks.append(k); mids.append((bid + ask) / 2)
            sd = pd.Timestamp(s)
            if len(ks) >= nmin and sd in AAA.index:
                ka = np.array(ks); Sv = pav(mids); out = (y > ka).astype(float); w = np.gradient(ka); med = np.nan
                if Sv[0] >= 0.5 >= Sv[-1]:
                    j = int(np.argmax(Sv < 0.5)) if (Sv < 0.5).any() else len(Sv) - 1
                    med = ka[j - 1] + (Sv[j - 1] - 0.5) / (Sv[j - 1] - Sv[j]) * (ka[j] - ka[j - 1]) if j > 0 and Sv[j - 1] != Sv[j] else ka[j]
                rows.append(dict(series=ser, event=ev, T=T, s=sd, h=(T - sd).days, y=y, A=AAA[sd], med=med, ks=ka, out=out, w=w,
                                 brier_mkt=float(((Sv - out) ** 2 * w).sum())))
            s += timedelta(days=1)
    F = pd.DataFrame(rows).sort_values(["s", "h"]).reset_index(drop=True)
    # RBOB settles at 14:30 ET: an earlier snapshot sees only the previous day's settlement
    last = lambda s: s if hour >= 15 else s - timedelta(days=1)
    F["mu_MOM"] = [mom_mean("MOM_hl21", r.s, r.h, last(r.s)) for r in F.itertuples()]
    F["mu_ASYM"] = [asym_mean(r.A, r.s, r.h, last(r.s)) for r in F.itertuples()]
    for m in ("MOM", "ASYM"): score(F, m)
    wk = {w: i for i, w in enumerate(sorted(F["T"].dt.strftime("%G-%V").unique()))}
    F["blk4"] = F["T"].dt.strftime("%G-%V").map(wk) // 4
    F["a_mkt"] = (F.y - F.med).abs()
    return F
def score(F, m):
    e = F.y - F["mu_" + m]; sd = e.groupby([F.series, F.h]).transform("std"); F["a_" + m] = e.abs()
    F["br_" + m] = [float(((1 - norm.cdf((r.ks - mu) / q)) - r.out) ** 2 @ r.w) if np.isfinite(mu) and np.isfinite(q) and q > 0 else np.nan
                    for r, mu, q in zip(F.itertuples(), F["mu_" + m], sd)]

def boot(v, key, n=4000, seed=11):
    """Cluster bootstrap of a mean."""
    rng_ = np.random.default_rng(seed); codes, G = pd.factorize(key); G = len(G)
    S0, N0 = np.bincount(codes, weights=v, minlength=G), np.bincount(codes, minlength=G)
    ix = rng_.integers(0, G, (n, G)); bs = S0[ix].sum(1) / N0[ix].sum(1)
    return v.mean(), *np.percentile(bs, [2.5, 97.5])
def ci(d, a, b_, scale, f, key="event"):
    e, lo, hi = boot((d[a] - d[b_]).values, d[key].values); return f"{f.format(e*scale)} [{f.format(lo*scale)},{f.format(hi*scale)}]"
def compare(d, m, label, blk=False):
    d = d.dropna(subset=["med", "a_" + m, "br_" + m])
    if d.event.nunique() < 3: print(f"  {label}: too few events"); return
    x = f"  {label:40s} vs {m:9s} n={len(d):3d} ev={d.event.nunique():3d} | MAE {d.a_mkt.mean()*100:.2f} vs {d['a_'+m].mean()*100:.2f}, {ci(d,'a_mkt','a_'+m,100,'{:+.2f}')}"
    if blk: x += " blk4 " + ci(d, "a_mkt", "a_" + m, 100, "{:+.2f}", "blk4").split(" ", 1)[1]
    print(x + f" | Brier {d.brier_mkt.mean()*1e4:.0f} vs {d['br_'+m].mean()*1e4:.0f}, {ci(d,'brier_mkt','br_'+m,1e4,'{:+.0f}')}", flush=True)

wk37 = lambda F: F[(F.series == "KXAAAGASW") & (F.h >= 3)]
daily = lambda F: F[F.series == "KXAAAGASD"]

# ------------------------------------------------ self-check against the stage-2 panel
F0 = ladders()
PUB = pd.read_parquet(D + "stage2_panel.parquet"); PUB = PUB[PUB.series != "KXAAAGASM"]
chk = F0.merge(PUB[["event", "s", "med", "brier_mkt", "mu_MOM_hl21", "mu_ASYM", "mu_POOL"]], on=["event", "s"], suffixes=("", "_pub"), validate="1:1")
assert len(chk) == len(F0) == len(PUB)
gaps = {"median": (chk.med - chk.med_pub), "Brier": (chk.brier_mkt - chk.brier_mkt_pub),
        "ASYM": (chk.mu_ASYM - chk.mu_ASYM_pub), "MOM": (chk.mu_MOM - chk.mu_MOM_hl21)}
print("0. SELF-CHECK, largest gap from the stage-2 panel:", {k: float(f"{v.abs().max():.1e}") for k, v in gaps.items()})
assert all(v.abs().max() < 1e-9 for v in gaps.values())

print("\nA. SNAPSHOT RULE (event bootstrap; cents, 1e-4)")
for lab, kw in [("baseline 16:00, 10c, 6 strikes, 4h", {}), ("12:00 (RBOB through previous day)", dict(hour=12)), ("20:00", dict(hour=20)),
                ("spread cap 5c", dict(cap=0.05)), ("spread cap 20c", dict(cap=0.20)), ("min 4 strikes", dict(nmin=4)), ("min 10 strikes", dict(nmin=10)),
                ("quotes at most 1h old", dict(stale=1)), ("quotes up to 8h old", dict(stale=8))]:
    F = F0 if not kw else ladders(**kw)
    for tag, sub in (("weekly h3-7", wk37(F)), ("daily", daily(F))):
        for m in ("MOM", "ASYM"): compare(sub, m, f"{lab} / {tag}")

print("\nB. SPRING AGAINST LATER MONTHS (split by snapshot date)")
cut = pd.Timestamp("2026-05-31")
for tag, sub in (("weekly h3-7", wk37(F0)), ("weekly h7", F0[(F0.series == "KXAAAGASW") & (F0.h == 7)]), ("weekly h1-2", F0[(F0.series == "KXAAAGASW") & (F0.h <= 2)]), ("daily", daily(F0))):
    for p, q in (("all", sub), ("through 31 May", sub[sub.s <= cut]), ("from 1 June", sub[sub.s > cut])):
        for m in ("ASYM", "MOM"): compare(q, m, f"{tag} / {p}", blk=True)
print("  Seven-day horizon, weeks the market was closer, targets through 12 October:")
q = F0[(F0.series == "KXAAAGASW") & (F0.h == 7) & (F0["T"] <= "2026-10-12")].dropna(subset=["med"])
for p, z in (("all", q), ("targets through 31 May", q[q["T"] <= cut]), ("later targets", q[q["T"] > cut])):
    print(f"    {p}: ASYM {int((z.a_mkt < z.a_ASYM).sum())} of {len(z)}; MOM {int((z.dropna(subset=['a_MOM']).a_mkt < z.dropna(subset=['a_MOM']).a_MOM).sum())} of {z.a_MOM.notna().sum()}")

print("\nC. EQUAL-WEIGHTED POOL of the ten real-time models (from stage2.py)")
F0["mu_POOL"] = chk.mu_POOL.values; score(F0, "POOL")
for tag, sub in (("weekly h3-7", wk37(F0)), ("daily", daily(F0))):
    q = sub.dropna(subset=["med", "mu_POOL"])
    for m in ("POOL", "MOM"): compare(q, m, tag, blk=True)
    print(f"    POOL minus MOM: MAE {ci(q,'a_POOL','a_MOM',100,'{:+.2f}')} | Brier {ci(q,'br_POOL','br_MOM',1e4,'{:+.0f}')}")
