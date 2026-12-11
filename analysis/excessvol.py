"""POST-HOC: excess-volatility (martingale) test on the gas ladders, Augenblick–Rabin form, as in
Adrian, Camerer & Camerer (2026, SSRN 7705802). Per binary contract:
  movement M = Σ (p_{t+1} − p_t)²  over the sampled path, ending with the jump to the 0/1 settlement
  uncertainty reduction R = p_0(1 − p_0)        (settlement leaves no uncertainty)
Bayesian beliefs satisfy E[M] = E[R]; excess = ΣM/ΣR − 1. Inference: bootstrap over events and
4-week target blocks. Prices: bid/ask mid (spread ≤ 10¢) or last trade, sampled hourly or once a
day at 16:00 ET."""
import json, numpy as np, pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")
M = pd.DataFrame(json.load(open("data/markets.json"))).drop_duplicates("ticker")  # the live and historical endpoints overlap
M = M[M["_series"].isin(["KXAAAGASD", "KXAAAGASW", "KXAAAGASM"]) & M.result.isin(["yes", "no"])]
M["T"] = pd.to_datetime(M.event_ticker.str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0], format="%y%b%d")
M = M[(M["T"] >= "2026-01-01") & (M["T"] <= "2026-12-08")]
C = json.load(open("data/candles.json"))
rows = []
for r in M.itertuples():
    cs = C.get(r.ticker)
    if not cs: continue
    df = pd.DataFrame(cs, columns=["ts", "bid", "ask", "px", "vol"]).sort_values("ts")
    df["mid"] = np.where(df.bid.notna() & df.ask.notna() & (df.ask - df.bid <= 0.10) & (df.ask >= df.bid), (df.bid + df.ask) / 2, np.nan)
    y = 1.0 if r.result == "yes" else 0.0
    life_h = (df.ts.iloc[-1] - df.ts.iloc[0]) / 3600
    for kind in ("mid", "px"):
        s = df.set_index("ts")[kind].ffill().dropna()
        if len(s) < 2: continue
        for samp in ("hourly", "daily"):
            if samp == "daily":
                t = pd.to_datetime(s.index, unit="s", utc=True).tz_convert(ET)
                ss = pd.Series(s.values, index=t)
                days = sorted({d.date() for d in t})
                pts = [ss[ss.index <= datetime(d.year, d.month, d.day, 16, tzinfo=ET)] for d in days]
                path = [p.iloc[-1] for p in pts if len(p)]
                if not path: path = [s.iloc[0]]
            else:
                path = list(s.values)
            path = np.array(path + [y])
            p0 = path[0]
            rows.append(dict(series=r._2 if False else r[[*M.columns].index("_series") + 1], event=r.event_ticker, T=r.T, kind=kind, samp=samp,
                             Mv=float(np.sum(np.diff(path) ** 2)), R=p0 * (1 - p0), life_h=life_h, n=len(path)))
X = pd.DataFrame(rows)
X["wk"] = X["T"].dt.strftime("%G-%V"); o = {w: i for i, w in enumerate(sorted(X.wk.unique()))}; X["blk4"] = X.wk.map(lambda w: o[w] // 4)
rng = np.random.default_rng(9)
def boot(d, key, n=2000):
    f = lambda z: z.Mv.sum() / z.R.sum() - 1
    g = {k: v for k, v in d.groupby(key)}; ks = list(g)
    b = [f(pd.concat([g[k] for k in rng.choice(ks, len(ks))])) for _ in range(n)]
    return f(d), *np.percentile(b, [2.5, 97.5])
print("Excess movement ΣM/ΣR − 1 (0 = Bayesian martingale). CIs: event bootstrap | 4-week blocks")
print("Reference, Adrian–Camerer–Camerer (2026): Kalshi +23% hourly overall; 4–5x (≈ +300–400%) for markets living ≥ 90 days\n")
for kind in ("mid", "px"):
    for samp in ("hourly", "daily"):
        for ser in ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM"):
            d = X[(X.kind == kind) & (X.samp == samp) & (X.series == ser) & (X.R > 0)]
            if len(d) < 30 or d.event.nunique() < 5: continue
            e, lo, hi = boot(d, "event"); _, lo4, hi4 = boot(d, "blk4")
            print(f"  {kind:3s} {samp:6s} {ser:10s} contracts={len(d):5d} events={d.event.nunique():3d} median life {d.life_h.median():5.0f} h | "
                  f"excess {e*100:+6.1f}%  ev[{lo*100:+.1f}, {hi*100:+.1f}]  4wk[{lo4*100:+.1f}, {hi4*100:+.1f}]")
X.to_parquet("data/excessvol_panel.parquet")

# ---- tail-cutoff sensitivity (mid prices): keep contracts with p0 in [a, 1-a]  <=>  R >= a(1-a)
print("\nTail-cutoff sensitivity (mids). Kalshi's 1¢ price floor means near-impossible strikes cannot fall the last")
print("cent or two before settling at 0, which the test reads as under-movement. Excess %, event-bootstrap 95% CI.")
rows = []
for a in (0.0, 0.02, 0.05, 0.10):
    for samp in ("hourly", "daily"):
        for ser in ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM"):
            d = X[(X.kind == "mid") & (X.samp == samp) & (X.series == ser) & (X.R > 0) & (X.R >= a * (1 - a))]
            e, lo, hi = boot(d, "event")
            rows.append(dict(cutoff=a, samp=samp, series=ser, n=len(d), cell=f"{e*100:+.0f} [{lo*100:+.0f}, {hi*100:+.0f}]"))
T = pd.DataFrame(rows).pivot_table(index=["samp", "cutoff"], columns="series", values="cell", aggfunc="first")
print(T[["KXAAAGASD", "KXAAAGASW", "KXAAAGASM"]].to_string())
