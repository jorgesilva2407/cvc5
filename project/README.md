# The unit cube test in cvc5

Course project for DCC831/DCC071 (UFMG), by Lara Amélia Maia de Freitas and
Jorge Augusto de Lima e Silva.

We implemented in cvc5 1.4.1 the unit cube test of Bromberger and Weidenbach
(IJCAR 2016), the detection of implied equalities (their Lemma 6), the
elimination of equalities, and, as an addition of ours, the propagation of
implied equalities to cvc5 as lemmas. This folder has the scripts and raw
data of our evaluation. The report is submitted as a PDF together with this
archive.

Where things are:

- `src/theory/arith/linear/cube/`: the new code (`exact_simplex`,
  `unit_cube`, `equality_elimination`).
- `src/theory/arith/linear/theory_arith_private.{h,cpp}`: how it is called
  from cvc5 (`unitCubeTest` and the `cube*` functions, called from
  `postCheck`). The options are in `src/options/arith_options.toml`.
- `test/unit/theory/arith_{exact_simplex,unit_cube,equality_elimination}_white.cpp`:
  30 unit tests.
- `test/regress/cli/regress0/arith/cube-test-*.smt2`: 30 regressions.
- `project/scripts/`: the experiment scripts (see `scripts/README.md`).
- `project/results/`: the raw results (see `results/README.md`).
- `project/report/generated/`: the report's tables, plots and numbers,
  recomputed from the raw results.

The code is on the branch `cube-test-v2`, which starts from the `cvc5-1.4.1`
tag, so `git diff cvc5-1.4.1 -- src test` shows all our changes to cvc5.

## Quick check

The full experiments take days. To check the artifact in about an hour
(mostly the build), from the top folder of the archive:

```
./configure.sh unrestricted --name=build-release --auto-download && make -C build-release -j$(nproc)
python3 -m venv ~/figs-venv && ~/figs-venv/bin/pip install -r project/scripts/reportScripts/requirements.txt
~/figs-venv/bin/python project/scripts/reportScripts/report_figures.py --out /tmp/generated
diff /tmp/generated/numbers.txt project/report/generated/numbers.txt && echo "numbers reproduced"
```

The third command recomputes all the numbers of the report from the raw
results. To run the solver on a few instances, see "Main experiment" below.

## Requirements

Linux, x86-64. We used Ubuntu 24.04 to build and test, and Ubuntu with Linux
6.8 for the experiments. On Ubuntu:

```
sudo apt-get install -y build-essential cmake make git curl \
    python3 python3-venv python3-pip libgmp-dev
```

Minimum versions: GCC 10 (or Clang 12), CMake 3.16, Python 3.9, GMP 6.3. The
other libraries (MPFR, CaDiCaL, SymFPU, LibPoly) and the Python module
`pyparsing` are downloaded and built by `./configure.sh --auto-download`, at
the versions cvc5 1.4.1 pins.

The versions we used:

| | version |
|---|---|
| GCC | 13.3.0 |
| CMake | 3.28.3 |
| GNU Make | 4.3 |
| Python | 3.12.3 |
| GMP | 6.3.0 (`libgmp-dev`) |
| MPFR | 4.2.2 |
| CaDiCaL | rel-2.1.3-elevate |
| SymFPU | commit 40bdec00e99f |
| LibPoly | 0.2.1 |
| pyparsing | 3.1.1 |

For the experiments you also need `bash`, `flock` (from `util-linux`) and
about 2 GB of disk for the benchmarks. `fetch_benchmarks.sh` installs the
Python package `zstandard` into a virtual environment by itself. The figures
need the packages in `scripts/reportScripts/requirements.txt` (numpy, scipy,
matplotlib).

## Build

From the top folder:

```
./configure.sh unrestricted --name=build-release --auto-download
make -C build-release -j$(nproc)

./configure.sh debug --name=build-debug --auto-download     # only for the tests
make -C build-debug -j$(nproc)
```

`unrestricted` is cvc5's optimized build, and it is the one we used for all
experiments. The first build needs internet (for `--auto-download`) and takes
30 to 60 minutes with 8 cores.

The results were produced with the binary built from commit `1bdccedb1` (it
is written in each `results/*/*.setup.txt`). The commits after it only change
comments, documentation and report files.

## Running cvc5 with the test

Everything is off by default, and without the new options cvc5 behaves like
1.4.1. The options are:

- `--arith-cube-test`: the unit cube test (C1).
- `--arith-cube-implied-eq`: detection of implied equalities (C2).
- `--arith-cube-implied-eq-order=test-first|detect-first`: run C2 after a
  failed test (default) or before the test.
- `--arith-cube-eq-elim`: eliminate the equalities before the test (C3).
- `--arith-cube-propagate-eq`: when the test fails, send the implied
  equalities to cvc5 as lemmas.
- `--arith-cube-propagate-eq-form=bound|equality`: the form of these lemmas
  (default `bound`).

Example with the full pipeline used in the report (C1+C2first+C3), printing
the answer and the test's statistics:

```
build-release/bin/cvc5 --arith-cube-test --arith-cube-implied-eq \
  --arith-cube-implied-eq-order=detect-first --arith-cube-eq-elim \
  --stats-internal test/regress/cli/regress0/arith/cube-test-paper-example.smt2 2>&1 \
  | grep -E '^(sat|unsat|unknown)$|cube::'
```

`--check-models` (for sat) and `--check-proofs` (for unsat) make cvc5 check
its answer. In the debug build, `-t arith::cube` prints what the test does.

## Tests

In the debug build:

```
build-debug/bin/test/unit/theory/arith_exact_simplex_white
build-debug/bin/test/unit/theory/arith_unit_cube_white
build-debug/bin/test/unit/theory/arith_equality_elimination_white
cd build-debug && ctest -R cube-test        # the 30 regressions
```

- `arith_exact_simplex_white` (9 tests): feasible and infeasible systems,
  strict bounds, the explanations (checked to be real Farkas conflicts), the
  pivot limit, and random systems.
- `arith_unit_cube_white` (11 tests): the shifts, the paper's example,
  equalities and no room for a cube, implied equalities, the pivot limit, and
  random tests (a cube that fits is found, every point found is a solution,
  the implied equalities found are real).
- `arith_equality_elimination_white` (10 tests): unit coefficients,
  decomposition with fresh variables, the cases without integer solutions,
  the step limit, and 200 random systems compared with brute force.
- The regressions are small SMT-LIB files, one per situation (the test
  succeeds, is skipped, finds no room, implied equalities, elimination,
  disequalities, unsat problems, propagation, ...). Most also check the
  statistics and use `--check-models`.

We also ran cvc5's own arithmetic regressions in the debug build with all
the new options and `--check-models --check-proofs`, and compared the answers
with plain cvc5: no different answer, failed check or assertion.

Finally, a mutation check: `scripts/testing/mutate.sh` puts one bug at a time
in the code (wrong shift, rounding down, skipping the disequality check, a
missing bound in an explanation, ...) and runs the tests. All 6 bugs were
caught. This was done before C3 existed; the output is in
`results/mutation/summary.txt`.

## Reproducing the experiments

### Benchmarks

```
project/scripts/fetch_benchmarks.sh ~/cube-eq
```

This downloads `QF_LIA.tar.zst` of the SMT-LIB 2024 release (Zenodo record
11061097), checks its MD5 and extracts the five families we use (`dillig`,
`slacks`, `CAV_2009_benchmarks`, `prime-cone`, `20180326-Bromberger`; 1,900
files). The experiment scripts call it themselves the first time, so you do
not need to run it.

`scripts/make_implied_eq.py` builds the 1,900 variants with implied
equalities (`+ie`, `+ie2`), and `scripts/reportScripts/prepare_report.py`
chooses, with a fixed seed, which variant each file gets. So the same release
always gives the same 3,800 instances. The list we used is in
`results/report_results/*.csv.files`.

### Main experiment (Tables 2-4, Figures 1-2)

Six configurations, one script each:

| configuration | script | options |
|---|---|---|
| `B0` | `report_b0.sh` | none |
| `B0-nobrab` | `report_b0_nobrab.sh` | `--no-arith-brab` |
| `C1` | `report_c1.sh` | `--arith-cube-test` |
| `C1-nobrab` | `report_c1_nobrab.sh` | `--arith-cube-test --no-arith-brab` |
| `C1+C2first` | `report_c2first.sh` | C1 plus `--arith-cube-implied-eq --arith-cube-implied-eq-order=detect-first` |
| `C1+C2first+C3` | `report_c2first_c3.sh` | C1+C2first plus `--arith-cube-eq-elim` |

```
cd ~/cvc5      # the top folder
project/scripts/reportScripts/report_all.sh build-release/bin/cvc5 ~/cube-eq   # all six in the background
# or one per terminal, e.g.
project/scripts/reportScripts/report_c1.sh build-release/bin/cvc5 ~/cube-eq
```

Each run has a 300 s timeout and 4,000 MB of memory, and each configuration
runs one instance at a time (change this with `TIMEOUT`, `MEM_MB` and `JOBS`).
Each configuration writes `project/results/report_results/NAME.csv` and
`NAME.setup.txt`; set `RESULTS=dir` to write somewhere else and keep our
results. A stopped script continues where it stopped.

On our machine (a 2.0 GHz Xeon E5-2620, all six at once) each configuration
took between 1.3 and 4 days. B0-nobrab, the slowest, was stopped after 3,244
instances.

To run only a few instances, e.g. the first 20 with the full pipeline
(`report_files.tsv` is written by `prepare_report.py`):

```
head -20 ~/cube-eq/report_files.tsv > /tmp/sample.tsv
python3 project/scripts/run_bench.py --binary build-release/bin/cvc5 \
  --file-list /tmp/sample.tsv --out /tmp/sample.csv --timeout 300 --mem-mb 4000 \
  --config "C1+C2first+C3=--arith-cube-test --arith-cube-implied-eq --arith-cube-implied-eq-order=detect-first --arith-cube-eq-elim"
```

and compare the `answer` column with the same lines of
`results/report_results/C1+C2first+C3.csv`.

### Propagation experiment (Table 5)

`prepare_propagation.py` picks 247 instances from the C1+C2first+C3 results
(seed 1): the 97 solved although the test failed with implied equalities,
and 150 of the timeouts. It reads the paths in that CSV, which are the ones
on our machine, so on another machine change them first (the `sed` line):

```
W=$HOME/cube-eq      # the folder used for the main experiment
sed "s|/home/lara/cube-eq|$W|g" project/results/report_results/C1+C2first+C3.csv > $W/report-C3.csv
for N in C1+C2first+C3-noprop C1+C2first+C3-prop-bound C1+C2first+C3-prop-eq; do
  REPORT=$W/report-C3.csv RESULTS=$W/prop_results \
    project/scripts/reportScripts/prop_run.sh $N build-release/bin/cvc5 $W
done
```

Each configuration runs 3 instances at a time (`JOBS`) and took about 4.5
hours. Here cvc5 gets the timeout itself (`--tlimit`), so runs that time out
still have statistics. The 247 instances are listed in
`results/propagation_results/*.csv.files`.

### Tables and figures

All tables, plots and numbers of the report's evaluation come from the CSVs
in `results/` and one script:

```
python3 -m venv ~/figs-venv && ~/figs-venv/bin/pip install -r project/scripts/reportScripts/requirements.txt
~/figs-venv/bin/python project/scripts/reportScripts/report_figures.py
```

It writes to `report/generated/` (`--out` changes this; `--results` and
`--prop` change where it reads from). What is where:

| in the report | in `report/generated/` |
|---|---|
| soundness paragraph | `numbers.txt`, "Soundness" |
| Table 2: solved, PAR-2, speed-ups | `numbers.txt`, "Table 2" |
| Figure 1 (cactus plot) and the counts within 0.1 / 1 / 10 s | `cactus.tex` and `numbers.txt`, "Figure 1" |
| Figure 2 (scatter plots) and the 2x faster/slower counts | `scatter_trio.pdf` and `numbers.txt`, "Figure 2" |
| Table 3: statistics of the test | `numbers.txt`, "Table 3" |
| instances gained and lost, the 350 nobody solves | `numbers.txt`, "Gained / lost" |
| Table 4: with and without brab | `numbers.txt`, "Table 4" |
| Table 5: propagation | `numbers.txt`, "Table 5" |

The files there now were computed from our results. The cactus plot in the
report uses part of the points in `cactus.tex`, and its Figure 2 differs from
`scatter_trio.pdf` only in style.

`report_stats.py` and `report_summary.sh` (also in `reportScripts/`) give
other summaries: per family, per file, and solver statistics.

### About the data

- An unsolved run has `answer` = `none`, and PAR-2 counts it as 600 s.
- B0 is our binary with all new options off, not a separate build of cvc5
  1.4.1. With the options off our code is never reached.
- `results/README.md` explains the files and columns.

## Making the archive

```
git archive --format=tar.gz --prefix=cube-test-artifact/ -o cube-test-artifact.tar.gz HEAD
```

This packs the files of the last commit: the cvc5 sources with our changes,
the tests and `project/`. Build folders, benchmarks and files not in git are
left out. The archive unpacks into `cube-test-artifact/`, which is the top
folder used by the commands above.
