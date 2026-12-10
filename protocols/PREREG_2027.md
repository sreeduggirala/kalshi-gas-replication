> Status: no OSF registration is claimed. The planned public timestamp is the first SSRN posting of the paper; this repository does not establish that posting has occurred. Script names below refer to `analysis/`.

# Kalshi AAA gas ladders — 2027 out-of-sample replication (pre-registration)

Written 2026-12-09 and tightened the same day (R3 split into R3a/R3b with power-checked margins, R4 margins,
one-sided R4a), before any 2027
data exists. To be frozen before 2027-01-01 by committing
this file together with `killtest.py`, `stage2.py`, `recal.py`, `rbob.py` and `model.py`; the commit hash
is the reference. The public timestamp is the paper's first SSRN posting, which reproduces this
protocol as Appendix B; aim to post it before 2026-12-28, when the first 2027 weekly event opens; events that open before the posting are excluded (no OSF registration, decided 2026-12-10). Any later code change is a logged bug fix and
must not change a specification below.

The 2026 results this replicates are in the paper identified in `README.md`; `RESULTS.md` maps its results to the analysis scripts.

## Sample
- Events in `KXAAAGASD` and `KXAAAGASW` with target date 2027-01-01..2027-12-31 whose markets open
  after the paper's first public (SSRN) posting, settled, with `expiration_value` present. `KXAAAGASM` is reported only.
- Snapshot, usability rule, isotonic survival curve, median, ladder Brier score and AAA series:
  identical to `protocols/PREREG.md` (2026).
- **Liquidity gate:**
  - A weekly event counts toward the primary tests only if it has ≥ 1 usable snapshot at h ≥ 3
    (≥ 6 strikes two-sided with spread ≤ 10¢ at 16:00 ET).
  - The tests run only with ≥ 30 such weekly events and ≥ 150 usable daily snapshots in the
    window.
  - If the gate is not met by 2027-12-31, the window extends in whole months into 2028 until
    it is met, up to 2028-06-30 at most. If it is still not met, R1–R4 are reported as
    "not run: liquidity", with descriptive statistics only.
  - The share of listed weekly events that are usable is reported per quarter, so that a
    thinning market (as happened in the ERCOT peak-demand series) is visible.
- **Contract-change rule:**
  - A change is any of: a settlement source other than AAA's US national average regular;
    median strike spacing more than double the 2026 values (daily 0.5¢, weekly 2¢); or a
    listing or close schedule that leaves the 16:00 ET snapshot outside the open period.
  - The primary window is **truncated** at the target date of the first affected event, not
    voided. The liquidity gate is applied to the truncated window, with no extension past
    the change.
  - Post-change events are analysed separately, as exploratory.

## Fixed specifications (chosen on 2026 data)
- **Real-time benchmark, MOM_hl21:**
  - Model: AR(2) on daily ΔAAA, plus 3 lags of same-contract ΔRBOB and the ECM gap
    (a + b·RBOB − AAA, with b from the 2023–25 fit and a from the trailing 28-day anchor).
  - Estimation: weighted least squares with exponential weights, half-life 21 days, on all
    daily AAA from 2026-01-01 up to the snapshot.
  - Forecast: iterated h days, with future ΔRBOB set to 0.
- **Oracle bound, MOM_hl21_OR1:** the same model handed AAA(s+1), the first print not yet
  public at the 16:00 ET snapshot, then iterated h−1 days. It is a bound, not a forecast.
- **Distributions:** Normal around the model mean. σ per (ladder, h) is the sd of realized
  errors at that (ladder, h): from 2027 snapshots resolved before the snapshot once ≥ 20 exist,
  otherwise the 2026 ex-post sd (from `stage2_panel.parquet`).
- **Inference:** bootstrap over 4-week blocks of target ISO weeks, 2,000 draws, seed 11.
  Event-cluster CIs are reported alongside.

## Primary tests
| ID | Statistic | Sample | Replicates if |
|---|---|---|---|
| R1 | Mean ladder Brier, market − MOM_hl21 | weekly, h ≥ 3 | 95% CI < 0 |
| R2 | Mean \|median error\|, market − MOM_hl21_OR1 | weekly, h ≥ 3 | 95% CI < 0 |
| R3a | Market median error after an RBOB fall − after a rise (5-day same-contract RBOB change at the snapshot), in ¢ | daily ladder, h = 1 | **Equivalence (TOST, α = 0.05):** the 90% CI lies inside ±0.5¢ |
| R3b | Same difference, with each error divided by MOM_hl21's mean \|error\| at that (ladder, h) | daily + weekly, h = 1..7 | **Equivalence (TOST, α = 0.05):** the 90% CI lies inside ±0.25 |
| R4a | Weekly middle-50% coverage of the raw market ladder | weekly, h ≥ 4 | **One-sided:** the upper bound of the one-sided 95% interval (the 95th bootstrap percentile) is < 0.50, i.e. the over-confidence replicates (2026: 0.40 [0.30, 0.49]) |
| R4b | Mean ladder Brier, recalibrated − raw market. Recalibration uses the `recal.py` spec "both": trailing 56 days, same ladder/horizon group, ≥ 15 resolved obs; shift = mean past median error; width = median past \|error\| / half-IQR, clipped to [0.3, 3] | weekly, h ≥ 3 | **Non-inferiority (one-sided, α = 0.05):** the lower bound of the one-sided 95% interval (the 5th bootstrap percentile) is > −m, with m = 10% of the raw market's mean ladder Brier in the same sample. This shows recalibration does not improve the market by a material amount; recalibration hurting also counts |

**Decision rule.** Each test's one-sided bootstrap p-value (4-week blocks, 2,000 draws) is the
share of draws on the wrong side of its threshold:
- R1, R2: draws ≥ 0.
- R4a: draws ≥ 0.50.
- R4b: draws ≤ −m.

R3a/R3b are each judged by their own 90% interval (TOST, no Holm). The asymmetry null counts as
**replicated** only if both pass. If only R3a passes, the result reads "null holds one day
ahead, inconclusive at longer horizons".

Holm at α = 0.05 is applied within two families: {R1, R2} (the forecasting claim) and
{R4a, R4b} (calibration and efficiency). The interval statements in the table are the
unadjusted versions and are reported alongside. R3 is reported separately. Every interval
is reported with both the 4-week block bootstrap (gating) and the event bootstrap.

**Equivalence margins.** These are set from economic relevance, not from the 2026 estimates:
- **R3a, ±0.5¢:** one strike spacing on the daily ladder. A smaller direction-dependent bias
  cannot move a contract across a strike, so it cannot matter to anyone trading or using the
  ladder. It is restricted to the daily ladder because weekly errors at 3+ days are ~2.5¢,
  where ±0.5¢ is below the noise.
- **R3b, ±0.25 of the benchmark's typical error:** a direction-dependent bias of at most a
  quarter of the best real-time model's mean absolute error at the same horizon. This scales
  the margin with the horizon. For reference, the 2026 models' own direction dependence was
  about one full typical error.
- **Power check** (`r3_power.py`, run against 2026 interval *widths* before freezing),
  assuming a true effect of 0 and a 2026-sized sample:

  | Version | 90% half-width | Margin | Power |
  |---|---|---|---|
  | Pooled in cents (original spec, rejected) | 0.54¢ | ±0.5¢ | ≈ 0 |
  | R3a | 0.08¢ | ±0.5¢ | ≈ 1.00 |
  | R3b | 0.138 | ±0.25 | ≈ 0.82 |
  | Weekly only, scaled | 0.20 | ±0.25 | ≈ 0.30 (reported as secondary, descriptive) |

  A full 2027 year should be larger than the 2026 sample (~9 months), so these are
  conservative.
- **R4b, 10% of the market's own Brier:** about a quarter of the market's 2026 advantage over
  the best real-time model (~40%). This is the smallest improvement that would change the
  paper's claim that the market is efficient with respect to its own past errors.

"Replicated null" therefore means the effect is shown to be small, not merely undetected. A
null result whose interval crosses a margin is reported as **inconclusive**, not as a
replication.

## Secondary (reported, not gating)
- R1 on the daily ladder, h = 1.
- R3 on the weekly ladder alone, horizon-scaled (low power; descriptive).
- R2 against the two-print oracle (MOM_hl21_OR2) at h ≥ 4. 2026 found the market slightly
  worse; the prediction is "not better".
- Calibration: daily h = 1 50% coverage (2026 gave 0.64; the prediction is > 0.5); R4b on the
  daily ladder; PIT histograms per ladder.
- Weekday profile of daily-ladder errors, to address the weekly horizon/weekday confound.
- Monthly ladder Brier vs MOM_hl21.

## Outcomes
- R1 and R2 replicate: the paper's central claim holds out of sample.
- R1 replicates and R2 doesn't: the market beats real-time models, but its edge over a nowcast
  bound is not robust. The paper is reframed as "markets aggregate station data quickly".
- R1 fails: the 2026 result was regime-specific; report it as such.
- R4b fails because recalibration helps by more than m: the market is accurate relative to
  models but not efficient with respect to its own past errors. This is reported whatever
  happens to R1/R2.
- R3a/R3b or R4b inconclusive (interval crosses the margin): reported as such. The 2026 null is
  neither confirmed nor refuted.
- 2027 is also directional (one trend dominating): R1–R4 still run. Results are split by the
  sign of the 13-week AAA change at the snapshot (reported, not gating) so a reader can see
  whether one episode drives them.

## Schedule
- Interim descriptive look on data through 2027-06-30, with no gate decisions.
- Final analysis after the 2027-12-31 settlement is published (by 2028-01-15).
