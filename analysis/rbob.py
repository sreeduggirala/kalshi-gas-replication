"""Front-month RBOB daily final settlement (USD/gal), roll 7 cal days before expiry.
Expiry approximated as last calendar day of the month preceding delivery."""
import pandas as pd
MON = dict(zip("FGHJKMNQUVXZ", range(1, 13)))
def front(path):
    s = pd.read_parquet(path, columns=["ts_ref", "price", "stat_type", "symbol", "stat_flags"])
    s = s[(s.stat_type == 3) & s.symbol.str.fullmatch(r"RB[FGHJKMNQUVXZ]\d") & ((s.stat_flags & 1) == 1)]
    s = s.assign(d=pd.to_datetime(s.ts_ref).dt.tz_convert("UTC").dt.normalize().dt.tz_localize(None))
    s = s.groupby(["d", "symbol"]).price.last().reset_index()
    def expiry(sym, d):
        m, y = MON[sym[2]], 2020 + int(sym[3])
        while y < d.year - 1: y += 10
        dm = pd.Timestamp(y, m, 1)
        return dm - pd.Timedelta(days=1)
    s["exp"] = [expiry(a, d) for a, d in zip(s.symbol, s.d)]
    s = s[s.exp - pd.Timedelta(days=7) >= s.d].sort_values(["d", "exp"])
    f = s.groupby("d").first().reset_index()
    # same-contract daily change (no roll jump)
    prev = s.set_index(["d", "symbol"]).price
    dates = sorted(s.d.unique()); pd_ = dict(zip(dates[1:], dates[:-1]))
    f["chg"] = [r.price - prev.get((pd_.get(r.d), r.symbol), float("nan")) for r in f.itertuples()]
    return f[["d", "symbol", "price", "chg"]].set_index("d")
if __name__ == "__main__":
    f = front("data/rb_statistics.parquet"); print(f.tail(10)); print(f.chg.isna().sum(), len(f)); print(f.symbol.drop_duplicates().tail(14).to_dict())
