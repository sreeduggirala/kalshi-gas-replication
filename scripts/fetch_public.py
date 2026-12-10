"""Fetch public inputs without credentials. Does not fetch or purchase licensed data."""
from pathlib import Path
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
d = ROOT / "data"
d.mkdir(exist_ok=True)
for name in ("markets.json", "candles.json", "gasregw.csv"):
    if (d / name).exists():
        raise SystemExit(f"Refusing to overwrite {d/name}. Move existing inputs before fetching.")
subprocess.run([sys.executable, str(ROOT/"analysis/fetch_markets.py"), str(d/"markets.json")], cwd=ROOT, check=True)
subprocess.run([sys.executable, str(ROOT/"analysis/fetch_candles.py"), str(d/"markets.json"), str(d/"candles.json")], cwd=ROOT, check=True)
url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GASREGW"
with urllib.request.urlopen(url, timeout=60) as response:
    content = response.read()
if not content.startswith(b"observation_date,GASREGW"):
    raise SystemExit("Unexpected FRED CSV header; inspect the provider response.")
(d/"gasregw.csv").write_bytes(content)
print("Public inputs downloaded. Obtain rb_statistics.parquet separately; see data/README.md.")
