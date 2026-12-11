# Rockets, Feathers, and Prediction Markets

Replication code for Sreevanth Duggirala, *Rockets, Feathers, and Prediction Markets: Forecasting U.S. Retail Gasoline Prices with Kalshi Markets* (December 2026 draft).

This repository reconstructs the 2026 Kalshi gasoline forecast panels, estimates the benchmarks and oracle bounds, runs the inference and robustness checks, and builds the paper's seven figures and six generated tables. The other tables are transcribed in the article; their producing scripts are listed in [RESULTS.md](RESULTS.md).

This is the canonical project checkout. Continue research and manuscript edits here; the former OEMS copy is superseded.

## Reproduce

Install [uv](https://docs.astral.sh/uv/) and obtain the four inputs described in [data/README.md](data/README.md). Python 3.14.3 and the complete dependency resolution are recorded in `.python-version` and `uv.lock`.

```sh
uv sync --frozen
uv run --frozen python scripts/reproduce.py
```

Run from this checkout. The runner also accepts an absolute script path and resolves the repository root itself. It checks input SHA-256 hashes before running any analysis, runs the stages in dependency order, and stops on failure. Each stage writes a log to `results/`; `results/run.json` records input hashes and elapsed times. Bootstrap draws and seeds match the original analysis.

To build the PDF as well, place the corresponding LaTeX manuscript at `paper/main.tex` (the unpublished draft is kept local and is not distributed in this repository), install [Tectonic](https://tectonic-typesetting.github.io/) and run:

```sh
uv run --frozen python scripts/reproduce.py --paper
```

Tectonic may download LaTeX resources on first use. The final file is `paper/main.pdf`. This checkout does not include the licensed RBOB input or the generated panels. The approximately 449 MiB RBOB parquet expands substantially in memory; allow several GiB of free RAM and disk space. Runtime is reported in `results/run.json`.

## Inputs and verification

The frozen input fingerprints are in `reference/inputs.json`. No raw provider data are distributed. Kalshi market metadata and hourly candles can be obtained without credentials; EIA weekly retail prices are available through FRED. RBOB settlement statistics require the reader's own Databento/CME access. The state tax calendar and consumption weights are constants in `analysis/robust_sched.py` with sources recorded in the manuscript.

```sh
uv run --frozen python scripts/reproduce.py --check-inputs
uv run --frozen python scripts/verify.py
```

The second command is intended after a complete run. It compares the six generated LaTeX tables and ten analysis logs with the December 11 manuscript baseline. It normalizes log whitespace and ignores the known pandas fragmentation warning (a performance diagnostic); it retains all printed numeric values and keeps complete raw logs. It does not claim byte-identical PDF output across platforms or automatically check every number in the prose.

Provider revisions or a different parquet encoding can change an input hash. To run with newly acquired inputs:

```sh
uv run --frozen python scripts/reproduce.py --allow-input-drift
```

This explicitly permits input drift but still runs the output checks. A mismatch remains a failure and prints a diff; do not replace reference results merely to make a changed result pass. Preserve the run manifest when reporting differences.

## Contents

- `analysis/`: market acquisition, panel construction, models, tests and robustness checks.
- `paper/`: exhibit builder and generated table source; an optional local manuscript is ignored by Git.
- `protocols/`: original 2026 analysis plan and the prospective 2027 replication protocol.
- `scripts/`: reproduction, verification, public-input acquisition and Databento conversion helpers.
- `reference/`: input fingerprints and aggregate output used for verification.
- `BUGFIXES.md`: code fixes since the 2027 protocol was published, and the 2026 error spreads its tests use.

The 2027 protocol plans to use the first SSRN posting of the paper as its public timestamp, excluding events opened before that posting; no OSF registration is claimed. This repository reproduces the completed 2026 study; it does not implement the future 2027 study or establish that the 2026 plan was externally preregistered. The statistical specifications were preserved during extraction. The December 10 revision includes the second review analysis, revised exhibits and protocol. The December 11 revision corrects the errors listed in [BUGFIXES.md](BUGFIXES.md), adds a third and a fourth review analysis and refreshes the reference results; the 2027 protocol is unchanged.

## Citation

Cite the paper and the full Git commit used for the analysis. A link of the form `https://github.com/sreeduggirala/kalshi-gas-replication/tree/<full-commit-sha>` identifies the complete version, including `uv.lock` and the input fingerprints. Run `git rev-parse HEAD` to identify your checkout. See `CITATION.cff` for author and repository metadata. The paper's eventual citation should name the verified analysis commit; a later manuscript-only commit does not change that version.

## License

The replication code and accompanying documentation are released under the [MIT License](LICENSE). The separately held manuscript is excluded from this software license; copyright remains with the author. Third-party data remain subject to their providers' terms.
