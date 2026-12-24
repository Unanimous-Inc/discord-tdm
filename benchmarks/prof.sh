#!/usr/bin/env bash
# Runs benchmarks/prof.tdm `runs` times on a quiet box and prints the median
# across runs.
#
#   ./benchmarks/prof.sh                    # 10 runs, 3 rounds, 2000 iterations
#   ./benchmarks/prof.sh 5 2 500            # fewer runs, rounds and iterations
#   MAX_LOAD=8 ./benchmarks/prof.sh         # accept a busier box
#
# Two things have to be true before a run starts, or it is not a measurement on
# this machine:
#
#   1. /tmp/capy-heavy.lock is held, so no compile from another lane is running
#      beside it. The lock is taken for the whole run, not per iteration.
#   2. The box is actually quiet. The lock only serialises the work that asks
#      for it, and on 2026-12-23 a `blood --db /tmp/bh-1brc load` benchmark from
#      another lane held two cores for minutes without asking. A run that starts
#      at load 13 measures the other lane, so the runner waits for load1 below
#      MAX_LOAD (default 6, the crew's own threshold) and gives up on a run that
#      starts contended rather than reporting it with an asterisk.
#
# Every run records load1 and /proc/pressure/cpu (avg10) before and after, and
# the summary marks a run CONTENDED when pressure rose past 30% during it.
set -u
cd "$(dirname "$0")/.." || exit 1
tandem_bin=${TANDEM:-../tandem/bin/tandem}
runs=${1:-10}
rounds=${2:-3}
iters=${3:-2000}
max_load=${MAX_LOAD:-6}
wait_s=${WAIT:-1200}
quiet=$((iters / 4))
[ "$quiet" -lt 50 ] && quiet=50

out=$(mktemp /tmp/tdm-prof.XXXXXX)
bin=${PROGRAM:-}
trap 'rm -f "$out"' EXIT
if [ -z "$bin" ]; then
  # Compiled once, then run `runs` times: a compile inside the timed loop is
  # both slower and a different program each round.
  bin=$(mktemp /tmp/tdm-prof-bin.XXXXXX)
  rm -f "$bin"
  if ! with_lock "timeout 900 \"$tandem_bin\" build benchmarks/prof.tdm -o \"$bin\"" >/dev/null 2>&1; then
    echo "prof.sh: the benchmark did not compile" >&2
    rm -f "$bin"
    exit 1
  fi
  trap 'rm -f "$out" "$bin"' EXIT
fi

with_lock() {
  # The lock wraps the whole command, not a step inside it. OUTER_LOCK=1 means
  # the caller already holds /tmp/capy-heavy.lock for a sequence of blocks, and
  # taking it again here would deadlock against that holder.
  if [ "${OUTER_LOCK:-0}" = "1" ]; then
    bash -c "$1"
  else
    flock -w 1800 /tmp/capy-heavy.lock bash -c "$1"
  fi
}

pressure() {
  # avg10 of cpu pressure, as a percentage
  awk -F'any=' '{split($2,a," "); print a[1]}' /proc/pressure/cpu 2>/dev/null || echo 0
}

for i in $(seq 1 "$runs"); do
  waited=0
  while :; do
    load1=$(cut -d' ' -f1 /proc/loadavg)
    # Live pressure is what decides: loadavg lags by minutes, so a box that is
    # 85% idle with a decaying 3-minute average is a quiet box. The average is
    # printed beside every run either way.
    live_r=$(vmstat 1 2 2>/dev/null | tail -1 | awk '{ print $1 }')
    live_id=$(vmstat 1 2 2>/dev/null | tail -1 | awk '{ print $15 }')
    if [ "${live_r:-9}" -le 1 ] && [ "${live_id:-0}" -ge 80 ] &&
       awk -v l="$load1" -v m="$max_load" 'BEGIN { exit !(l <= m) }'; then break; fi
    if [ "${live_r:-9}" -le 1 ] && [ "${live_id:-0}" -ge 85 ]; then break; fi
    if [ "$waited" -ge "$wait_s" ]; then
      echo "# run $i: box never went quiet for ${waited}s (load $load1); skipped" >&2
      continue 2
    fi
    sleep 10
    waited=$((waited + 10))
  done
  before_load=$(cut -d' ' -f1-3 /proc/loadavg)
  before_press=$(pressure)
  with_lock "timeout 900 \"$bin\" $rounds $iters" >>"$out" 2>/dev/null
  rc=$?
  after_load=$(cut -d' ' -f1-3 /proc/loadavg)
  after_press=$(pressure)
  tag=""
  awk -v p="$after_press" 'BEGIN { exit !(p > 30) }' && tag=" CONTENDED"
  echo "# run $i/$runs rc=$rc load $before_load -> $after_load cpu.pressure ${before_press}% -> ${after_press}%$tag" >&2
done

python3 - "$out" <<'PY'
import sys, statistics

rows, order, frame = {}, [], []
for line in open(sys.argv[1]):
    line = line.strip()
    if line.startswith("frame_bytes,") or line.startswith("mem,"):
        frame.append(line)
        continue
    if not line.startswith("prof,"):
        continue
    parts = line.split(",")
    name = parts[1]
    if name not in rows:
        rows[name] = {}
        order.append(name)
    for kv in parts[2:]:
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        try:
            rows[name].setdefault(k, []).append(float(v))
        except ValueError:
            pass

def med(name, key):
    vs = rows[name].get(key, [])
    return statistics.median(vs) if vs else 0.0

hdr = (f"{'row':32} {'batch_us':>9} {'p50_us':>8} {'p95_us':>8} {'p99_us':>8} "
       f"{'allocs':>7} {'bytes':>8} {'ev/s':>9} {'n':>3}")
print(hdr)
print("-" * len(hdr))
for name in order:
    batch = med(name, "batch_ns")
    allocs, nbytes = med(name, "allocs"), med(name, "bytes")
    rate = 0 if batch <= 0 else int(1e9 / batch)
    n = len(rows[name].get("batch_ns", []))
    print(f"{name:32} {batch/1000:9.2f} {med(name,'p50_ns')/1000:8.2f} "
          f"{med(name,'p95_ns')/1000:8.2f} {med(name,'p99_ns')/1000:8.2f} "
          f"{allocs:7.1f} {nbytes:8.1f} {rate:9d} {n:3d}")
for f in frame:
    print(f)
PY
