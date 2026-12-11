"""Build every figure (figs/*.pdf) and numeric table (tables/*.tex) for the paper from the analysis panels.
Run from repository root:  uv run --with matplotlib --with seaborn python paper/make_exhibits.py"""
import json, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
sys.path.insert(0, "analysis")
from rbob import front

OUT = "paper/"; D = "data/"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID, SHADE = "#191919", "#666666", "#e6e6e6", "#efefef"
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6, "axes.axisbelow": True, "lines.linewidth": 1.6, "legend.frameon": False, "figure.dpi": 150,
                     "pdf.fonttype": 42, "text.color": INK})
W = 6.5
rng = np.random.default_rng(42)

def boot_ci(d, f, key="ev_id", n=2000, seed=42):
    """Fresh seeded RNG per call: the same statistic on the same data always gives the same interval."""
    r_ = np.random.default_rng(seed); g = {k: v for k, v in d.groupby(key)}; ks = list(g)
    b = [f(pd.concat([g[k] for k in r_.choice(ks, len(ks))])) for _ in range(n)]
    return f(d), *np.percentile(b, [2.5, 97.5])
def save(fig, name):
    fig.savefig(OUT + "figs/" + name + ".pdf", bbox_inches="tight"); plt.close(fig)
def label_end(ax, x, y, text, color, dy=0):
    ax.annotate(text, (x, y), xytext=(4, dy), textcoords="offset points", va="center", fontsize=8, color=INK)

# ------------------------------------------------------------------ data
Mk = pd.DataFrame(json.load(open(D + "markets.json"))).drop_duplicates("ticker")  # the live and historical endpoints overlap
Mk["T"] = pd.to_datetime(Mk.event_ticker.str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0], format="%y%b%d")
Mk["ev"] = pd.to_numeric(Mk.expiration_value, errors="coerce")
AAA = Mk[Mk["_series"].str.contains("AAAGAS")].dropna(subset=["ev"]).groupby("T").ev.median()
rb = front(D + "rb_statistics.parquet")
X = pd.read_parquet(D + "stage2_panel.parquet")
P = pd.read_pickle(D + "panel.pkl")
EV = pd.read_parquet(D + "excessvol_panel.parquet")

# ------------------------------------------------------------------ Figure 1: AAA and RBOB, 2026
a26 = AAA["2026-01-01":"2026-12-08"]; r26 = rb.loc["2026-01-01":"2026-12-08"]
mom5 = r26.chg.rolling(5).sum()
fig, axs = plt.subplots(2, 1, figsize=(W, 4.2), sharex=True, gridspec_kw={"height_ratios": [1.2, 1]})
for ax in axs:
    fall = (mom5 < 0).reindex(pd.date_range("2026-01-01", "2026-12-08"), method="ffill").fillna(False)
    starts = fall.index[(fall & ~fall.shift(1, fill_value=False))]; ends = fall.index[(fall & ~fall.shift(-1, fill_value=False))]
    for s0, e0 in zip(starts, ends): ax.axvspan(s0, e0 + pd.Timedelta(days=1), color=SHADE, lw=0, zorder=0)
dense = a26[a26.index >= "2026-03-27"]; sparse = a26[a26.index < "2026-03-27"]
axs[0].plot(dense.index, dense.values, color=BLUE)
axs[0].plot(sparse.index, sparse.values, "o", color=BLUE, ms=3)
axs[0].set_ylabel("AAA national average\n(\\$/gal)")
axs[0].annotate("daily settlements begin", (pd.Timestamp("2026-03-27"), dense.iloc[0]), xytext=(-70, 18), textcoords="offset points",
                fontsize=8, color=INK2, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
axs[1].plot(r26.index, r26.price, color=ORANGE)
axs[1].set_ylabel("RBOB front-month\nsettlement (\\$/gal)")
import matplotlib.dates as mdates
axs[1].xaxis.set_major_locator(mdates.MonthLocator()); axs[1].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
fig.align_ylabels(axs); save(fig, "fig1_aaa_rbob")

# ------------------------------------------------------------------ Figure 2: example ladder -> distribution
W_ = P[(P.series == "KXAAAGASW") & (P.h == 4)].copy(); W_["nk"] = W_.ks.apply(len)
ex = W_.sort_values("nk").iloc[-1] if len(W_) else P.iloc[0]
ex = W_[W_.nk >= 18].iloc[len(W_[W_.nk >= 18]) // 2]
ks, S = np.array(ex.ks), np.array(ex.S)
fig, axs = plt.subplots(1, 2, figsize=(W, 2.6))
axs[0].plot(ks, S, "o", color=BLUE, ms=4, label="mid price")
axs[0].step(ks, S, where="mid", color=BLUE, lw=1.0, alpha=0.6)
axs[0].axhline(0.5, color=INK2, lw=0.7, ls=":")
axs[0].axvline(ex.med, color=INK2, lw=0.9, ls="--"); axs[0].axvline(ex.y, color=ORANGE, lw=1.4)
axs[0].set_xlabel("Strike (\\$/gal)"); axs[0].set_ylabel("Price of “above strike” (\\$)")
axs[0].text(ex.med, 1.02, " median", color=INK2, fontsize=8, transform=axs[0].get_xaxis_transform())
axs[0].text(ex.y, 0.35, "settled ", color=INK, fontsize=8, ha="right", transform=axs[0].get_xaxis_transform())
pmf = -np.diff(np.r_[1.0, S, 0.0]); edges = np.r_[ks[0] - (ks[1] - ks[0]), ks, ks[-1] + (ks[-1] - ks[-2])]
mids_ = (edges[:-1] + edges[1:]) / 2; widths = np.diff(edges)
axs[1].bar(mids_, pmf, width=widths * 0.85, color=BLUE, edgecolor="white", linewidth=0.5)
axs[1].axvline(ex.y, color=ORANGE, lw=1.4)
axs[1].set_xlabel("AAA price on target date (\\$/gal)"); axs[1].set_ylabel("Implied probability")
# (no in-figure title; details live in the LaTeX caption)
fig.tight_layout(); save(fig, "fig2_ladder_example")
EXAMPLE = dict(event=ex.event, s=f"{ex.s:%d %B %Y}", T=f"{ex['T']:%d %B %Y}", n=len(ks), med=ex.med, y=ex.y, A=ex.A)

# ------------------------------------------------------------------ Figure 3: fan chart, weekly ladder h = 4
def q(ks, S, p):
    F = 1 - np.asarray(S); ks = np.asarray(ks)
    return float(np.interp(p, F, ks)) if F[0] <= p <= F[-1] and F[-1] > F[0] else np.nan
F3 = P[(P.series == "KXAAAGASW") & (P.h == 4)].copy().sort_values("T")
F3["q25"] = [q(a, b, .25) for a, b in zip(F3.ks, F3.S)]; F3["q75"] = [q(a, b, .75) for a, b in zip(F3.ks, F3.S)]
F3["q10"] = [q(a, b, .10) for a, b in zip(F3.ks, F3.S)]; F3["q90"] = [q(a, b, .90) for a, b in zip(F3.ks, F3.S)]
fig, ax = plt.subplots(figsize=(W, 2.9))
c = lambda v: (v - F3.med) * 100
ax.vlines(F3["T"], c(F3.q10), c(F3.q90), color="#b6d5f8", lw=3.2, label="80% interval")
ax.vlines(F3["T"], c(F3.q25), c(F3.q75), color="#519ced", lw=3.2, label="50% interval")
ax.axhline(0, color=BLUE, lw=1.0, label="market median")
ax.plot(F3["T"], c(F3.y), "o", color=ORANGE, ms=4, label="settled AAA")
ax.set_ylabel("Cents relative to market median")
ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax.legend(ncol=4, fontsize=7.5, loc="upper left", bbox_to_anchor=(0, 1.13), handlelength=1.2, columnspacing=1.0)
save(fig, "fig3_fan_weekly_h4")

# ------------------------------------------------------------------ Figure 4: horizon profile + weekday panel
Wk = X[X.series == "KXAAAGASW"].dropna(subset=["med", "e_MOM_hl21", "e_ASYM", "e_RW"])  # common sample
series4 = [("mkt", "Market", BLUE, "o", "-"), ("MOM_hl21", "Momentum, 21-day weights", ORANGE, "s", "-"),
           ("ASYM", "Asymmetric pass-through", AQUA, "^", "-"), ("RW", "No change", INK2, "D", "--")]
fig, axs = plt.subplots(1, 2, figsize=(W, 2.9), gridspec_kw={"width_ratios": [1.25, 1]})
hz = range(1, 8); H4 = {}
for col, lab, c, mk, ls in series4:
    m, lo, hi = [], [], []
    for h in hz:
        d = Wk[Wk.h == h].dropna(subset=["e_" + col if col != "mkt" else "e_mkt"])
        cc = "e_mkt" if col == "mkt" else "e_" + col
        e = boot_ci(d, lambda z: z[cc].abs().mean() * 100); m.append(e[0]); lo.append(e[1]); hi.append(e[2])
    H4[col] = m
    axs[0].plot(list(hz), m, ls, marker=mk, color=c, ms=4); axs[0].fill_between(list(hz), lo, hi, color=c, alpha=0.12, lw=0)
    label_end(axs[0], 7, m[-1], lab.split(",")[0], c, dy={"RW": 5, "MOM_hl21": -6}.get(col, 0))
axs[0].set_xlabel("Days to settlement (weekly ladder)"); axs[0].set_ylabel("Mean absolute error (¢)")
axs[0].set_xticks(list(hz)); axs[0].set_xlim(0.7, 8.6)
axs[0].set_title("(a) Weekly ladder by horizon", fontsize=9, loc="left", color=INK)
Dl = X[X.series == "KXAAAGASD"].copy(); Dl["dow"] = Dl["T"].dt.dayofweek
names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
for dw in range(7):
    d = Dl[Dl.dow == dw].dropna(subset=["e_MOM_hl21", "e_mkt"])
    e = boot_ci(d, lambda z: (z.e_mkt.abs() - z.e_MOM_hl21.abs()).mean() * 100)
    axs[1].errorbar(dw, e[0], yerr=[[e[0] - e[1]], [e[2] - e[0]]], fmt="o", color=BLUE, ms=4, elinewidth=1, capsize=0)
axs[1].axhline(0, color=INK, lw=0.8)
axs[1].set_xticks(range(7)); axs[1].set_xticklabels([n_[:2] for n_ in names], fontsize=8); axs[1].set_xlabel("Target weekday (daily ladder, one day ahead)")
axs[1].set_ylabel("Market minus momentum MAE (¢)")
axs[1].set_title("(b) Daily ladder by weekday", fontsize=9, loc="left", color=INK)
fig.tight_layout(); save(fig, "fig4_horizon_weekday")

# ------------------------------------------------------------------ Figure 5: oracle bounds
adapt = [c[2:] for c in X.columns if c.startswith("e_MOM_") and "_OR" not in c] + ["ASYMr45", "ASYMr90"]
fig, ax = plt.subplots(figsize=(W * 0.62, 2.7))
OR = {}
for k, (suf, lab, c, mk, hmin) in enumerate([("_OR1", "vs. one-print oracle", BLUE, "o", 2), ("_OR2", "vs. two-print oracle", ORANGE, "s", 3)]):
    fam = [m + suf for m in adapt if "e_" + m + suf in X.columns] + (["RW" + suf] if "e_RW" + suf in X.columns else [])
    xs, ms_, los, his = [], [], [], []
    for h in range(hmin, 8):
        d = Wk[Wk.h == h]
        best = min(fam, key=lambda m: d["e_" + m].abs().mean() if d["e_" + m].notna().any() else np.inf)
        dd = d.dropna(subset=["e_" + best])
        e = boot_ci(dd, lambda z: (z.e_mkt.abs() - z["e_" + best].abs()).mean() * 100)
        xs.append(h + (k - 0.5) * 0.18); ms_.append(e[0]); los.append(e[1]); his.append(e[2]); OR[(suf, h)] = (best, *e)
    ax.errorbar(xs, ms_, yerr=[np.array(ms_) - los, np.array(his) - ms_], fmt=mk + "-", color=c, ms=4, elinewidth=1, lw=1.2, label=lab)
ax.axhline(0, color=INK, lw=0.8)
ax.set_xlabel("Days to settlement (weekly ladder)"); ax.set_ylabel("Market MAE minus oracle MAE (¢)")
ax.text(1.9, ax.get_ylim()[0] * 0.92, "below zero: market more accurate", fontsize=7.5, color=INK2)
ax.legend(fontsize=7.5, loc="upper left"); ax.set_xticks(range(2, 8))
save(fig, "fig5_oracle_bounds")

# ------------------------------------------------------------------ Figure 6: asymmetry
A6 = X[X.series != "KXAAAGASM"].dropna(subset=["e_mkt", "e_MOM_hl21"]).copy()
A6["bin"] = pd.qcut(A6.mom5, 8)
fig, ax = plt.subplots(figsize=(W * 0.62, 2.8))
for k, (col, lab, c, mk) in enumerate([("e_mkt", "Market", BLUE, "o"), ("e_ASYM", "Asymmetric pass-through", AQUA, "^"),
                                        ("e_MOM_hl21", "Momentum, 21-day weights", ORANGE, "s")]):
    g = A6.groupby("bin", observed=True); xm = g.mom5.mean() * 100
    mean = g[col].mean() * 100; se = g[col].std() / np.sqrt(g.size()) * 100
    ax.errorbar(xm + (k - 1) * 0.6, mean, yerr=1.96 * se, fmt=mk + "-", color=c, ms=4, lw=1.2, elinewidth=0.9, label=lab)
ax.axhline(0, color=INK, lw=0.8); ax.axvline(0, color=INK2, lw=0.6, ls=":")
ax.set_xlabel("5-day RBOB change at snapshot (¢/gal), octile bins"); ax.set_ylabel("Mean error, realized − forecast (¢)")
ax.legend(fontsize=7, loc="upper left")
save(fig, "fig6_asymmetry")

# ------------------------------------------------------------------ Figure 7: calibration
fig, ax = plt.subplots(figsize=(W * 0.55, 2.9))
levels = np.linspace(0.1, 0.9, 9)
groups = [("Daily, 1 day", X[X.series == "KXAAAGASD"], BLUE, "o"), ("Weekly, 1–3 days", X[(X.series == "KXAAAGASW") & (X.h <= 3)], ORANGE, "s"),
          ("Weekly, 4–7 days", X[(X.series == "KXAAAGASW") & (X.h >= 4)], AQUA, "^"), ("Monthly, 1–7 days", X[X.series == "KXAAAGASM"], YELLOW, "D")]
CAL = {}
for lab, d, c, mk in groups:
    cov = [((d.pit - 0.5).abs() <= c_ / 2).mean() for c_ in levels]; CAL[lab] = cov
    ax.plot(levels * 100, np.array(cov) * 100, "-", marker=mk, color=c, ms=3.5, lw=1.2, label=f"{lab} (n={len(d)})")
ax.plot([0, 100], [0, 100], color=INK2, lw=0.8, ls="--")
ax.set_xlabel("Nominal central interval (%)"); ax.set_ylabel("Share of outcomes inside (%)")
ax.set_xlim(5, 95); ax.set_ylim(0, 100); ax.legend(fontsize=7, loc="lower right")
save(fig, "fig7_calibration")

# ------------------------------------------------------------------ Table 1: data summary
rows = []
for ser, lab in (("KXAAAGASD", "Daily"), ("KXAAAGASW", "Weekly"), ("KXAAAGASM", "Monthly")):
    m = Mk[(Mk["_series"] == ser) & (Mk["T"] >= "2026-01-01") & (Mk["T"] <= "2026-12-08") & Mk.result.isin(["yes", "no"])]
    sp = m.groupby("event_ticker").floor_strike.apply(lambda x: np.median(np.diff(np.sort(pd.to_numeric(x)))) if len(x) > 1 else np.nan)
    d = X[X.series == ser]
    rows.append(f"{lab} & {m.event_ticker.nunique()} & {len(m):,} & {m.groupby('event_ticker').size().median():.0f} & "
                f"{np.nanmedian(sp)*100:.1f} & {pd.to_numeric(m.volume_fp).sum()/1e6:.1f} & {d.event.nunique()} & {len(d)} \\\\")
open(OUT + "tables/t1_data.tex", "w").write("\n".join(rows) + "\n")

# ------------------------------------------------------------------ Table 2: accuracy
def acc_rows():
    out = []
    specs = [("Daily ladder, 1 day", X[X.series == "KXAAAGASD"]), ("Weekly ladder, 1--7 days", X[X.series == "KXAAAGASW"]),
             ("Weekly ladder, 3--7 days", X[(X.series == "KXAAAGASW") & (X.h >= 3)]), ("Monthly ladder, 1--7 days", X[X.series == "KXAAAGASM"])]
    for lab, d in specs:
        d = d.dropna(subset=["e_mkt", "e_MOM_hl21", "br_MOM_hl21"])
        mae = {k: d["e_" + k].abs().mean() * 100 for k in ("mkt", "RW", "ASYM", "MOM_exp", "MOM_hl21")}
        br = {"mkt": d.brier_mkt.mean() * 1e4, **{k: d["br_" + k].mean() * 1e4 for k in ("RW", "ASYM", "MOM_exp", "MOM_hl21")}}
        e = boot_ci(d, lambda z: (z.brier_mkt - z.br_MOM_hl21).mean() * 1e4)
        out.append(f"\\multicolumn{{7}}{{l}}{{\\textit{{{lab}}} ($n={len(d)}$, {d.ev_id.nunique()} events)}} \\\\")
        out.append("\\quad Mean absolute error (\\textcent) & " + " & ".join(f"{mae[k]:.2f}" for k in ("mkt", "RW", "ASYM", "MOM_exp", "MOM_hl21")) + " & \\\\")
        out.append("\\quad Ladder Brier ($\\times 10^{-4}$) & " + " & ".join(f"{br[k]:.0f}" for k in ("mkt", "RW", "ASYM", "MOM_exp", "MOM_hl21"))
                   + f" & {e[0]:+.0f} [{e[1]:+.0f}, {e[2]:+.0f}] \\\\")
    return out
open(OUT + "tables/t2_accuracy.tex", "w").write("\n".join(acc_rows()).replace("+", "$+$").replace("[-", "[$-$").replace(" -", " $-$") + "\n")

# ------------------------------------------------------------------ Table: excess volatility
rows = []
def ev_boot(d):
    return boot_ci(d, lambda z: z.Mv.sum() / z.R.sum() - 1, key="event")
for ser, lab in (("KXAAAGASD", "Daily"), ("KXAAAGASW", "Weekly"), ("KXAAAGASM", "Monthly")):
    cells = []
    for samp in ("hourly", "daily"):
        d = EV[(EV.kind == "mid") & (EV.samp == samp) & (EV.series == ser) & (EV.R >= 0.05 * (1 - 0.05) - 1e-12)]
        e = ev_boot(d); cells.append(f"{e[0]*100:+.0f} [{e[1]*100:+.0f}, {e[2]*100:+.0f}]")
    d = EV[(EV.kind == "mid") & (EV.samp == "hourly") & (EV.series == ser) & (EV.R >= 0.05 * (1 - 0.05) - 1e-12)]
    rows.append(f"{lab} & {d.life_h.median():.0f} & {len(d):,} & {d.event.nunique()} & {cells[0]} & {cells[1]} \\\\")
open(OUT + "tables/t_excessvol.tex", "w").write("\n".join(rows).replace("+", "$+$").replace("[-", "[$-$").replace(" -", " $-$").replace("$+$0]", "0]").replace("$+$0 [", "0 [") + "\n")

print("EXAMPLE", EXAMPLE)
print("H4 weekly MAE by h", {k: [round(v, 2) for v in vals] for k, vals in H4.items()})
print("ORACLE", {k: (v[0], round(v[1], 2), round(v[2], 2), round(v[3], 2)) for k, v in OR.items()})
print("CAL 50%", {k: round(v[4], 2) for k, v in CAL.items()})
print("AAA 2026 range", a26.min(), a26.idxmin().date(), a26.max(), a26.idxmax().date(), "last", a26.iloc[-1])
print("RBOB 2026 range", r26.price.min(), r26.price.idxmin().date(), r26.price.max(), r26.price.idxmax().date())
print("falling share of snapshots", (X[X.series != 'KXAAAGASM'].mom5 < 0).mean())

# ------------------------------------------------------------------ Appendix table: excess-volatility cutoff sensitivity (same bootstrap as Table 4)
def pct(e): return f"{e[0]*100:+.0f} [{e[1]*100:+.0f}, {e[2]*100:+.0f}]"
rows = []
for samp, slab in (("daily", "Daily"), ("hourly", "Hourly")):
    for cut, clab in ((0.0, "none"), (0.02, "0.02"), (0.05, "0.05"), (0.10, "0.10")):
        cells = []
        for ser in ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM"):
            d = EV[(EV.kind == "mid") & (EV.samp == samp) & (EV.series == ser) & (EV.R >= cut * (1 - cut) - 1e-12)]
            if cut == 0.0: d = d[d.R > 0]
            cells.append(pct(ev_boot(d)))
        rows.append(f"{slab} & {clab} & " + " & ".join(cells) + " \\\\")
open(OUT + "tables/t_evsens.tex", "w").write("\n".join(rows).replace("+", "$+$").replace("[-", "[$-$").replace(" -", " $-$").replace("$+$0]", "0]").replace("$+$0 [", "0 [").replace("$-$0 [", "0 [").replace("$-$0]", "0]") + "\n")

# ------------------------------------------------------------------ Table: Brier differences under alternative clustering (full-sample spreads)
rows = []
for lab, df in (("Weekly ladder", X[X.series == "KXAAAGASW"]), ("Daily and weekly", X[X.series != "KXAAAGASM"])):
    for m, mlab in (("ASYM", "ASYM"), ("MOM_hl21", "MOM\\textsubscript{hl21}")):
        d = df.dropna(subset=["br_" + m])
        cells = [boot_ci(d, lambda z: (z.brier_mkt - z["br_" + m]).mean() * 1e4, key=k) for k in ("ev_id", "wk", "blk2", "blk4")]
        rows.append(f"{lab}, market $-$ {mlab} & {len(d)} & {cells[0][0]:+.0f} & " + " & ".join(f"[{c[1]:+.0f}, {c[2]:+.0f}]" for c in cells) + " \\\\")
open(OUT + "tables/t_blocks.tex", "w").write("\n".join(rows).replace("+", "$+$").replace("[-", "[$-$").replace(" -", " $-$") + "\n")

# ------------------------------------------------------------------ Appendix table: every real-time benchmark on one common sample per ladder
ALL = [("RW", "No change"), ("ASYM", "ASYM"), ("ASYMr45", "ASYMr, 45 days"), ("ASYMr90", "ASYMr, 90 days"), ("MOM_exp", "MOM, expanding"),
       ("MOM_w30", "MOM, 30-day window"), ("MOM_w60", "MOM, 60-day window"), ("MOM_w90", "MOM, 90-day window"),
       ("MOM_hl21", "MOM, 21-day half-life"), ("MOM_hl45", "MOM, 45-day half-life"), ("POOL", "Equal-weighted pool")]
samp = {"w": X[(X.series == "KXAAAGASW") & (X.h >= 3)], "d": X[X.series == "KXAAAGASD"]}
for k_ in samp: samp[k_] = samp[k_].dropna(subset=["med"] + ["e_" + m for m, _ in ALL] + ["br_" + m for m, _ in ALL])
rows = [f"Market & {samp['w'].e_mkt.abs().mean()*100:.2f} & {samp['w'].brier_mkt.mean()*1e4:.0f} & & {samp['d'].e_mkt.abs().mean()*100:.2f} & {samp['d'].brier_mkt.mean()*1e4:.0f} & \\\\"]
for m, lab in ALL:
    cells = []
    for k_ in ("w", "d"):
        d = samp[k_]; e = boot_ci(d, lambda z: (z.brier_mkt - z["br_" + m]).mean() * 1e4)
        cells.append(f"{d['e_'+m].abs().mean()*100:.2f} & {d['br_'+m].mean()*1e4:.0f} & {e[0]:+.0f} [{e[1]:+.0f}, {e[2]:+.0f}]")
    rows.append(f"{lab} & " + " & ".join(cells) + " \\\\")
open(OUT + "tables/t_allbench.tex", "w").write("\n".join(rows).replace("+", "$+$").replace("[-", "[$-$").replace(" -", " $-$") + "\n")
print("allbench n:", {k_: (len(v), v.ev_id.nunique()) for k_, v in samp.items()})
