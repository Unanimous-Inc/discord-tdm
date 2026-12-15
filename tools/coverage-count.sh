#!/usr/bin/env bash
# Counts docs/coverage.md: documented, implemented and tested, plus the two
# lists that matter - documented but not implemented (a bug), and implemented
# but not tested (a risk).
#
#   ./tools/coverage-count.sh
set -u
cd "$(dirname "$0")/.." || exit 1

awk -F'|' '
  $2 ~ /^[[:space:]]*[A-G][0-9]+[[:space:]]*$/ {
    doc = $4; imp = $5; tst = $6;
    gsub(/[[:space:]]/, "", doc); gsub(/[[:space:]]/, "", imp); gsub(/[[:space:]]/, "", tst);
    id = $2; item = $3; gsub(/^[[:space:]]+|[[:space:]]+$/, "", id);
    gsub(/^[[:space:]]+|[[:space:]]+$/, "", item);
    total++;
    if (doc == "yes") { documented++ } else { undocumented++ }
    if (imp == "yes") { implemented++ } else { unimplemented = unimplemented id " " item "\n" }
    if (tst == "yes") { tested++ } else { untestedList = untestedList id " " item "\n" }
    if (tst == "part") { partial++ }
    if (doc == "yes" && imp == "no") { missing = missing id " " item "\n" }
    if (doc == "yes" && imp == "part") { partialImpl = partialImpl id " " item "\n" }
  }
  END {
    printf "rows                %d\n", total;
    printf "documented          %d  (%d implemented, undocumented)\n", documented, undocumented;
    printf "implemented         %d of %d\n", implemented, total;
    printf "tested              %d full, %d partial, %d not at all\n", tested, partial, total - tested - partial;
    printf "\ndocumented but not implemented (a bug):\n";
    printf "%s", (missing == "" ? "  none\n" : missing);
    printf "\ndocumented but only partly implemented:\n";
    printf "%s", (partialImpl == "" ? "  none\n" : partialImpl);
    printf "\nimplemented but not tested (a risk):\n";
    printf "%s", (untestedList == "" ? "  none\n" : untestedList);
  }
' docs/coverage.md
