#!/usr/bin/env bash
# Run one trace on several ChampSim binaries with identical settings.
#
# Usage (from the ChampSim root):
#   scripts/run_all.sh <trace> <warmup_instr> <sim_instr> <binary> [<binary> ...]
#
# Example (same settings for every policy):
#   scripts/run_all.sh traces/620.omnetpp_s-141B.champsimtrace.xz 10000000 40000000 \
#       bin/champsim_lru bin/champsim_srrip bin/champsim_drrip
#
# Results go to results/<policy>_<trace>.txt (policy = binary name without "champsim_").
# JOBS controls how many run at once (default 2, matching a 2-core machine):
#   JOBS=1 scripts/run_all.sh ...
set -euo pipefail

if [ "$#" -lt 4 ]; then
    sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
fi

TRACE=$1; WARMUP=$2; SIM=$3; shift 3
JOBS=${JOBS:-2}
name=$(basename "$TRACE")
name=${name%.champsimtrace.xz}
mkdir -p results

run_one() {
    bin=$1
    pol=$(basename "$bin")
    pol=${pol#champsim_}
    out="results/${pol}_${name}.txt"
    echo "start: $pol on $name -> $out"
    stdbuf -oL "$bin" --warmup-instructions "$WARMUP" --simulation-instructions "$SIM" "$TRACE" > "$out" 2>&1
    echo "done:  $pol on $name"
}
export -f run_one
export TRACE WARMUP SIM name

printf '%s\0' "$@" | xargs -0 -n1 -P "$JOBS" bash -c 'run_one "$0"'
echo "all runs finished; summarize with: python3 scripts/summarize.py results/"
