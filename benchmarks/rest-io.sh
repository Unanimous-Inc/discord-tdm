#!/usr/bin/env bash
# One REST call out and back over loopback, with and without connection reuse.
#
#   ./benchmarks/rest-io.sh            # 10 runs, 3 rounds, 200 calls a round
#
# The server is a twelve-line Python HTTP/1.1 handler that keeps the connection
# open, and a second mode that answers `Connection: close`: the pair is what
# separates a pooled call from one that pays for a socket. Loopback, so nothing
# leaves the machine and no token is involved.
#
# Rows are `rest/keepalive` and `rest/close`; the same rules as prof.sh apply -
# every process takes /tmp/capy-heavy.lock, and the load is printed per run.
set -u
cd "$(dirname "$0")/.." || exit 1
tandem_bin=${TANDEM:-../tandem/bin/tandem}
runs=${1:-10}
rounds=${2:-3}
iters=${3:-200}
port=${PORT:-8123}
max_load=${MAX_LOAD:-6}
wait_s=${WAIT:-1200}

work=$(mktemp -d /tmp/tdm-restio.XXXXXX)
out=$(mktemp /tmp/tdm-restio-out.XXXXXX)
body='{"id":"1174109840999087000","username":"someone","discriminator":"0","global_name":"Someone","avatar":null,"bot":false,"public_flags":0}'
printf '%s' "$body" >"$work/user.json"

cat >"$work/serve.py" <<'PY'
import http.server, sys, os

body = open(sys.argv[2], "rb").read()
close_after = sys.argv[3] == "close"

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if close_after:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H)
srv.daemon_threads = True
srv.serve_forever()
PY

start_server() {  # port mode
  python3 "$work/serve.py" "$1" "$work/user.json" "$2" >/dev/null 2>&1 &
  echo $!
}

kill_tree() { kill "$1" 2>/dev/null; wait "$1" 2>/dev/null; }

if [ -z "${PROGRAM:-}" ]; then
  bin=$(mktemp /tmp/tdm-restio-bin.XXXXXX)
  rm -f "$bin"
  if ! flock -w 1800 /tmp/capy-heavy.lock bash -c \
      "timeout 900 \"$tandem_bin\" build benchmarks/rest-io.tdm -o \"$bin\"" >/dev/null 2>&1; then
    echo "rest-io.sh: the program did not compile" >&2
    rm -rf "$work" "$bin"
    exit 1
  fi
else
  bin=$PROGRAM
fi

trap 'rm -rf "$work" "$out"; [ -z "${PROGRAM:-}" ] && rm -f "$bin"' EXIT

load1() { cut -d' ' -f1 /proc/loadavg; }

run_mode() {  # mode name_port
  local mode=$1 pport=$2
  local srv_pid
  srv_pid=$(start_server "$pport" "$mode")
  sleep 0.4
  for i in $(seq 1 "$runs"); do
    waited=0
    while :; do
      if awk -v l="$(load1)" -v m="$max_load" 'BEGIN { exit !(l <= m) }'; then break; fi
      if [ "$waited" -ge "$wait_s" ]; then
        echo "# $mode run $i: box stayed above load $max_load for ${waited}s; skipped" >&2
        continue 2
      fi
      sleep 5
      waited=$((waited + 5))
    done
    flock -w 1800 /tmp/capy-heavy.lock bash -c \
      "timeout 900 \"$bin\" http://127.0.0.1:$pport $rounds $iters $mode" >>"$out" 2>/dev/null
    echo "# $mode run $i/$runs load $(cut -d' ' -f1-3 /proc/loadavg)" >&2
  done
  kill_tree "$srv_pid"
}

run_mode keepalive 8123
run_mode close 8124

python3 - "$out" <<'PY'
import sys, statistics

rows, order = {}, []
for line in open(sys.argv[1]):
    if not line.startswith("prof,"):
        continue
    parts = line.strip().split(",")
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

def med(n, k):
    vs = rows[n].get(k, [])
    return statistics.median(vs) if vs else 0.0

hdr = f"{'row':22} {'batch_us':>9} {'p50_us':>8} {'p95_us':>8} {'p99_us':>8} {'calls/s':>8} {'n':>3}"
print(hdr)
print("-" * len(hdr))
for n in order:
    b = med(n, "batch_ns")
    print(f"{n:22} {b/1000:9.2f} {med(n,'p50_ns')/1000:8.2f} {med(n,'p95_ns')/1000:8.2f} "
          f"{med(n,'p99_ns')/1000:8.2f} {int(1e9/b) if b else 0:8d} "
          f"{len(rows[n].get('batch_ns', [])):3d}")
PY
