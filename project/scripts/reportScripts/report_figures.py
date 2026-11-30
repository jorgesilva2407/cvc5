"""Every table, plot and number of the evaluation section of the report.

usage: report_figures.py [--results DIR] [--prop DIR] [--out DIR]

Reads the raw results of the report experiment (--results, default
project/results/report_results: one CSV per configuration, written by
report_run.sh) and of the propagation experiment (--prop, default
project/results/propagation_results, written by prop_run.sh), and writes to
--out (default project/report/generated):

  numbers.txt         Tables 2 (tab:summary), 3 (tab:cube-stats),
                      4 (tab:brab) and 5 (tab:prop), and every other number
                      quoted in the text of the evaluation (also printed);
  cactus.tex          the pgfplots \\addplot commands of Figure 1
                      (fig:cactus), one point per distinct solving time;
  scatter_trio.pdf    Figure 2 (fig:scatter), needs matplotlib.

Requirements: Python >= 3.9; scipy (Wilcoxon test of Table 2) and matplotlib
(Figure 2), see requirements.txt. Without them, the corresponding parts are
skipped with a message and everything else is still written.

Definitions (as in the report):
  - an instance is solved if the answer is sat or unsat; its time is the
    wall time, and 2 x 300 s for an unsolved one (PAR-2);
  - a variant is an instance of a family ending in +ie or +ie2;
  - speed-up of X -> Y: geometric mean of time(X) / time(Y) over the
    instances both solve; Wilcoxon signed-rank test on the same pairs;
  - in the scatter plots, an instance is "at least 2x faster" if its PAR-2
    time ratio is at least 2 (unsolved instances count as 600 s).
"""
import argparse
import csv
import math
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.normpath(os.path.join(HERE, "..", ".."))
TIMEOUT = 300
PAR2 = 2 * TIMEOUT
CONFIGS = ["B0", "B0-nobrab", "C1", "C1-nobrab", "C1+C2first",
           "C1+C2first+C3"]
C3 = "C1+C2first+C3"
FAMILIES = ["dillig", "slacks", "CAV_2009_benchmarks", "20180326-Bromberger",
            "prime-cone"]
SHORT = {"dillig": "dillig", "slacks": "slacks",
         "CAV_2009_benchmarks": "CAV2009",
         "20180326-Bromberger": "Bromberger", "prime-cone": "prime-cone"}

OUT = []


def say(*args):
    line = " ".join(str(a) for a in args)
    OUT.append(line)
    print(line)


# ---------------------------------------------------------------- loading

def load(path):
    """{file: row} of one configuration's CSV."""
    with open(path, newline="") as fh:
        return {r["file"]: r for r in csv.DictReader(fh)}


def solved(r):
    return r["answer"] in ("sat", "unsat")


def t(r):
    """PAR-2 time of a run."""
    return float(r["wall_s"]) if solved(r) else PAR2


def base_family(r):
    return r["family"].replace("+ie2", "").replace("+ie", "")


def is_variant(r):
    return r["family"] != base_family(r)


def num(r, col):
    v = r.get(col, "")
    return float(v) if v not in ("", None) else 0.0


def gmean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def wilcoxon_p(xs, ys):
    try:
        from scipy.stats import wilcoxon
    except ImportError:
        return None
    if all(x == y for x, y in zip(xs, ys)):
        return 1.0
    return wilcoxon(xs, ys).pvalue


def fmt(x):
    return f"{x:,.0f}"


# ---------------------------------------------------------------- checks

def soundness(data, files):
    say("== Soundness")
    wrong = disagree = crashes = 0
    unknown_status = set()
    for f in files:
        answers = set()
        for c, d in data.items():
            r = d.get(f)
            if r is None:
                continue
            if solved(r):
                answers.add(r["answer"])
                if r["expected"] in ("sat", "unsat") and r["answer"] != r["expected"]:
                    wrong += 1
            elif r["timeout"] != "True":
                crashes += 1
        if len(answers) > 1:
            disagree += 1
        r0 = data["B0"][f]
        if r0["expected"] not in ("sat", "unsat"):
            unknown_status.add((f, len(answers) > 0))
    say(f"answers contradicting the SMT-LIB status: {wrong}")
    say(f"instances on which two configurations disagree: {disagree}")
    say(f"runs without an answer that did not reach the timeout: {crashes}")
    say(f"instances without a known status: {len(unknown_status)}, "
        f"solved by some configuration: {sum(s for _, s in unknown_status)}")
    say()


# ---------------------------------------------------------------- Table 2

def speedup(data, x, y, files):
    pairs = [(float(data[x][f]["wall_s"]), float(data[y][f]["wall_s"]))
             for f in files if solved(data[x][f]) and solved(data[y][f])]
    s = gmean([a / b for a, b in pairs])
    p = wilcoxon_p([a for a, _ in pairs], [b for _, b in pairs])
    ns = "" if p is None else (" (n.s.)" if p >= 0.05 else "")
    pstr = "" if p is None else f" p={p:.2g}"
    return f"{s:.2f}x{ns}", pstr


def table_summary(data, files):
    say("== Table 2 (tab:summary): solved, PAR-2 (s), speed-up; C3 = C1+C2first+C3")
    trio = ["B0", "C1", C3]
    groups = [(SHORT[fam], [f for f in files if base_family(data["B0"][f]) == fam
                            and not is_variant(data["B0"][f])]) for fam in FAMILIES]
    groups += [(SHORT[fam] + " +ie/+ie2",
                [f for f in files if base_family(data["B0"][f]) == fam
                 and is_variant(data["B0"][f])]) for fam in FAMILIES]
    groups += [("original files", [f for f in files if not is_variant(data["B0"][f])]),
               ("+ie variants", [f for f in files if is_variant(data["B0"][f])]),
               ("all", list(files))]
    say(f"{'family':22} {'n':>5} | " + " ".join(f"{c[:6]:>6}" for c in trio)
        + " | " + " ".join(f"{c[:8]:>9}" for c in trio)
        + " | B0->C1, C1->C3, B0->C3 (Wilcoxon p)")
    for name, fs in groups:
        sv = [sum(solved(data[c][f]) for f in fs) for c in trio]
        pr = [sum(t(data[c][f]) for f in fs) for c in trio]
        sp = [speedup(data, a, b, fs) for a, b in (("B0", "C1"), ("C1", C3), ("B0", C3))]
        say(f"{name:22} {len(fs):>5} | " + " ".join(f"{v:>6}" for v in sv)
            + " | " + " ".join(f"{fmt(v):>9}" for v in pr) + " | "
            + ", ".join(s + p for s, p in sp))
    say()


# ---------------------------------------------------------------- Figure 1

def cactus(data, files, out_dir):
    say("== Figure 1 (fig:cactus): solved within 0.1 s / 1 s / 10 s")
    style = {C3: "cgreen, solid", "C1": "cblue, solid",
             "C1+C2first": "cyellow, dashed", "B0": "cgray, solid",
             "C1-nobrab": "corange, densely dotted"}
    legend = {"C1-nobrab": "C1$^-$"}
    lines = []
    for c in [C3, "C1", "C1+C2first", "B0", "C1-nobrab"]:
        if len(data[c]) < len(files):
            continue
        times = sorted(float(r["wall_s"]) for r in data[c].values() if solved(r))
        within = [sum(x <= lim for x in times) for lim in (0.1, 1, 10)]
        say(f"{c:15} solved {len(times):>5}; within 0.1 s {within[0]}, 1 s {within[1]}, 10 s {within[2]}")
        # one point per distinct time x: (rank of the first instance solved
        # in x, x), and the last instance; the report shows a subset of them
        pts = []
        for i, x in enumerate(times, 1):
            if not pts or pts[-1][1] != x:
                pts.append((i, x))
        if pts[-1][0] != len(times):
            pts.append((len(times), times[-1]))
        coords = " ".join(f"({n},{x:g})" for n, x in pts)
        lines.append(f"\\addplot[{style[c]}, thick, const plot] coordinates {{\n{coords}\n}};")
        lines.append(f"\\addlegendentry{{{legend.get(c, c)} ({len(times)} solved)}}")
    with open(os.path.join(out_dir, "cactus.tex"), "w") as fh:
        fh.write("% generated by project/scripts/reportScripts/report_figures.py\n")
        fh.write("\n".join(lines) + "\n")
    say()


# ---------------------------------------------------------------- Figure 2

def scatter(data, files, out_dir):
    say("== Figure 2 (fig:scatter): instances at least 2x faster / slower (PAR-2 times)")
    panels = [("B0", "C1"), ("C1", C3), ("B0", C3)]
    for x, y in panels:
        fs = [f for f in files]
        faster = sum(t(data[x][f]) >= 2 * t(data[y][f]) for f in fs)
        slower = sum(t(data[y][f]) >= 2 * t(data[x][f]) for f in fs)
        worst = max((t(data[y][f]) / t(data[x][f]) for f in fs
                     if not is_variant(data["B0"][f])), default=0)
        say(f"{x} vs {y}: {faster} at least 2x faster, {slower} at least 2x slower "
            f"(largest slowdown on an original file: {worst:.1f}x)")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        say("matplotlib not found: scatter_trio.pdf not written")
        say()
        return
    plt.rcParams.update({"font.family": "serif", "font.size": 8})
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.7))
    lo, hi = 0.01, PAR2 * 1.3
    n_orig = sum(not is_variant(data["B0"][f]) for f in files)
    styles = ((False, "o", "#4c7fd9", f"original files ({n_orig})"),
              (True, "^", "#f08a4b", f"+ie variants ({len(files) - n_orig})"))
    for ax, (x, y) in zip(axes, panels):
        for variant, marker, color, label in styles:
            fs = [f for f in files if is_variant(data["B0"][f]) == variant]
            ax.scatter([t(data[x][f]) for f in fs], [t(data[y][f]) for f in fs],
                       s=6, marker=marker, color=color, alpha=0.45,
                       linewidths=0, label=label)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.plot([lo, hi], [lo, hi], color="gray", lw=0.6, ls="--")
        ax.axvline(TIMEOUT, color="gray", lw=0.6, ls=":")
        ax.axhline(TIMEOUT, color="gray", lw=0.6, ls=":")
        faster = sum(t(data[x][f]) >= 2 * t(data[y][f]) for f in files)
        slower = sum(t(data[y][f]) >= 2 * t(data[x][f]) for f in files)
        box = dict(facecolor="white", edgecolor="lightgray", boxstyle="round,pad=0.2")
        ax.text(0.97, 0.03, f"{faster} at least 2\u00d7 faster", transform=ax.transAxes,
                ha="right", va="bottom", bbox=box)
        ax.text(0.03, 0.97, f"{slower} at least 2\u00d7 slower", transform=ax.transAxes,
                ha="left", va="top", bbox=box)
        ax.set_title(f"{x} vs {y}")
        ax.set_xlabel(f"{x} wall time (s)")
        ax.set_ylabel(f"{y} wall time (s)")
        ax.set_aspect("equal")
        ax.grid(True, color="0.92", lw=0.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False,
               markerscale=2)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    path = os.path.join(out_dir, "scatter_trio.pdf")
    fig.savefig(path)
    say(f"written {os.path.basename(path)}")
    say()


# ---------------------------------------------------------------- Table 3

def table_cube_stats(data, files):
    say("== Table 3 (tab:cube-stats): sums over the solved instances")
    cols = [("cube.calls", "calls"), ("cube.success", "success"),
            ("cube.skippedEquality", "skip expl."),
            ("cube.skippedImpliedEquality", "skip impl."),
            ("cube.impliedEq.found", "found"), ("cube.eqElim.equalities", "elim.")]
    say(f"{'configuration':15} {'instances':9} {'solved':>7} "
        + " ".join(f"{n:>10}" for _, n in cols) + f" {'time (s)':>9} {'(%)':>5}")
    for c in ["C1", "C1+C2first", C3]:
        for variant in (False, True):
            rs = [data[c][f] for f in files
                  if is_variant(data["B0"][f]) == variant and solved(data[c][f])]
            sums = [sum(num(r, col) for r in rs) for col, _ in cols]
            tm = sum(num(r, "cube.time_ms") for r in rs) / 1000
            cpu = sum(num(r, "cpu_s") for r in rs)
            say(f"{c:15} {'variants' if variant else 'original':9} {len(rs):>7} "
                + " ".join(f"{fmt(s):>10}" for s in sums)
                + f" {tm:>9.1f} {100 * tm / cpu:>5.1f}")
    for c in ["C1", C3]:
        rs = [data[c][f] for f in files if solved(data[c][f])]
        tm = sum(num(r, "cube.time_ms") for r in rs) / 1000
        cpu = sum(num(r, "cpu_s") for r in rs)
        say(f"{c}: time in the test over all solved runs {tm:.0f} s, "
            f"{100 * tm / cpu:.1f} % of their CPU time")
    for c in ["C1", C3]:
        rs = [data[c][f] for f in files
              if is_variant(data["B0"][f]) and solved(data[c][f])]
        say(f"{c}: CPU time of its {len(rs)} solved variants "
            f"{sum(num(r, 'cpu_s') for r in rs):,.0f} s")
    say()


# ---------------------------------------------------------------- gains

def gains(data, files):
    say("== Gained / lost instances (by family) and instances nobody solves")
    for x, y, part in (("B0", "C1", None), ("C1", C3, None), ("B0", C3, None)):
        g = Counter(data["B0"][f]["family"] for f in files
                    if solved(data[y][f]) and not solved(data[x][f]))
        l = Counter(data["B0"][f]["family"] for f in files
                    if solved(data[x][f]) and not solved(data[y][f]))
        say(f"{x} -> {y}: +{sum(g.values())} {dict(g)}; -{sum(l.values())} {dict(l)}")
    main4 = ["B0", "C1", "C1+C2first", C3]
    none = [f for f in files if not any(solved(data[c][f]) for c in main4)]
    say(f"unsolved by all of {', '.join(main4)}: {len(none)} "
        f"{dict(Counter(base_family(data['B0'][f]) for f in none))}, "
        f"of which status unsat: {sum(data['B0'][f]['expected'] == 'unsat' for f in none)}")
    say()


# ---------------------------------------------------------------- Table 4

def table_brab(data, files):
    common = [f for f in files if all(f in data[c] for c in CONFIGS)]
    nv = sum(is_variant(data["B0"][f]) for f in common)
    say(f"== Table 4 (tab:brab): the {len(common)} instances all six configurations "
        f"ran ({len(common) - nv} original, {nv} variants)")
    say(f"{'configuration':15} {'orig':>6} {'PAR-2':>9} {'var':>6} {'PAR-2':>9} {'all':>6} {'PAR-2':>9}")
    for c in CONFIGS:
        cells = []
        for sel in (lambda f: not is_variant(data["B0"][f]),
                    lambda f: is_variant(data["B0"][f]), lambda f: True):
            fs = [f for f in common if sel(f)]
            cells += [sum(solved(data[c][f]) for f in fs),
                      sum(t(data[c][f]) for f in fs)]
        say(f"{c:15} " + " ".join(f"{v:>6} {fmt(p):>9}" for v, p in
                                   zip(cells[::2], cells[1::2])))
    say()


# ---------------------------------------------------------------- Table 5

def table_prop(prop_dir):
    names = ["C1+C2first+C3-noprop", "C1+C2first+C3-prop-bound",
             "C1+C2first+C3-prop-eq"]
    paths = [os.path.join(prop_dir, n + ".csv") for n in names]
    if not all(os.path.exists(p) for p in paths):
        say("== Table 5: propagation results not found, skipped")
        return
    d = {n: load(p) for n, p in zip(names, paths)}
    ctl = d[names[0]]
    say(f"== Table 5 (tab:prop): propagation, {len(ctl)} instances")
    for n in names:
        r = d[n]
        sv = [x for x in r.values() if solved(x)]
        sat = sum(x["answer"] == "sat" for x in sv)
        lem = sum(num(x, "cube.impliedEq.propagated") for x in r.values())
        inst = sum(num(x, "cube.impliedEq.propagated") > 0 for x in r.values())
        wrong = sum(solved(x) and x["expected"] in ("sat", "unsat")
                    and x["answer"] != x["expected"] for x in r.values())
        line = (f"{n:26} solved {len(sv)} ({sat}/{len(sv) - sat}) "
                f"PAR-2 {fmt(sum(t(x) for x in r.values()))} "
                f"lemmas {fmt(lem)} ({inst}) wrong {wrong}")
        if n != names[0]:
            gain = [f for f in r if solved(r[f]) and not solved(ctl[f])]
            loss = [f for f in r if solved(ctl[f]) and not solved(r[f])]
            line += (f" | +{len(gain)} ({Counter(r[f]['answer'] for f in gain)})"
                     f" -{len(loss)} ({Counter(ctl[f]['answer'] for f in loss)})"
                     f" families {sorted(set(base_family(ctl[f]) for f in gain + loss))}")
            # instances both solve on which the control needs >= 0.5 s
            fs = [f for f in r if solved(r[f]) and solved(ctl[f])
                  and float(ctl[f]["wall_s"]) >= 0.5]
            ratios = [float(ctl[f]["wall_s"]) / float(r[f]["wall_s"]) for f in fs]
            line += (f" | on {len(fs)} both solve, control >= 0.5 s: speed-up "
                     f"{gmean(ratios):.2f}x, >= 2x faster {sum(x >= 2 for x in ratios)}, "
                     f">= 2x slower {sum(x <= 0.5 for x in ratios)}")
            fast_losses = sorted(float(ctl[f]["wall_s"]) for f in loss)
            line += f" | control time of the losses {fast_losses}"
        say(line)
    say()


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=os.path.join(PROJECT, "results", "report_results"))
    ap.add_argument("--prop", default=os.path.join(PROJECT, "results", "propagation_results"))
    ap.add_argument("--out", default=os.path.join(PROJECT, "report", "generated"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    data = {c: load(os.path.join(a.results, c + ".csv")) for c in CONFIGS}
    files = sorted(data["B0"])
    for c in CONFIGS:
        if len(data[c]) < len(files):
            say(f"note: {c} has {len(data[c])} of {len(files)} instances")
    say()
    soundness(data, files)
    table_summary(data, files)
    cactus(data, files, a.out)
    scatter(data, files, a.out)
    table_cube_stats(data, files)
    gains(data, files)
    table_brab(data, files)
    table_prop(a.prop)
    with open(os.path.join(a.out, "numbers.txt"), "w") as fh:
        fh.write("\n".join(OUT) + "\n")


if __name__ == "__main__":
    sys.exit(main())
