# Results

Raw results of the experiments in the report.

- `report_results/`: the main experiment (6 configurations, 3,800 instances).
  Tables 2-4 and Figures 1-2 come from here.
- `propagation_results/`: the propagation experiment (3 configurations, 247
  instances). Table 5 comes from here.
- `mutation/`: the mutation check of the tests.

`scripts/reportScripts/report_figures.py` reads these files and recomputes the
tables, plots and numbers of the report.

## Files

For each configuration there are three files, written by `run_bench.py`:

- `NAME.csv`: one line per instance.
- `NAME.csv.files`: the instances, in the order they were run.
- `NAME.setup.txt`: options, cvc5 commit, timeout, memory limit and machine.

`stats_summary.txt` and `per_file.csv` are summaries made by
`report_stats.py`: correctness checks, solved instances and PAR-2 per
family, and all configurations side by side for each instance.

## Columns of NAME.csv

- `family`, `file`: the family (`+ie` / `+ie2` are the variants) and the path
  on our machine.
- `answer`: `sat`, `unsat`, or `none` when the run timed out.
- `expected`: the status written in the file (`unknown` if there is none).
- `wall_s`, `cpu_s`, `maxrss_kb`: wall time, CPU time and peak memory.
- `cube.*`: statistics of the test (calls, successes, why it was skipped or
  failed, time). `cube.impliedEq.*` are for C2 and `cube.eqElim.*` for C3.
- `x.*` (propagation only): other solver statistics such as lemmas and
  branches.
- `stats`: the same statistics as JSON.

## Notes

- In the main experiment a run that timed out was killed, so it has no
  statistics. In the propagation experiment cvc5 stopped itself
  (`--tlimit`), so those runs have them.
- B0-nobrab has only 3,244 lines because it had not finished by the deadline.
- PAR-2 counts an unsolved instance as 600 s (twice the timeout).
- The `file` column holds each instance's path on our machine
  (`/home/lara/cube-eq/...`). This only matters when rerunning the
  propagation experiment; the "Propagation experiment" section of
  `../README.md` has a one-line command that adapts it.
- Everything here was run with the binary from commit `1bdccedb1`.
