"""Hourly bid/ask candles for every 2026 multi-strike gas ladder market -> data/candles.json.
Usage: fetch_candles.py markets.json out.json"""
import json, sys, time, calendar, urllib.request, urllib.error, concurrent.futures as cf
B = "https://api.elections.kalshi.com/trade-api/v2"
ms = [m for m in json.load(open(sys.argv[1]))
      if m["_series"] in ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM") and m["close_time"] >= "2025-10-01"]
ts = lambda s: calendar.timegm(time.strptime(s[:16], "%Y-%m-%dT%H:%M"))
def num(d, k):
    v = d.get(k + "_dollars") if isinstance(d, dict) else None
    if v is None and isinstance(d, dict): v = d.get(k)
    try: return float(v)
    except (TypeError, ValueError): return None
def f(m):
    t, a, b = m["ticker"], ts(m["open_time"]) - 3600, ts(m["close_time"]) + 3600
    paths = [f"/historical/markets/{t}/candlesticks", f"/series/{m['_series']}/markets/{t}/candlesticks"]
    if m["_src"] == "markets": paths.reverse()
    for p in paths:
        for i in range(10):
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request(
                    f"{B}{p}?period_interval=60&start_ts={a}&end_ts={b}", headers={"User-Agent": "python"}), timeout=40))["candlesticks"]
                if r:
                    return t, [(c["end_period_ts"], num(c["yes_bid"], "close"), num(c["yes_ask"], "close"),
                                num(c.get("price", {}), "close"), float(c.get("volume_fp") or c.get("volume") or 0)) for c in r]
                break
            except urllib.error.HTTPError as e:
                if e.code == 404: break
                if e.code != 429: time.sleep(1)
            except Exception: pass
            time.sleep(1 + i)
    return t, None
R = {}
with cf.ThreadPoolExecutor(6) as p:
    for i, (t, v) in enumerate(p.map(f, ms)):
        R[t] = v
        if i % 500 == 0: print(i, len(ms), flush=True)
json.dump(R, open(sys.argv[2], "w"))
print("done", len(R), "missing", sum(v is None for v in R.values()))
