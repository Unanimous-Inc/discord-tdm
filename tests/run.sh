#!/usr/bin/env bash
# tests/run.sh - the offline suite, one process per area.
#
#   tests/run.sh                every case under tests/cases
#   tests/run.sh collection     the cases whose name matches
#   TEST_JOBS=1 tests/run.sh    compile one case at a time
#
# Each case file is compiled to its own binary and run in its own process, so a
# crash or an exit in one area cannot hide another. A case that has not changed
# since its binary was built is not recompiled: src/*.tdm, tests/harness.tdm
# and the case file itself are the inputs.
#
# The counts come from the case's own last line ("<area>: N passed, M failed");
# the exit status is 1 if any case fails to build, fails a check, or prints no
# report at all.
#
# `../tandem/bin/tandem run tests/smoke.tdm` is the same checks in one process.

set -uo pipefail

cd "$(dirname "$0")/.." || exit 1

TANDEM=${TANDEM:-../tandem/bin/tandem}
BUILD=tests/.build
JOBS=${TEST_JOBS:-2}
FILTER=${1:-}

if [ ! -x "$TANDEM" ]; then
    echo "tests/run.sh: no compiler at $TANDEM (build ../tandem with make)" >&2
    exit 1
fi

mkdir -p "$BUILD"

cases=()
for f in tests/cases/*.tdm; do
    [ -e "$f" ] || continue
    name=$(basename "$f" .tdm)
    if [ -n "$FILTER" ] && [[ "$name" != *"$FILTER"* ]]; then continue; fi
    cases+=("$f")
done

if [ ${#cases[@]} -eq 0 ]; then
    echo "tests/run.sh: no cases match '${FILTER}'" >&2
    exit 1
fi

# Compile the cases that need it, JOBS at a time. A stale binary is one older
# than the case, the harness, or any library source.
stale() {
    local bin=$1 case=$2
    [ -x "$bin" ] || return 0
    local newer
    newer=$(find src tests/harness.tdm "$case" -newer "$bin" -print -quit 2>/dev/null)
    [ -n "$newer" ]
}

built=0
queue=()
for case in "${cases[@]}"; do
    name=$(basename "$case" .tdm)
    bin="$BUILD/$name"
    if stale "$bin" "$case"; then
        queue+=("$case")
    else
        built=$((built + 1))
    fi
done

build_failed=()
if [ ${#queue[@]} -gt 0 ]; then
    echo "building ${#queue[@]} case(s), $JOBS at a time"
    pids=()
    names=()
    collect() {
        local i
        for i in "${!pids[@]}"; do
            if ! wait "${pids[$i]}"; then
                build_failed+=("${names[$i]}")
            fi
        done
        pids=()
        names=()
    }
    for case in "${queue[@]}"; do
        name=$(basename "$case" .tdm)
        "$TANDEM" build "$case" -o "$BUILD/$name" > "$BUILD/$name.build.log" 2>&1 &
        pids+=($!)
        names+=("$name")
        if [ ${#pids[@]} -ge "$JOBS" ]; then collect; fi
    done
    collect
    for name in ${build_failed[@]+"${build_failed[@]}"}; do
        echo "FAIL $name: does not compile" >&2
        sed 's/^/  /' "$BUILD/$name.build.log" >&2
    done
fi

total_passed=0
total_failed=0
failed_areas=()

for case in "${cases[@]}"; do
    name=$(basename "$case" .tdm)
    bin="$BUILD/$name"
    [ -x "$bin" ] || { failed_areas+=("$name (not built)"); continue; }
    out=$("$bin" 2>&1)
    status=$?
    printf '%s\n' "$out"
    if [ $status -ne 0 ]; then
        failed_areas+=("$name (exit $status)")
    fi
    # A case reports once, as "<area>: N passed, M failed". The area name is
    # normally the file name; any single report line counts, so a case may name
    # its area differently.
    line=$(printf '%s\n' "$out" | grep -E "^$name: [0-9]+ passed, [0-9]+ failed$" | tail -1)
    if [ -z "$line" ]; then
        line=$(printf '%s\n' "$out" | grep -E "^[a-z0-9-]+: [0-9]+ passed, [0-9]+ failed$" | tail -1)
    fi
    if [ -z "$line" ]; then
        failed_areas+=("$name (no report)")
        continue
    fi
    passed=$(printf '%s' "$line" | sed -E 's/^.*: ([0-9]+) passed.*$/\1/')
    failed=$(printf '%s' "$line" | sed -E 's/^.* ([0-9]+) failed$/\1/')
    total_passed=$((total_passed + passed))
    total_failed=$((total_failed + failed))
done

echo
echo "cases: ${#cases[@]}  (${built} reused, $(( ${#cases[@]} - built )) compiled)"
echo "checks: $total_passed passed, $total_failed failed"

if [ ${#build_failed[@]} -ne 0 ] || [ $total_failed -ne 0 ] || [ ${#failed_areas[@]} -ne 0 ]; then
    for area in "${failed_areas[@]}"; do echo "  failed: $area"; done
    exit 1
fi

echo "all green"
