#!/usr/bin/env bash
# Runs the library benchmark under the shared heavy lock and prints the load
# average before and after, because a number without it is not a measurement on
# this box.
#
#   ./benchmarks/run.sh
set -u
cd "$(dirname "$0")/.." || exit 1
tandem_bin=${TANDEM:-../tandem/bin/tandem}
mode=${1:-quick}

echo "# load before: $(cut -d' ' -f1-3 /proc/loadavg)"
echo "# cores: $(nproc)nproc, reps per bench: 5 (min and median reported)"
if [ "$mode" = "interactions" ] || [ "$mode" = "hotpath" ]; then
  # one row per process: the runtime does not survive more than one in a program
  rows="parse user member resolve emit dispatch"
  [ "$mode" = "hotpath" ] && rows="dispatch construct resolve-user permissions-get permissions-has"
  program="benchmarks/$mode.tdm"
  for m in $rows; do
    flock -w 600 /tmp/capy-heavy.lock bash -c "timeout 300 \"$tandem_bin\" run $program -- $m"
  done
  echo "# load after: $(cut -d' ' -f1-3 /proc/loadavg)"
  exit 0
fi
program=benchmarks/lib.tdm
if [ "$mode" != "quick" ] && [ "$mode" != "full" ]; then
  # quick and full are lib.tdm modes; anything else names a program
  program="benchmarks/$mode.tdm"
fi
flock -w 600 /tmp/capy-heavy.lock bash -c "timeout 900 \"$tandem_bin\" run $program$([ "$program" = "benchmarks/lib.tdm" ] && echo " -- $mode")"
rc=$?
echo "# load after: $(cut -d' ' -f1-3 /proc/loadavg)"
exit $rc
