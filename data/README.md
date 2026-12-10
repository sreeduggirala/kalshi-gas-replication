# Input data

Place the following files in this directory. They are excluded from Git, together with all generated panels. `reference/inputs.json` records the sizes and SHA-256 hashes of the files used for the December 2026 draft. The study's evaluation targets end on 8 December 2026.

| File | Source and contents | Access |
|---|---|---|
| `markets.json` | Kalshi live and historical market metadata, including settlement values; series KXAAAGASD, KXAAAGASW, KXAAAGASM, KXGAS and KXGASD | Public API, no key |
| `candles.json` | Hourly candles keyed by ticker; each record is `[end_period_ts, yes_bid, yes_ask, last_trade, volume]`, with prices in dollars | Public API, no key |
| `gasregw.csv` | EIA weekly regular retail gasoline price via FRED; columns `observation_date,GASREGW` | Public download |
| `rb_statistics.parquet` | Databento `GLBX.MDP3`, schema `statistics`, parent symbol `RB.FUT`, `stype_in=parent`, start `2023-06-01`, exclusive end `2026-12-09` | Own licensed access; not redistributed |

## Kalshi and FRED

From the repository root:

```sh
uv run --frozen python scripts/fetch_public.py
```

The helper refuses to overwrite existing inputs. It calls the original market and candle collectors and downloads [GASREGW](https://fred.stlouisfed.org/series/GASREGW) from FRED. Candle acquisition makes many requests and can take several minutes. Requests are retried in the original collectors; missing candles are reported. Providers may revise records or move historical endpoints. An incomplete or changed download is not guaranteed to reproduce the frozen results.

The collector retrieves the metadata available at download time, including later events. The study's panel scripts filter the evaluation sample to 2026-01-01 through 2026-12-08. A new download is not a historical database snapshot; check the input hashes and output comparisons.

## Licensed RBOB settlements

Use your Databento account to request the dataset/schema/symbol/date range in the table, export DBN, and download it locally. The original research notes recorded approximately $2.50 for this query; that is historical expenditure, not a current price quote. Confirm the provider's current estimate before ordering. No paid requests are made by the reproduction scripts.

Convert an already downloaded DBN file using Databento's Python SDK:

```sh
uv run --with databento python scripts/convert_rbob.py /path/to/rbob-statistics.dbn.zst
```

The SDK is only needed for acquisition/conversion and is not part of the locked analysis environment. The conversion preserves provider record order and maps raw symbols. Its output needs these columns:

| Column | Required representation |
|---|---|
| `ts_ref` | UTC timezone-aware timestamps; settlement reference dates use UTC, not Eastern time |
| `price` | Floating-point dollars per gallon, not fixed-point integer units |
| `stat_type` | Integer; settlement records have value 3 |
| `symbol` | Raw futures symbols, e.g. `RBZ6` |
| `stat_flags` | Integer bitmask; final settlements satisfy `stat_flags & 1 == 1` |

The original parquet has 22,287,463 records. Reference timestamps, excluding missing values, span 2023-05-31 through 2026-12-08. `analysis/rbob.py` selects final settlement records, uses the last record per date and contract, approximates expiration as the last calendar day preceding delivery, rolls seven calendar days earlier, and computes same-contract daily changes. `rb_ohlcv-1d.parquet` is not used and is not required.

A fresh export can differ in bytes because of revisions or serialization, even when the analysis is unchanged. Use `--allow-input-drift` to run it and inspect the result comparisons. See [Databento's historical API documentation](https://databento.com/docs/api-historical?lang=python) for DBN-to-DataFrame conversion and symbol mapping.

## Redistribution

Raw data, local credentials, provider exports and derived row-level panels are excluded from the public repository. Readers obtain inputs from the original providers under their own access terms. The repository includes only input fingerprints and aggregate reference results, not a replacement for licensed data access.
