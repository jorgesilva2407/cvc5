"""Summary of the report experiment: per family and configuration, and per file.

usage: report_stats.py [RESULTS_DIR] [--configs B0,C1,...]

RESULTS_DIR defaults to project/results/report_results. Reads CONFIG.csv for
each configuration of --configs found there (default: those of the report
experiment, or else every CSV of RESULTS_DIR, e.g. for
propagation_results) and writes
  RESULTS_DIR/stats_summary.txt   the tables below (also printed);
  RESULTS_DIR/per_file.csv        one row per instance, with the answer, the
                                  time and the main cube statistics of each
                                  configuration side by side.

Tables:
  - correctness: answers that differ from the :status of the file, from
    plain cvc5 (B0) or between configurations, and runs that ended without
    an answer before the timeout (crashes, out of memory);
  - per configuration: solved (sat/unsat), timeouts, PAR-2, time on the
    instances solved by every complete configuration;
  - per family x configuration: solved/run, PAR-2 and total cube statistics;
  - the solver statistics (x.* columns, with run_bench.py --extra-stats)
    per family, and on the instances solved by every configuration;
  - gained and lost instances against B0 (or the first configuration).
A configuration with fewer rows than the others is marked "(partial)": its
totals cover only the instances it ran.
"""
import argparse
import csv
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RESULTS = os.path.normpath(
    os.path.join(HERE, "..", "..", "results", "report_results"))
ORDER = ["B0", "B0-nobrab", "C1", "C1-nobrab", "C1+C2first", "C1+C2first+C3"]
TIMEOUT = 300
# statistics summed per family (CSV column -> short name)
STATS = [("cube.calls", "calls"), ("cube.success", "succ"),
         ("cube.skippedEquality", "skipEq"),
         ("cube.skippedImpliedEquality", "skipIEq"),
         ("cube.shiftedInfeasible", "shInf"),
         ("cube.impliedEq.found", "ieFound"),
         ("cube.eqElim.equalities", "elimEq"),
         ("cube.impliedEq.propagated", "propag")]
PER_FILE_STATS = ["cube.calls", "cube.success", "cube.impliedEq.found",
                  "cube.eqElim.equalities"]


def solved(r):
    return r["answer"] in ("sat", "unsat")


def wall(r):
    return float(r["wall_s"]) if solved(r) else 2 * TIMEOUT


def load(results, configs):
    data = {}
    for c in configs:
        path = os.path.join(results, c + ".csv")
        if os.path.exists(path):
            with open(path) as fh:
                data[c] = {(r["family"], r["file"]): r
                           for r in csv.DictReader(fh)}
    return data


def family_order(f):
    return (f.split("+")[0], f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="?", default=DEFAULT_RESULTS)
    ap.add_argument("--configs")
    args = ap.parse_args()
    if args.configs:
        names = args.configs.split(",")
    else:
        names = [c for c in ORDER
                 if os.path.exists(os.path.join(args.results, c + ".csv"))]
        names = names or sorted(
            f[:-4] for f in os.listdir(args.results)
            if f.endswith(".csv") and f != "per_file.csv")
    D = load(args.results, names)
    if not D:
        raise SystemExit(f"no CSV of {args.configs} in {args.results}")
    configs = list(D)
    keys = sorted(set().union(*D.values()),
                  key=lambda k: (family_order(k[0]), k[1]))
    n_max = max(len(D[c]) for c in configs)
    complete = [c for c in configs if len(D[c]) == n_max]
    label = {c: c + ("" if c in complete else " (partial)") for c in configs}
    families = sorted({k[0] for k in keys}, key=family_order)
    out = []
    p = out.append

    # correctness
    p("== Correctness ==")
    base = D.get("B0")
    for c in configs:
        rs = D[c]
        wrong = [k for k, r in rs.items() if solved(r)
                 and r["expected"] != "unknown" and r["answer"] != r["expected"]]
        vs_b0 = ([k for k, r in rs.items() if k in base and solved(r)
                  and solved(base[k]) and r["answer"] != base[k]["answer"]]
                 if base and c != "B0" else [])
        crash = [k for k, r in rs.items() if not solved(r)
                 and (r["timeout"] != "True" or float(r["wall_s"]) < TIMEOUT - 5)]
        p(f"{label[c]:26s} wrong vs :status {len(wrong):3d}   "
          f"differs from B0 {len(vs_b0):3d}   no answer before timeout "
          f"{len(crash):3d}")
        for k in wrong + vs_b0 + crash:
            p(f"    {k[1]}  answer={rs[k]['answer']} "
              f"expected={rs[k]['expected']} rc={rs[k]['returncode']}")
    disagree = [k for k in keys
                if len({D[c][k]["answer"] for c in configs
                        if k in D[c] and solved(D[c][k])}) > 1]
    p(f"instances where two configurations disagree: {len(disagree)}")
    for k in disagree:
        p(f"    {k[1]}  " + " ".join(f"{c}={D[c][k]['answer']}"
                                     for c in configs if k in D[c]))
    unchecked = [k for k in keys
                 if all(k in D[c] and D[c][k]["expected"] == "unknown"
                        for c in configs if k in D[c])
                 and not (base and k in base and solved(base[k]))
                 and any(k in D[c] and solved(D[c][k]) for c in configs)]
    p(f"solved, status unknown and not solved by B0 (unchecked): "
      f"{len(unchecked)}")
    for k in unchecked:
        p(f"    {k[1]}  " + " ".join(f"{c}={D[c][k]['answer']}"
                                     for c in configs
                                     if k in D[c] and solved(D[c][k])))

    # per configuration
    common = [k for k in keys if all(solved(D[c][k]) for c in complete)]
    p("")
    p(f"== Per configuration (PAR-2: timeout counts {2 * TIMEOUT} s; "
      f"'common' = {len(common)} instances solved by every complete "
      f"configuration) ==")
    p(f"{'config':26s}{'run':>6s}{'solved':>8s}{'sat':>6s}{'unsat':>7s}"
      f"{'TO':>6s}{'PAR-2 h':>9s}{'common s':>10s}")
    for c in configs:
        rs = list(D[c].values())
        s = [r for r in rs if solved(r)]
        com = (f"{sum(float(D[c][k]['wall_s']) for k in common):10.0f}"
               if c in complete else f"{'-':>10s}")
        p(f"{label[c]:26s}{len(rs):6d}{len(s):8d}"
          f"{sum(r['answer'] == 'sat' for r in s):6d}"
          f"{sum(r['answer'] == 'unsat' for r in s):7d}"
          f"{len(rs) - len(s):6d}{sum(map(wall, rs)) / 3600:9.1f}{com}")

    # per family x configuration
    p("")
    p("== Per family: solved/run and PAR-2 (h) ==")
    p(f"{'family':26s}{'n':>5s}" + "".join(f"{c:>18s}" for c in configs))
    for f in families + ["TOTAL"]:
        ks = [k for k in keys if f in ("TOTAL", k[0])]
        cells = []
        for c in configs:
            rs = [D[c][k] for k in ks if k in D[c]]
            cells.append(f"{sum(map(solved, rs)):>6d}/{len(rs):<4d}"
                         f"{sum(map(wall, rs)) / 3600:6.1f}h" if rs
                         else f"{'-':>18s}")
        p(f"{f:26s}{len(ks):5d}" + "".join(f"{x:>18s}" for x in cells))

    p("")
    p("== Per family: cube statistics (sums over the instances) ==")
    for c in configs:
        if not any(int(r["cube.calls"]) for r in D[c].values()):
            continue
        p(f"-- {label[c]}")
        p(f"{'family':26s}" + "".join(f"{n:>9s}" for _, n in STATS)
          + f"{'cube ms':>10s}{'ie ms':>9s}{'elim ms':>9s}")
        for f in families + ["TOTAL"]:
            rs = [r for k, r in D[c].items() if f in ("TOTAL", k[0])]
            if not rs:
                continue
            tot = lambda col: sum(int(r[col]) for r in rs)  # noqa: E731
            p(f"{f:26s}" + "".join(f"{tot(col):9d}" for col, _ in STATS)
              + f"{tot('cube.time_ms'):10d}{tot('cube.impliedEq.time_ms'):9d}"
              f"{tot('cube.eqElim.time_ms'):9d}")

    # solver statistics (run_bench.py --extra-stats)
    xcols = [col for col in next(iter(D[configs[0]].values()))
             if col.startswith("x.")]
    if xcols:
        short = {col: col.split(".")[-1] if "dio" not in col
                 else "dio." + col.split(".")[-1] for col in xcols}
        short = {col: n.replace("externalBranchAndBounds", "branches")
                 .replace("notify_new_decision", "decisions")
                 for col, n in short.items()}
        p("")
        p("== Solver statistics (sums; timeouts included, they stop with "
          "--tlimit) ==")
        for title, ks in [("all instances", keys),
                          (f"the {len(common)} instances solved by every "
                           "complete configuration", common)]:
            p(f"-- {title}")
            p(f"{'config':26s}" + "".join(f"{short[c]:>15s}" for c in xcols))
            for c in configs:
                rs = [D[c][k] for k in ks if k in D[c]]
                p(f"{label[c]:26s}"
                  + "".join(f"{sum(int(r[x]) for r in rs):15d}" for x in xcols))
        for c in configs:
            p(f"-- per family, {label[c]}")
            p(f"{'family':26s}" + "".join(f"{short[x]:>15s}" for x in xcols))
            for f in families:
                rs = [r for k, r in D[c].items() if k[0] == f]
                p(f"{f:26s}"
                  + "".join(f"{sum(int(r[x]) for r in rs):15d}" for x in xcols))

    # gained / lost
    if not base and len(configs) > 1:
        base = D[configs[0]]
    if base:
        b0 = "B0" if "B0" in D else configs[0]
        p("")
        p(f"== Against {b0}: solved only by the configuration / only by {b0} ==")
        for c in configs:
            if c == b0:
                continue
            ks = [k for k in D[c] if k in base]
            gained = Counter(k[0] for k in ks
                             if solved(D[c][k]) and not solved(base[k]))
            lost = Counter(k[0] for k in ks
                           if not solved(D[c][k]) and solved(base[k]))
            p(f"{label[c]:26s} gained {sum(gained.values()):4d}  "
              f"lost {sum(lost.values()):4d}")
            for f in families:
                if gained[f] or lost[f]:
                    p(f"    {f:24s} +{gained[f]:<4d} -{lost[f]}")

    text = "\n".join(out) + "\n"
    print(text, end="")
    with open(os.path.join(args.results, "stats_summary.txt"), "w") as fh:
        fh.write(text)

    # per file
    path = os.path.join(args.results, "per_file.csv")
    short = {col: col.replace("cube.", "") for col in PER_FILE_STATS}
    header = ["family", "file", "expected"]
    for c in configs:
        header += [f"{c}:answer", f"{c}:wall_s"] + \
                  [f"{c}:{short[col]}" for col in PER_FILE_STATS]
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for k in keys:
            exp = next(D[c][k]["expected"] for c in configs if k in D[c])
            row = [k[0], k[1], exp]
            for c in configs:
                r = D[c].get(k)
                row += ([r["answer"], r["wall_s"]]
                        + [r[col] for col in PER_FILE_STATS]
                        if r else [""] * (2 + len(PER_FILE_STATS)))
            w.writerow(row)
    print(f"wrote {os.path.join(args.results, 'stats_summary.txt')} and {path}")


if __name__ == "__main__":
    main()
