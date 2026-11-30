# The unit cube test in cvc5: artifact

DCC831/DCC071 (UFMG) course project by Lara Amélia Maia de Freitas and Jorge
Augusto de Lima e Silva.

This artifact contains:

- an implementation in cvc5 1.4.1 of the unit cube test of Bromberger and
  Weidenbach (IJCAR 2016);
- implied-equality detection (their Lemma 6);
- equality elimination;
- the propagation of implied equalities to cvc5 as lemmas;
- the scripts, raw data and report of our evaluation.

| what | where |
|---|---|
| the report | submitted as a PDF with the archive (§6) |
| every table, plot and number of the report, computed from the raw data | [`report/generated/`](report/generated/) |
| design notes: decisions, how each component works, code map, testing plan | [`DESIGN.md`](DESIGN.md) |
| the proposal | [`_SMT__Proposal-1-4.pdf`](_SMT__Proposal-1-4.pdf) |
| new solver code | `src/theory/arith/linear/cube/` (`exact_simplex`, `unit_cube`, `equality_elimination`) |
| integration into cvc5 | `src/theory/arith/linear/theory_arith_private.{h,cpp}` (`unitCubeTest` and the `cube*` helpers, called from `postCheck`); the options are in `src/options/arith_options.toml` |
| unit tests (30) | `test/unit/theory/arith_{exact_simplex,unit_cube,equality_elimination}_white.cpp` |
| regressions (30) | `test/regress/cli/regress0/arith/cube-test-*.smt2` |
| experiment scripts | [`scripts/`](scripts/) (shared), [`scripts/reportScripts/`](scripts/reportScripts/) (the report's experiments and figures) |
| raw results | [`results/report_results/`](results/report_results/), [`results/propagation_results/`](results/propagation_results/) |

Everything is on the branch `cube-test-v2` of the repository, which starts
from the `cvc5-1.4.1` tag. `git diff cvc5-1.4.1 -- src test` shows every
change to cvc5.

## 0. Getting started (about 1 hour, mostly the build)

The full evaluation takes days (§5). To check the artifact quickly:

```
./configure.sh unrestricted --name=build-release --auto-download && make -C build-release -j$(nproc)   # §2
python3 -m venv ~/figs-venv && ~/figs-venv/bin/pip install -r project/scripts/reportScripts/requirements.txt
~/figs-venv/bin/python project/scripts/reportScripts/report_figures.py --out /tmp/generated
diff /tmp/generated/numbers.txt project/report/generated/numbers.txt && echo "numbers reproduced"
```

The third command recomputes every table, plot and number of the report from
the raw CSVs (§5.4). To also rerun the solver on a few instances, see the
end of §5.2.

## 1. Requirements (Linux)

We ran the experiments on Ubuntu with Linux 6.8 (x86-64). Any recent Linux
distribution should work. The build needs:

| dependency | version | Ubuntu 24.04 package |
|---|---|---|
| GCC / G++ | ≥ 10 (or Clang ≥ 12) | `build-essential` |
| CMake | ≥ 3.16 | `cmake` |
| GNU Make | any | `make` |
| Python | ≥ 3.9 (3.7 for the build alone), with `venv` and `pip` | `python3 python3-venv python3-pip` |
| GMP | ≥ 6.3 | `libgmp-dev` (or let `--auto-download` build it) |
| Git, curl | any | `git curl` |

The build also needs MPFR, CaDiCaL, SymFPU, LibPoly and the Python module
`pyparsing` (and `tomli` with Python < 3.11). `./configure.sh --auto-download`
downloads and builds them, at the versions pinned by cvc5 1.4.1.

Versions we built and tested with (Ubuntu 24.04; the experiments ran on
Ubuntu with Linux 6.8.0, x86-64):

| tool or library | version | how it was installed |
|---|---|---|
| GCC | 13.3.0 | Ubuntu package |
| CMake | 3.28.3 | Ubuntu package |
| GNU Make | 4.3 | Ubuntu package |
| Python | 3.12.3 | Ubuntu package |
| GMP | 6.3.0 | Ubuntu package `libgmp-dev` |
| MPFR | 4.2.2 | `--auto-download` |
| CaDiCaL | rel-2.1.3-elevate | `--auto-download` |
| SymFPU | commit 40bdec00e99f | `--auto-download` |
| LibPoly | 0.2.1 | `--auto-download` |
| pyparsing | 3.1.1 | `--auto-download` (into the build's venv) |
| zstandard (benchmarks only) | latest from pip | `fetch_benchmarks.sh` |
| numpy, scipy, matplotlib (figures only) | see `requirements.txt` | pip |

The experiments also need:

- `bash` and `flock` (`util-linux`);
- about 2 GB of disk for the benchmarks;
- `zstandard`, installed automatically by `fetch_benchmarks.sh` into a
  virtual environment.

Regenerating the tables and figures needs Python ≥ 3.9 with the packages in
[`scripts/reportScripts/requirements.txt`](scripts/reportScripts/requirements.txt)
(numpy, scipy, matplotlib; we used Python 3.12).

```
sudo apt-get install -y build-essential cmake make git curl \
    python3 python3-venv python3-pip libgmp-dev
```

## 2. Build

From the repository root (the top directory of the archive):

```
./configure.sh unrestricted --name=build-release --auto-download   # optimized, used for all experiments
make -C build-release -j$(nproc)

./configure.sh debug --name=build-debug --auto-download          # assertions and unit tests
make -C build-debug -j$(nproc)
```

`unrestricted` is cvc5's optimized build (assertions off). Every experiment
used this build. The first build needs internet access for `--auto-download`
and takes about 30–60 minutes with 8 cores. §3 has a first command to try.

The experiments were run with the binary built from commit `1bdccedb1`
(recorded in every `results/*/*.setup.txt`). Later commits change only
comments, documentation and report files, not the solver's code.

## 3. Run the tool

All components are off by default. With no new option, cvc5 behaves exactly
like 1.4.1.

| option | component |
|---|---|
| `--arith-cube-test` | C1: the unit cube test |
| `--arith-cube-implied-eq` | C2: implied-equality detection |
| `--arith-cube-implied-eq-order=test-first\|detect-first` | when C2 runs (after a failed test, the default, or before the test) |
| `--arith-cube-eq-elim` | C3: eliminate equalities before the test |
| `--arith-cube-propagate-eq` | send implied equalities to cvc5 as lemmas when the test fails |
| `--arith-cube-propagate-eq-form=bound\|equality` | the form of these lemmas (default `bound`) |

The full pipeline of the report (C1+C2first+C3), with the test's statistics:

```
build-release/bin/cvc5 --arith-cube-test --arith-cube-implied-eq \
  --arith-cube-implied-eq-order=detect-first --arith-cube-eq-elim \
  --stats-internal test/regress/cli/regress0/arith/cube-test-paper-example.smt2 2>&1 \
  | grep -E '^(sat|unsat|unknown)$|cube::'
```

Add `--check-models` (sat) or `--check-proofs` (unsat) to have cvc5 verify an
answer. In a debug build, `-t arith::cube` traces what the test does.

## 4. Tests

```
build-debug/bin/test/unit/theory/arith_exact_simplex_white
build-debug/bin/test/unit/theory/arith_unit_cube_white
build-debug/bin/test/unit/theory/arith_equality_elimination_white
cd build-debug && ctest -R cube-test        # the 30 regressions
```

[`DESIGN.md`](DESIGN.md) §9 lists what each test checks. It also covers the
debug sweep over cvc5's arithmetic regressions with
`--check-models --check-proofs` and the mutation check
(`scripts/mutate.sh`, results in `results/mutation/`).

## 5. Reproduce the evaluation

### 5.1 Benchmarks

```
project/scripts/fetch_benchmarks.sh ~/cube-eq
```

This script:

1. downloads `QF_LIA.tar.zst` of the SMT-LIB 2024 release (Zenodo record
   11061097);
2. checks the archive's MD5;
3. extracts the five families: `dillig`, `slacks`, `CAV_2009_benchmarks`,
   `prime-cone` and `20180326-Bromberger` (1,900 files).

You don't need to run it separately: the experiment scripts call it the first
time.

The 1,900 variants with implied equalities (`+ie`, `+ie2`) are generated by
`scripts/make_implied_eq.py`. `scripts/reportScripts/prepare_report.py` uses
a fixed seed to decide which variant each file gets. The same release
therefore always gives the same 3,800 instances. `results/report_results/*.csv.files`
lists them as they were on our machine.

### 5.2 Main experiment (Tables 2–4, Figures 1–2)

There are six configurations, each with its own script. The scripts can run
at the same time.

| configuration | script | options |
|---|---|---|
| `B0` | `report_b0.sh` | none |
| `B0-nobrab` | `report_b0_nobrab.sh` | `--no-arith-brab` |
| `C1` | `report_c1.sh` | `--arith-cube-test` |
| `C1-nobrab` | `report_c1_nobrab.sh` | `--arith-cube-test --no-arith-brab` |
| `C1+C2first` | `report_c2first.sh` | C1 plus `--arith-cube-implied-eq --arith-cube-implied-eq-order=detect-first` |
| `C1+C2first+C3` | `report_c2first_c3.sh` | C1+C2first plus `--arith-cube-eq-elim` |

```
cd ~/cvc5      # the repository
project/scripts/reportScripts/report_all.sh build-release/bin/cvc5 ~/cube-eq   # all six in the background
# or one per terminal:
project/scripts/reportScripts/report_c1.sh build-release/bin/cvc5 ~/cube-eq
```

- **Settings:** 300 s timeout and 4,000 MB memory per run, one run at a
  time per configuration. The variables `TIMEOUT`, `MEM_MB` and `JOBS`
  change them.
- **Results:** each configuration writes
  `project/results/report_results/NAME.csv`, one row per instance with the
  answer, the times and every `cube::` statistic. It also writes
  `NAME.setup.txt` with the machine, options and start and end times. To
  write elsewhere, set `RESULTS=dir`, which you should do so that the
  committed data is kept.
- **Resuming:** an interrupted script resumes where it stopped.

On our machine, a 2.0 GHz Xeon E5-2620 running all six configurations at
once, each configuration took 1.3 to 4 days. B0-nobrab, the slowest, was
stopped after 3,244 instances.

To rerun only a few instances, give `run_bench.py` a short file list. For
example, the first 20 instances with the full pipeline (the instances, in
order, are in `WORKDIR/report_files.tsv` once `prepare_report.py` has run):

```
head -20 ~/cube-eq/report_files.tsv > /tmp/sample.tsv
python3 project/scripts/run_bench.py --binary build-release/bin/cvc5 \
  --file-list /tmp/sample.tsv --out /tmp/sample.csv --timeout 300 --mem-mb 4000 \
  --config "C1+C2first+C3=--arith-cube-test --arith-cube-implied-eq --arith-cube-implied-eq-order=detect-first --arith-cube-eq-elim"
```

Compare the `answer` column with the same rows of
`results/report_results/C1+C2first+C3.csv`.

### 5.3 Propagation experiment (Table 5)

`prepare_propagation.py` picks 247 instances from the C1+C2first+C3 results
(seed 1). These are:

- the 97 instances solved although the test failed with implied equalities;
- 150 of the timeouts.

The script needs the paths in that CSV to exist. On a new machine, rewrite
our paths first:

```
W=$HOME/cube-eq      # the WORKDIR of 5.2
sed "s|/home/lara/cube-eq|$W|g" project/results/report_results/C1+C2first+C3.csv > $W/report-C3.csv
for N in C1+C2first+C3-noprop C1+C2first+C3-prop-bound C1+C2first+C3-prop-eq; do
  REPORT=$W/report-C3.csv RESULTS=$W/prop_results \
    project/scripts/reportScripts/prop_run.sh $N build-release/bin/cvc5 $W
done
```

Each configuration runs 3 instances at a time (`JOBS`, default 3). The
timeout is passed to cvc5 as `--tlimit`, so runs that time out still report
their statistics. Each configuration took about 4.5 h. The chosen instances
are listed in `results/propagation_results/*.csv.files`.

### 5.4 Tables and figures

Every table, plot and number in the report's evaluation section comes from
the CSVs in `results/` and one script:

```
python3 -m venv ~/figs-venv && ~/figs-venv/bin/pip install -r project/scripts/reportScripts/requirements.txt
~/figs-venv/bin/python project/scripts/reportScripts/report_figures.py
```

It reads `results/report_results/` and `results/propagation_results/`
(change them with `--results` and `--prop`). It writes to
`report/generated/` (change it with `--out`):

| report | output of `report_figures.py` |
|---|---|
| soundness paragraph (wrong answers, disagreements, crashes, unknown status) | `numbers.txt`, "Soundness" |
| Table 2 (`tab:summary`): solved, PAR-2, speed-ups, Wilcoxon | `numbers.txt`, "Table 2" |
| Figure 1 (`fig:cactus`) and the "within 0.1 s / 1 s / 10 s" counts | `cactus.tex` (pgfplots data) and `numbers.txt`, "Figure 1" |
| Figure 2 (`fig:scatter`) and the "at least 2× faster/slower" counts | `scatter_trio.pdf` and `numbers.txt`, "Figure 2" |
| Table 3 (`tab:cube-stats`), the test's time and CPU share | `numbers.txt`, "Table 3" |
| gained/lost instances per family, the 350 instances nobody solves | `numbers.txt`, "Gained / lost" |
| Table 4 (`tab:brab`), on the 3,244 instances all six configurations ran | `numbers.txt`, "Table 4" |
| Table 5 (`tab:prop`) and the propagation paragraph | `numbers.txt`, "Table 5" |

The outputs computed from the committed data are in
[`report/generated/`](report/generated/).

- **Cactus plot:** the report's coordinates are a subset of the points in
  `cactus.tex`.
- **Scatter plot:** the report's Figure 2 was drawn from the same data as
  `scatter_trio.pdf`. The two differ only in styling.

Two other summaries are available:

- `scripts/reportScripts/report_stats.py` gives per-family tables, per-file
  side-by-side results, and solver statistics;
- `scripts/reportScripts/report_summary.sh` gives the per-family summary of
  `scripts/summarize.py`.

### 5.5 Notes on the data

- **Paths:** the CSVs contain the paths on our machine (`/home/lara/cube-eq/...`).
  The scripts identify instances by these paths, and the family is in its
  own column.
- **Unsolved runs:** `answer` is `none` for a run that hit the timeout
  (`timeout=True`). PAR-2 counts such runs as 600 s.
- **B0:** B0 is our binary with every new option off, not a separate build
  of cvc5 1.4.1. With the options off, the new code is never reached.
- **Earlier experiments:** some scripts and results are not part of the
  report. They are kept for completeness:
  - `scripts/eq_order_*.sh`, `prepare_eq_order.py`, `results/demoResults/`:
    a first comparison of B0, C1 and C2-first on 387 instances;
  - `scripts/propagation_experiment.sh`, `overhead_experiment.sh`,
    `report_experiments.py`: an earlier design of the propagation and
    overhead experiments, which the report does not use (its propagation
    experiment is the one in 5.3);
  - `results/sample30-t60/`: the first 150-file sample, 60 s;
  - `results/mutation/`: the mutation check.

## 6. Report

The report is submitted as a PDF together with this archive. Its LaTeX
source is not part of the artifact. Every table, plot and number of its
evaluation section is computed from the raw data by `report_figures.py`
(§5.4), and `report/generated/` holds that script's outputs.

## 7. Packing the artifact

```
git archive --format=tar.gz --prefix=cube-test-artifact/ -o cube-test-artifact.tar.gz HEAD
```

This packs every file of the last commit (the cvc5 sources with our changes,
the tests and all of `project/`). Build directories, benchmarks and untracked
files are not included. The archive unpacks into `cube-test-artifact/`, which
is the repository root used by every command above.
