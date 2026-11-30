# Scripts

| folder | what is in it |
|---|---|
| `scripts/` (this folder) | shared scripts: fetching the benchmarks, building the variants, running cvc5, summarizing |
| [`reportScripts/`](reportScripts/) | the report's experiments and the script that computes its tables, plots and numbers |
| [`testing/`](testing/) | the mutation check |

The scripts call each other by path. Those in `reportScripts/` find the
shared scripts (`run_bench.py`, `fetch_benchmarks.sh`,
`summarize.py`, `make_implied_eq.py`) in this folder, so keep the layout as it
is.

## Shared scripts (this folder)

| script | role |
|---|---|
| `fetch_benchmarks.sh` | downloads the SMT-LIB 2024 QF_LIA archive (MD5 checked) and extracts the five families |
| `extract_families.py` | does the extraction (called by `fetch_benchmarks.sh`) |
| `make_implied_eq.py` | builds the `+ie` / `+ie2` variants with implied equalities |
| `run_bench.py` | runs cvc5 on every instance and writes one CSV row each (answer, times, `cube::` statistics) |
| `summarize.py` | per-family summary of a merged CSV |

## `reportScripts/`: used for the report

**Main experiment** (6 configurations, 3,800 instances; Tables 2–4,
Figures 1–2):

| script | role |
|---|---|
| `report_all.sh` | starts all six configurations at once (or run one `report_<config>.sh` per terminal) |
| `report_b0.sh`, `report_b0_nobrab.sh`, `report_c1.sh`, `report_c1_nobrab.sh`, `report_c2first.sh`, `report_c2first_c3.sh` | one configuration each; all call `report_run.sh` |
| `report_configs.sh` | the cvc5 options of each configuration |
| `report_run.sh` | runs one configuration: `fetch_benchmarks.sh`, then `prepare_report.py`, then `run_bench.py` |
| `prepare_report.py` | chooses the 3,800 instances and writes the variants (fixed seed; uses `make_implied_eq.py`) |

**Propagation experiment** (247 instances; Table 5):

| script | role |
|---|---|
| `prop_run.sh` | runs one propagation configuration (noprop, prop-bound, prop-eq) with `run_bench.py --tlimit` |
| `prepare_propagation.py` | picks the 247 instances from the C1+C2first+C3 results (seed 1) |

**Tables, plots and numbers:**

| script | role |
|---|---|
| `report_figures.py` | every table, plot and number of the evaluation from the raw CSVs (`requirements.txt` lists its packages) |
| `report_stats.py` | extra per-family and per-file summaries |
| `report_summary.sh` | merges the CSVs and summarizes them with `summarize.py` |

## `testing/`

| script | role |
|---|---|
| `mutate.sh` | mutation check of the unit tests and regressions (results in `../results/mutation/`) |
