# Validation history

## December 10 update

The canonical checkout incorporates the December 10 OEMS review analysis, exhibit corrections, six generated tables, local manuscript and SSRN-based prospective protocol. Reference tables and the new review log were copied from the December 10 source outputs, independently of regeneration here. Validation completed successfully on December 10, 2026:

- All four input hashes match both the frozen manifest and the current OEMS source inputs.
- Re-ran `analysis/review2.py` (531.27 seconds) and `paper/make_exhibits.py` (266.86 seconds) in the canonical checkout using the existing verified panels. The unchanged original analysis stages were not rerun.
- All six generated tables match the December 10 source tables byte-for-byte; all eight analysis logs match the saved baselines under the documented normalization, including the newly regenerated review log. The seven unchanged original logs are retained from the initial full run.
- The regenerated review panel matches the current OEMS source panel within relative and absolute tolerance `1e-12`.
- All seven figures were regenerated and the current local manuscript compiled successfully with Tectonic.
- The reproduction runner includes the new review stage, and verification requires all six tables and eight logs.
- All Python sources parse; the public file list excludes raw data, row-level panels and the local manuscript. Git whitespace checks pass.
- Changed-stage timings are retained locally in `results/update_run.json`; `results/run.json` remains the manifest of the initial nine-stage run.

This is a validation of the extraction against the current source results, not an independent statistical review. The original analysis scripts are unchanged apart from standalone paths.

## Initial replication release

Validated on 9 December 2026 using Python 3.14.3, the committed `uv.lock`, and the four original inputs identified in `reference/inputs.json`. The analysis ran in an isolated checkout without importing code from the research repository.

- All nine stages completed successfully from raw inputs in approximately 18.5 minutes on the author's macOS ARM64 environment.
- All seven saved analysis logs matched the manuscript baseline after whitespace normalization and removal of the known pandas fragmentation warning and its source-line echo. No numerical output was discarded.
- All three generated LaTeX tables matched the manuscript baseline byte-for-byte.
- All seven figure PDFs were generated. The separately held local manuscript compiled successfully with Tectonic.
- Row-level comparisons against the original private working outputs passed with relative and absolute tolerance `1e-12`: snapshots (508 × 24), stage-2 forecasts (571 × 108), recalibration (508 × 12), and excess volatility (24,340 × 11). These private panels are not distributed.
- The runner rejected missing inputs and changed input hashes before starting analysis. Optional PDF building also rejects a missing local manuscript before analysis starts.
- The tracked file list was checked to exclude raw data, row-level panels, credentials, machine-specific paths and the unpublished manuscript.

The run establishes reproduction of the existing analysis, not an independent validation of its statistical design or source data. Acquisition helpers were inspected but no new provider downloads or paid data requests were made. Other platforms and fresh provider exports may differ; preserve the input fingerprints and inspect any reported output differences.

## Stage timings

| Stage | Seconds |
|---|---:|
| `analysis/model.py` | 14.24 |
| `analysis/killtest.py` | 183.18 |
| `analysis/stage2.py` | 347.64 |
| `analysis/recal.py` | 101.81 |
| `analysis/weekday.py` | 9.43 |
| `analysis/r3_power.py` | 13.91 |
| `analysis/excessvol.py` | 85.75 |
| `analysis/robust_sched.py` | 251.32 |
| `paper/make_exhibits.py` | 102.46 |
