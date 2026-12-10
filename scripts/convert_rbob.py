"""Convert a local Databento statistics DBN export; never makes paid requests."""
import argparse
from pathlib import Path
import databento as db

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("dbn", type=Path)
a = p.parse_args()
out = Path(__file__).resolve().parents[1] / "data/rb_statistics.parquet"
if out.exists():
    p.error(f"Refusing to overwrite {out}")
frame = db.DBNStore.from_file(a.dbn).to_df(price_type="float", map_symbols=True)
required = ["ts_ref", "price", "stat_type", "symbol", "stat_flags"]
missing = set(required) - set(frame.columns)
if missing:
    p.error(f"Missing statistics columns: {sorted(missing)}")
out.parent.mkdir(exist_ok=True)
frame.to_parquet(out)
print(f"Wrote {len(frame):,} rows to {out}. Verify results using --allow-input-drift.")
