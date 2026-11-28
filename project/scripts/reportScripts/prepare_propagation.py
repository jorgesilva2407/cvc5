"""Choose the instances of the propagation experiment from the results of the
report experiment (configuration C1+C2first+C3), where propagating the
implied equalities can make a difference.

usage: prepare_propagation.py REPORT_CSV WORKDIR [--failed N] [--timeouts N]

With C1+C2first+C3, the implied equalities are only sent when the test fails
(and C2 found some): a test that succeeds ends the search, and the test is
not run again. So only these instances are taken:

REPORT_CSV is e.g. project/results/report_results/C1+C2first+C3.csv. Writes
WORKDIR/prop_files.tsv (lines "FAMILY<TAB>PATH", read by run_bench.py with
--file-list), with two groups. N = 0 takes all of a group; otherwise N are
drawn per family in proportion to its size, with seed SEED, so every
configuration gets the same instances. Defaults: all failed, 150 timeouts.
  failed    solved instances on which the test failed at least once
            (cube.calls > cube.success) and C2 found implied equalities, so
            the lemmas would have been sent;
  timeouts  instances that timed out: the only ones where propagation could
            solve something new. The report run has no statistics for them
            (cvc5 was killed), so they are drawn at random; in the solved
            ones, the test failed whenever it was called more than once.
The paths are those of the CSV, so this is run on the machine of the report
run; instances whose file is missing are left out (and counted).
"""
import argparse
import csv
import os
import random
import sys
from collections import defaultdict

SEED = 1
TIMEOUT = 300


def stratified(rows, n, rng):
    """n rows, drawn per family in proportion to its size (at least one
    per family while n allows)."""
    if n >= len(rows):
        return rows
    by_family = defaultdict(list)
    for r in rows:
        by_family[r["family"]].append(r)
    quota = {f: max(1, round(n * len(rs) / len(rows)))
             for f, rs in by_family.items()}
    while sum(quota.values()) > n:  # rounding: take from the largest
        quota[max(quota, key=quota.get)] -= 1
    chosen = []
    for f in sorted(by_family):
        rs = sorted(by_family[f], key=lambda r: r["file"])
        chosen += rng.sample(rs, min(quota[f], len(rs)))
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("report_csv")
    ap.add_argument("work")
    ap.add_argument("--failed", type=int, default=0)
    ap.add_argument("--timeouts", type=int, default=150)
    args = ap.parse_args()
    with open(args.report_csv) as fh:
        rows = list(csv.DictReader(fh))
    missing = [r for r in rows if not os.path.exists(r["file"])]
    rows = [r for r in rows if os.path.exists(r["file"])]
    if not rows:
        sys.exit(f"none of the files of {args.report_csv} exists here; run "
                 "this on the machine of the report run")
    solved = [r for r in rows if r["answer"] in ("sat", "unsat")]
    groups = {
        "failed": [r for r in solved
                   if int(r["cube.calls"]) > int(r["cube.success"])
                   and int(r["cube.impliedEq.found"]) > 0],
        "timeouts": [r for r in rows if r["timeout"] == "True"],
    }
    rng = random.Random(SEED)
    out, hours = [], 0.0
    for name, n in [("failed", args.failed), ("timeouts", args.timeouts)]:
        chosen = stratified(groups[name], n or len(groups[name]), rng)
        t = sum(float(r["wall_s"]) if name != "timeouts" else TIMEOUT
                for r in chosen) / 3600
        hours += t
        fams = defaultdict(int)
        for r in chosen:
            fams[r["family"]] += 1
        print(f"{name}: {len(chosen)} of {len(groups[name])} "
              f"(about {t:.1f} h in the report run)")
        for f in sorted(fams):
            print(f"    {f}: {fams[f]}")
        out += chosen
    path = os.path.join(args.work, "prop_files.tsv")
    os.makedirs(args.work, exist_ok=True)
    with open(path, "w") as fh:
        fh.writelines(f"{r['family']}\t{r['file']}\n" for r in out)
    if missing:
        print(f"left out {len(missing)} instances whose file is missing")
    print(f"{len(out)} instances in {path}; about {hours:.1f} h per "
          "configuration with one job (divide by JOBS)")


if __name__ == "__main__":
    main()
