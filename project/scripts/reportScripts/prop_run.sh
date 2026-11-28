#!/bin/bash
# Propagation experiment: does sending the implied equalities to cvc5 as
# lemmas (--arith-cube-propagate-eq) help the full configuration
# C1+C2first+C3? Runs one configuration on the instances chosen by
# prepare_propagation.py from the report results. Several can run at the same
# time (e.g. each in its own tmux window): each writes its own CSV, and the
# instances are chosen only once.
#
# usage: prop_run.sh NAME CVC5 WORKDIR
#   NAME is one of (it is also the name of the CSV)
#     C1+C2first+C3-noprop      C1+C2first+C3 without propagation, the
#                               control (rerun on the same instances, with
#                               the statistics of the timeouts)
#     C1+C2first+C3-prop-bound  and the implied equalities propagated when
#                               the test fails, as the missing bound t >= u
#                               or t <= u (the default form)
#     C1+C2first+C3-prop-eq     the same, as the equality t = u
#                               (--arith-cube-propagate-eq-form=equality)
#   WORKDIR is the one of the report run (e.g. ~/cube-eq), which has the
#   benchmarks and the variants.
#
# Environment (optional):
#   TIMEOUT   seconds per run (default 300), given to cvc5 as --tlimit, so
#             that a run that times out still has its statistics
#   JOBS      runs in parallel within this configuration (default 3)
#   MEM_MB    address space limit per run in MB (default 4000)
#   REPORT    the report results the instances are chosen from (default
#             project/results/report_results/C1+C2first+C3.csv)
#   RESULTS   where the results go (default project/results/propagation_results)
#
# Results: RESULTS/NAME.csv (with the x.* solver statistics: lemmas,
# conflicts, branches, cuts, pivots, decisions) and RESULTS/NAME.setup.txt.
# Summary: report_stats.py RESULTS
# Running the same command again resumes an interrupted run.
set -euo pipefail

USAGE="usage: prop_run.sh NAME CVC5 WORKDIR"
NAME=${1:?$USAGE}
CVC5=$(realpath "${2:?$USAGE}")
WORK=$(mkdir -p "${3:?$USAGE}" && realpath "$3")
TIMEOUT=${TIMEOUT:-300}
JOBS=${JOBS:-3}
MEM_MB=${MEM_MB:-4000}
HERE=$(cd "$(dirname "$0")" && pwd)
SCRIPTS=$(dirname "$HERE")
REPORT=${REPORT:-$SCRIPTS/../results/report_results/C1+C2first+C3.csv}

C3="--arith-cube-test --arith-cube-implied-eq --arith-cube-implied-eq-order=detect-first --arith-cube-eq-elim"
declare -A CONFIGS=(
  ["C1+C2first+C3-noprop"]="$C3"
  ["C1+C2first+C3-prop-bound"]="$C3 --arith-cube-propagate-eq"
  ["C1+C2first+C3-prop-eq"]="$C3 --arith-cube-propagate-eq --arith-cube-propagate-eq-form=equality"
)
if [ -z "${CONFIGS[$NAME]+set}" ]; then
  echo "unknown configuration $NAME; known: C1+C2first+C3-noprop C1+C2first+C3-prop-bound C1+C2first+C3-prop-eq" >&2
  exit 1
fi
OPTIONS=${CONFIGS[$NAME]}
"$CVC5" $OPTIONS --version > /dev/null

(
  flock 9
  if [ ! -f "$WORK/prop_files.tsv" ]; then
    python3 -I "$HERE/prepare_propagation.py" "$REPORT" "$WORK"
  fi
) 9> "$WORK/.prop-prepare.lock"

R=${RESULTS:-$SCRIPTS/../results/propagation_results}
mkdir -p "$R"
R=$(realpath "$R")
{
  echo "configuration: $NAME"
  echo "options: $OPTIONS"
  echo "binary: $CVC5"
  "$CVC5" --version | head -1
  echo "timeout: $TIMEOUT s (cvc5 --tlimit), jobs: $JOBS, memory: $MEM_MB MB"
  echo "instances: $(wc -l < "$WORK/prop_files.tsv") ($WORK/prop_files.tsv, from $REPORT)"
  echo "host: $(uname -a)"
  echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"
  echo "started: $(date)"
} > "$R/$NAME.setup.txt"

python3 -I "$SCRIPTS/run_bench.py" --binary "$CVC5" \
  --file-list "$WORK/prop_files.tsv" --out "$R/$NAME.csv" \
  --timeout "$TIMEOUT" --jobs "$JOBS" --mem-mb "$MEM_MB" \
  --tlimit --extra-stats --config "$NAME=$OPTIONS"

echo "finished: $(date)" >> "$R/$NAME.setup.txt"
echo "done: $R/$NAME.csv"
