# Paper-to-code map

All paths are relative to the repository root. `scripts/reproduce.py` runs every analysis listed below. The complete stdout/stderr of each stage is saved to `results/<script-stem>_out.txt`.

| Paper result | Producing code | Output |
|---|---|---|
| Pre-sample pass-through coefficients | `analysis/model.py` | Model log |
| Original directional-bias, accuracy and encompassing tests | `analysis/killtest.py` | `data/panel.pkl`, `data/snapshots.parquet`, kill-test log |
| Adaptive benchmarks, equal-weighted pool, one/two-print oracles, monthly ladders, calibration and block-length inference | `analysis/stage2.py` | `data/stage2_panel.parquet`, stage-2 log |
| Real-time recalibration | `analysis/recal.py` | `data/recal_panel.parquet`, recalibration log |
| Daily-ladder weekday comparisons | `analysis/weekday.py` | Weekday log |
| Prospective R3 equivalence-margin power calculation | `analysis/r3_power.py` | Power log |
| Martingale/excess-volatility test and cutoff sensitivity | `analysis/excessvol.py` | `data/excessvol_panel.parquet`, excess-volatility log |
| Scheduled tax/blend checks, complete-daily-sample check, 2026 pass-through | `analysis/robust_sched.py` | Robustness log |
| Second review: roll-adjusted and lagged benchmarks, RMSE spreads, wild-cluster inference, oracle bounds, monthly horizons, settlement sensitivity and weekly refit | `analysis/review2.py` | `data/review2_panel.parquet`, review log |
| Third review: snapshot-rule sensitivity, spring against later months, equal-weighted pool | `analysis/review3.py` | Review log |
| Fourth review: size of the market's moves, mean PIT intervals, benchmark spreads, ten-cent thinning, nowcast correlation | `analysis/review4.py` | Review log |
| Monthly ladder at longer horizons | `analysis/review2.py`, section 7, common sample | Transcribed table in the article |
| All seven figures | `paper/make_exhibits.py` | `paper/figs/fig*.pdf` |
| Sample summary | `paper/make_exhibits.py` | `paper/tables/t1_data.tex` |
| Forecast accuracy | `paper/make_exhibits.py` | `paper/tables/t2_accuracy.tex` |
| Excess volatility by ladder | `paper/make_exhibits.py` | `paper/tables/t_excessvol.tex` |
| Pre-specified kill test and post hoc follow-ups | `analysis/killtest.py` | Transcribed table in the article |
| Scheduled tax and blend changes | `analysis/robust_sched.py` | Transcribed table in the article |
| Brier differences under alternative clustering | `paper/make_exhibits.py` | `paper/tables/t_blocks.tex` |
| Appendix excess-volatility sensitivity | `paper/make_exhibits.py` | `paper/tables/t_evsens.tex` |
| All real-time benchmarks on common samples | `paper/make_exhibits.py` | `paper/tables/t_allbench.tex` |
| Appendix tax calendar | `SH`, `TAX`, `OTHER` in `analysis/robust_sched.py` | Source constants and manuscript citations |

The six generated tables are compared byte-for-byte with `reference/tables/`. The ten analysis logs are compared with `reference/logs/` after whitespace normalization and removal of the known pandas fragmentation warning and its source-line echo. Complete raw logs are retained. This checks rounded reported estimates and intervals, not full-precision equality of all panel cells. The manuscript's inline tables and prose remain manual transcriptions. Rebuilding the PDF typesets those entries; it does not independently regenerate them.

Pickle is used only for the intermediate panel written by this pipeline. Do not substitute an untrusted downloaded pickle. The four raw inputs are JSON, CSV and parquet.

The 2026 benchmark and oracle comparisons include explicitly post hoc specifications. The prospective 2027 protocol is kept separately and is not executed by this reproduction command.
