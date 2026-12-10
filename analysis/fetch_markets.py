"""Pull settled Kalshi AAA gas markets (live + historical endpoints) -> data/markets.json."""
import json, sys, time, urllib.request, urllib.error
B = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = ["KXAAAGASD", "KXAAAGASW", "KXAAAGASM", "KXGAS", "KXGASD"]
OUT = sys.argv[1]

def get(url):
    for i in range(8):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python"}), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503): raise
        except Exception:
            pass
        time.sleep(1 + i)
    raise RuntimeError(url)

out = []
for s in SERIES:
    for src in ("historical/markets", "markets"):
        cur = ""
        while True:
            d = get(f"{B}/{src}?series_ticker={s}&limit=1000" + (f"&cursor={cur}" if cur else ""))
            for m in d.get("markets", []):
                m["_series"], m["_src"] = s, src
                out.append(m)
            cur = d.get("cursor")
            if not cur or not d.get("markets"): break
    print(s, sum(m["_series"] == s for m in out), flush=True)
json.dump(out, open(OUT, "w"))
