#!/usr/bin/env bash
# One process per case file, so a case that takes the process down with it (a
# runtime type error is not catchable in Tandem) does not hide the others.
#
#   ./tests/run.sh                  every case file
#   ./tests/run.sh 010 050          only files whose name contains 010 or 050
#
# Each file is the aggregate runner with one case selected, so the counts and
# the failure lines look the same as `../tandem/bin/tandem run tests/smoke.tdm`.
set -u

cd "$(dirname "$0")/.." || exit 1
tandem_bin=${TANDEM:-../tandem/bin/tandem}
timeout_per_file=${TIMEOUT:-180}

files=(tests/cases/*.tdm)
if [ "$#" -gt 0 ]; then
    picked=()
    for f in "${files[@]}"; do
        for want in "$@"; do
            case "$f" in *"$want"*) picked+=("$f") ;; esac
        done
    done
    files=("${picked[@]}")
fi

failed=0
for f in "${files[@]}"; do
    timeout "$timeout_per_file" "$tandem_bin" run tests/smoke.tdm -- "$f"
    rc=$?
    if [ "$rc" -ne 0 ]; then
        failed=$((failed + 1))
        case "$rc" in
            124) echo "TIMEOUT $f" ;;
            *)   echo "FAILED  $f (exit $rc)" ;;
        esac
    fi
done

# The commands index is generated, and a generator that no longer reproduces the
# file it wrote is how a new command file goes unregistered without anyone
# noticing. It is one shell script and one diff.
gen=$(mktemp)
if bash tools/commands-index.sh tests/fixtures/commands "$gen" ../../../src/index.tdm \
     >/dev/null 2>&1 && diff -q tests/fixtures/commands/all.tdm "$gen" >/dev/null; then
    echo "run.sh: tools/commands-index.sh reproduces its fixture"
else
    echo "FAILED  tools/commands-index.sh no longer reproduces tests/fixtures/commands/all.tdm"
    diff -u tests/fixtures/commands/all.tdm "$gen" || true
    failed=$((failed + 1))
fi
rm -f "$gen"

echo
if [ "$failed" -gt 0 ]; then
    echo "run.sh: $failed of ${#files[@]} case files failed"
    exit 1
fi
echo "run.sh: ${#files[@]} case files passed"
