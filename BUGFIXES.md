# Bug-fix log

This log covers changes to the analysis code after commit `0ee5113e37544bfc3ef337fb569b98872e6a8f4c`, where the [2027 protocol](protocols/PREREG_2027.md) was first published. The protocol requires a logged entry for any later code change and does not allow one to alter a specification. Every fix below was made before any 2027 data existed. None changes the protocol, and the protocol file is unedited.

## 1. Momentum forecasts read future RBOB prices (fixed 2026-12-10)

**Where:** `path_mom` in `analysis/stage2.py`; `analysis/review2.py` reuses it.

**Problem:** The momentum model forecasts several days ahead. From the second day on, its error-correction term used RBOB settlements dated after the snapshot, which a forecaster would not yet have. The model specification, here and in the protocol, holds RBOB at its latest settlement.

**Fix:** The term now uses the settlement known at the snapshot, so the code matches the specification.

**Effect:** Only momentum forecasts two or more days ahead change. The weekly ladder settles on Mondays and no RBOB settlement falls on a weekend, so its forecasts change from four days ahead. The error had favored the benchmark at three to seven days and beyond, so the market's lead there was understated. The main change on the weekly ladder at three to seven days (148 snapshots, 31 events; 95 percent event-bootstrap intervals):

| | At `0ee5113` | Fixed |
|---|---|---|
| MOM_hl21 mean absolute error (market: 2.51 cents) | 4.45 cents | 4.67 cents |
| Market minus MOM_hl21, absolute error | -1.95 [-2.60, -1.31] cents | -2.16 [-2.80, -1.54] cents |
| Market minus MOM_hl21, ladder Brier (x10^-4) | -115 [-165, -65] | -136 [-181, -93] |
| Market minus one-print oracle, absolute error | -0.83 [-1.39, -0.28] cents | -1.03 [-1.58, -0.48] cents |
| Market minus two-print oracle, absolute error | +0.41 [-0.08, 0.94] cents | +0.23 [-0.26, 0.77] cents |

On the monthly ladder at 15 to 31 days, the Brier difference (market minus MOM_hl21) moves from +262 [48, 480] to -277 [-579, 31]. The earlier finding that momentum beat the market beyond two weeks came from this error.

**2027 tests affected:** R1, R2 and R3b use MOM_hl21 forecasts and inherit the fix. The power check for R3b (`analysis/r3_power.py`) moves from 0.82 to 0.84; its margin is unchanged.

## 2. The same class of error in the kill-test log (fixed 2026-12-10)

**Where:** the post hoc momentum block of `analysis/killtest.py`.

**Problem:** The block read future RBOB settlements and future AAA prints.

**Effect:** It changes the post hoc momentum lines of the kill-test log. No number in the paper comes from them, and the pre-specified tests T1 and T2 are unaffected.

## 3. Monthly comparison mixed two samples (fixed 2026-12-10)

**Where:** Section 7 of `analysis/review2.py`.

**Problem:** At longer monthly horizons the market's error was averaged over every snapshot, but the momentum model's only over snapshots for which it had a forecast.

**Fix:** The log now also reports a common sample, which the paper uses.

## 4. Some contracts were counted twice (fixed 2026-12-11)

**Where:** loading of `data/markets.json` in `analysis/killtest.py`, `analysis/excessvol.py` and `paper/make_exhibits.py`. Scripts that reuse the kill-test loader inherit the fix.

**Problem:** Kalshi's live and historical endpoints both returned the contracts of eight events from early October 2026, so 140 contracts appeared twice with identical data.

**Fix:** The scripts now drop repeated tickers when they load the file. The frozen input file and its checksum are unchanged.

**Effect:** Contract counts and volume fall (daily 4,713 to 4,594 contracts and 67.8 to 65.7 million traded; weekly 1,133 to 1,112 and 67.4 to 66.4 million), and the weekly median strike count falls from 25 to 24. The excess-volatility estimates move by at most one percentage point in the paper's tables. Forecast comparisons in the paper move by at most one unit in the last reported digit.

## 5. Monthly benchmark spreads pooled several horizons (fixed 2026-12-11)

**Where:** Section 7 of `analysis/review2.py`, which produces the paper's table of monthly forecasts up to 31 days ahead.

**Problem:** Each benchmark received one error spread for a whole group of horizons (1 to 7, 8 to 14 and 15 to 31 days), while every other comparison uses a separate spread for each day. The pooled spread is too wide at the near end of a group, which hurt the benchmarks at one to seven days. The table then disagreed with the paper's main accuracy table on the same snapshots (-102 against -75).

**Fix:** The spread is now the standard deviation of the model's errors at each horizon. The log also reports root-mean-squared-error spreads.

**Effect:** Monthly ladder Brier difference, market minus MOM_hl21 (x10^-4, 95 percent event-bootstrap intervals). The 15-to-31-day figures in fix 1 use the pooled spreads.

| Days ahead | Before | Fixed |
|---|---|---|
| 1 to 7 | -102 [-152, -49] | -75 [-123, -22] |
| 8 to 14 | -77 [-343, 157] | -98 [-367, 148] |
| 15 to 31 | -277 [-579, 31] | -236 [-533, 57] |

No 2027 test uses these figures.

## 2026 error spreads for the 2027 tests

Test R1 scores MOM_hl21 with a normal distribution. The protocol sets its spread to the standard deviation of realized 2027 errors once at least 20 exist for that ladder and horizon, and otherwise to the 2026 value in `data/stage2_panel.parquet`. That file is not distributed, so the values are listed here. They are sample standard deviations (n - 1 denominator) of the settled AAA price minus the MOM_hl21 forecast, in dollars per gallon, over every 2026 evaluation snapshot with a MOM_hl21 forecast.

| Ladder | Days ahead | Snapshots | Spread (use this) | At `0ee5113`, before fix 1 |
|---|---:|---:|---:|---:|
| Daily | 1 | 215 | 0.012017 | 0.012017 |
| Weekly | 1 | 31 | 0.003452 | 0.003452 |
| Weekly | 2 | 31 | 0.012931 | 0.012931 |
| Weekly | 3 | 31 | 0.025101 | 0.025101 |
| Weekly | 4 | 31 | 0.031466 | 0.030056 |
| Weekly | 5 | 30 | 0.046664 | 0.045127 |
| Weekly | 6 | 30 | 0.074403 | 0.070571 |
| Weekly | 7 | 29 | 0.092333 | 0.084839 |
