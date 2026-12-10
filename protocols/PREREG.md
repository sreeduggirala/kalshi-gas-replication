> Archive note: this is the original internal analysis plan, retained as written below. No external registration or independently verified pre-analysis timestamp is claimed by this repository.

# Gas rockets-and-feathers kill test — pre-registration

Frozen 2026-12-09, after market *metadata* (event counts, strike counts) and before any
ladder price / candle data was inspected.

## Sample
- Events: KXAAAGASD (daily) and KXAAAGASW (weekly) with close in 2026-01-01..2026-12-08,
  result settled, expiration_value present.
- Snapshot: once per calendar day at 16:00 America/New_York (hourly candle ending then),
  i.e. after the RBOB 14:30 ET settle and with AAA(day) already published.
- Horizon h = target date − snapshot date (days). Daily ladder: h = 1. Weekly: h = 1..7.
- A snapshot is usable if ≥ 6 strikes have a two-sided quote with spread ≤ 10¢; survival
  S(k) = mid, made monotone non-increasing by isotonic regression.
- Data gate: ≥ 150 usable daily snapshots AND ≥ 30 weekly events with ≥ 1 usable snapshot.

## Market forecast
- Median by linear interpolation of S(k)=0.5 on the strike grid (dropped if outside).
- Score: ladder Brier = Σ_k (S(k) − 1{y > k})² · Δk over the event's strike grid
  (= CRPS restricted to the ladder range). Model scored on the identical grid.

## Benchmarks (real time — no data after the snapshot)
- RW: no change from last published AAA.
- ASYM: asymmetric partial adjustment toward target a + b·RBOB, speeds λ+ / λ−.
  b, λ± estimated on EIA weekly regular retail (FRED GASREGW) vs RBOB front settle,
  2023-06..2025-12 (pre-sample). Daily λ = 1 − (1 − λ_w)^(1/7). Intercept a re-anchored
  daily as mean(AAA − b·RBOB) over the trailing 28 days of past data. Predictive dist =
  Normal(model mean, σ_h), σ_h from past realized model errors at horizon h (expanding,
  min 20; before that, RW error σ scaled √h from the pre-sample weekly EIA changes).
- SYM: same with λ+ = λ−.

## Tests and thresholds
- T1 (directional bias): market median error e = AAA_T − median, regressed on
  D = sign(5-day RBOB change at snapshot). Pooled over h = 1..7, weekly-block bootstrap
  (blocks = ISO week of target), 2,000 draws.
  PASS if the falling-minus-rising mean error difference has a 95% CI excluding 0 AND
  |difference| ≥ 0.5¢.
- T2 (accuracy): mean ladder-Brier, market vs ASYM, same blocks.
  PASS if 95% CI of the difference excludes 0 (either sign — market losing is also a result).
- KILL if data gate fails, or if T1 and T2 both fail.
- Reported but not gating: RW and SYM comparisons; split by rise (≤ 2026-05-31) vs decline;
  daily-only vs weekly-only; model-gap direction (target − AAA) instead of RBOB sign.
