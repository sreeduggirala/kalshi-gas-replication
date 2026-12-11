"""Check regenerated tables and analysis output against the manuscript baseline."""
from pathlib import Path
import difflib
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
failures = []
required = {
    "tables": {"t1_data.tex", "t2_accuracy.tex", "t_excessvol.tex", "t_evsens.tex", "t_blocks.tex", "t_allbench.tex"},
    "logs": {f"{name}_out.txt" for name in ["killtest", "stage2", "recal", "weekday", "r3_power", "excessvol", "robust_sched", "review2", "review3", "review4"]},
}
for directory, names in required.items():
    missing = [name for name in sorted(names) if not (ROOT / "reference" / directory / name).is_file()]
    if missing:
        raise SystemExit(f"Missing reference {directory}: {', '.join(missing)}")
for expected in sorted((ROOT / "reference/tables").glob("*.tex")):
    actual = ROOT / "paper/tables" / expected.name
    if not actual.exists() or actual.read_text() != expected.read_text():
        failures.append(str(actual.relative_to(ROOT)))
        if actual.exists():
            print("".join(difflib.unified_diff(expected.read_text().splitlines(True), actual.read_text().splitlines(True), fromfile="reference", tofile=str(actual))))
# Warning text and DataFrame display wrapping are not numerical results. Compare
# nonempty output lines after whitespace normalization, preserving numeric tokens.
def lines(path):
    raw = path.read_text().splitlines()
    normalized = []
    source = (ROOT / "analysis/stage2.py").read_text().splitlines()
    i = 0
    while i < len(raw):
        line = raw[i]
        # This pandas warning concerns memory layout, not statistical results.
        # Retain it in the original log, but omit its path and source-line echo
        # from the comparison. No other warning or result is discarded.
        warning = re.match(r".*stage2\.py:(\d+): PerformanceWarning: DataFrame is highly fragmented\.", line)
        if warning and i + 1 < len(raw):
            line_number = int(warning.group(1))
            if 0 < line_number <= len(source) and raw[i + 1].strip() == source[line_number - 1].strip():
                i += 2
                continue
        if line.strip():
            normalized.append(" ".join(line.split()))
        i += 1
    return normalized
for expected in sorted((ROOT / "reference/logs").glob("*_out.txt")):
    actual = ROOT / "results" / expected.name
    if not actual.exists():
        failures.append(str(actual.relative_to(ROOT)))
        continue
    baseline, generated = lines(expected), lines(actual)
    if baseline != generated:
        failures.append(str(actual.relative_to(ROOT)))
        print("\n".join(difflib.unified_diff(baseline, generated, fromfile=str(expected), tofile=str(actual))))
for name in ["fig1_aaa_rbob", "fig2_ladder_example", "fig3_fan_weekly_h4", "fig4_horizon_weekday", "fig5_oracle_bounds", "fig6_asymmetry", "fig7_calibration"]:
    path = ROOT / "paper/figs" / (name + ".pdf")
    if not path.exists() or not path.read_bytes().startswith(b"%PDF-"):
        failures.append(str(path.relative_to(ROOT)))
if failures:
    print("Baseline differences: " + ", ".join(failures), file=sys.stderr)
    sys.exit(1)
print("PASS: all 6 generated tables and 10 analysis logs match the manuscript baseline; all 7 figure PDFs exist.")
