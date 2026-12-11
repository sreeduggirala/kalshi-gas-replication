"""Run the full frozen-sample analysis; write each stage's output to results/."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
STAGES = ["analysis/model.py", "analysis/killtest.py", "analysis/stage2.py",
          "analysis/recal.py", "analysis/weekday.py", "analysis/r3_power.py",
          "analysis/excessvol.py", "analysis/robust_sched.py", "analysis/review2.py", "analysis/review3.py", "analysis/review4.py", "paper/make_exhibits.py"]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-input-drift", action="store_true", help="Allow revised inputs; output is not an exact frozen-sample replication")
    p.add_argument("--paper", action="store_true", help="Also compile the paper with tectonic on PATH")
    p.add_argument("--check-inputs", action="store_true", help="Validate inputs and exit")
    a = p.parse_args()
    os.chdir(ROOT)
    if a.paper and not (ROOT / "paper/main.tex").is_file():
        p.error("The manuscript is not distributed with the code. Place it at paper/main.tex or omit --paper to reproduce all analysis outputs.")
    expected = json.loads((ROOT / "reference/inputs.json").read_text())
    actual = {}
    for name, spec in expected.items():
        path = ROOT / "data" / name
        if not path.is_file():
            p.error(f"Missing data/{name}. See data/README.md for acquisition instructions.")
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        actual[name] = digest
        if digest != spec["sha256"]:
            if not a.allow_input_drift:
                p.error(f"Input checksum differs: {name}. See --allow-input-drift for revised provider data.")
            print(f"WARNING: revised input {name}", flush=True)
    print("All four inputs present; checksum check complete.", flush=True)
    if a.check_inputs:
        return
    for d in ["results", "paper/figs", "paper/tables"]:
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    report = {"python": sys.version, "inputs": actual, "stages": []}
    env = dict(os.environ, PYTHONHASHSEED="0", MPLBACKEND="Agg", MPLCONFIGDIR=str(ROOT / "results/matplotlib"))
    start = time.monotonic()
    for stage in STAGES:
        print(f"Running {stage} ...", flush=True)
        then = time.monotonic()
        log = ROOT / "results" / (Path(stage).stem + "_out.txt")
        with log.open("w") as f:
            result = subprocess.run([sys.executable, "-u", stage], stdout=f, stderr=subprocess.STDOUT, env=env)
        report["stages"].append({"script": stage, "seconds": round(time.monotonic()-then, 2), "returncode": result.returncode})
        report["seconds"] = round(time.monotonic()-start, 2)
        (ROOT / "results/run.json").write_text(json.dumps(report, indent=2) + "\n")
        if result.returncode:
            print(log.read_text()[-6000:], file=sys.stderr)
            raise SystemExit(f"Failed: {stage}; see {log}")
        print(f"  finished in {report['stages'][-1]['seconds']}s", flush=True)
    subprocess.run([sys.executable, "scripts/verify.py"], check=True)
    if a.paper:
        subprocess.run(["tectonic", "paper/main.tex"], check=True)
    print(f"Complete in {time.monotonic()-start:.1f}s. See results/ and paper/.")

if __name__ == "__main__":
    main()
