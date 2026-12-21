#!/usr/bin/env bash
# Prints what this tree actually implements, what the suite actually exercises,
# and what discord.js exports that this tree does not. Every number comes out of
# src/ and tests/, nothing is typed by hand.
#
#   ./tools/parity-count.sh           print the numbers
#   ./tools/parity-count.sh --check   exit 1 when README.md's stated numbers disagree
#
# The reference side is tools/reference-surface.txt: the names discord.js 14.28.1
# exports, taken from the package's typings/index.d.ts and committed here because
# the suite never touches the network. Names only, no code.
#
# A name is "reachable" through the chain a class extends, in both the tree and
# the reference, so a member inherited from a base is not counted as missing.
#
# What this script cannot derive and therefore does not print: whether a name
# that exists behaves like the reference. That is the suite's job, and the ones
# that differ on purpose are recorded in docs/reference-divergences.md.
set -u
cd "$(dirname "$0")/.." || exit 1

REF=tools/reference-surface.txt
if [ ! -f "$REF" ]; then
  echo "missing $REF" >&2
  exit 1
fi

counts=$(
awk '
  function refreach(c, key, parts) {
    if (c in rseen) { return }
    rseen[c] = 1
    for (key in refMem) {
      split(key, parts, ".")
      if (parts[1] == c) { out[parts[2]] = 1 }
    }
    if (refParent[c] != "") { refreach(refParent[c], key) }
  }
  function treereach(c, key, parts) {
    if (c in tseen) { return }
    tseen[c] = 1
    for (key in treeMem) {
      split(key, parts, ".")
      if (parts[1] == c) { tout[parts[2]] = 1 }
    }
    if (treeParent[c] != "") { treereach(treeParent[c]) }
  }
  FILENAME ~ /reference-surface\.txt$/ {
    if ($1 == "class") {
      refClass[++nrefClass] = $2
      refIsClass[$2] = 1
      refParent[$2] = $3
    } else if ($1 == "member") {
      refMem[$2] = 1
      nrefMem++
    }
    next
  }
  {
    if ($0 ~ /^export class /) {
      line = substr($0, 14)
      name = line
      sub(/[^A-Za-z0-9_].*$/, "", name)
      treeIsClass[name] = 1
      ntreeClass++
      if (line ~ / extends /) {
        p = line
        sub(/^.* extends /, "", p)
        sub(/[^A-Za-z0-9_].*$/, "", p)
        treeParent[name] = p
      }
      cur = name
      next
    }
    if (cur != "" && $0 ~ /^}/) { cur = ""; next }
    if (cur == "") { next }
    if ($0 ~ /^  (get|set) [A-Za-z_]/) {
      m = $0
      sub(/^  (get|set) /, "", m)
      sub(/[^A-Za-z0-9_].*$/, "", m)
      if (!((cur "." m) in treeMem)) { ntreeMem++ }
      treeMem[cur "." m] = 1
      next
    }
    if ($0 ~ /^  constructor/) { next }
    if ($0 ~ /^  [A-Za-z_][A-Za-z0-9_]* *\(/) {
      m = $0
      sub(/^  /, "", m)
      sub(/[^A-Za-z0-9_].*$/, "", m)
      if (!((cur "." m) in treeMem)) { ntreeMem++ }
      treeMem[cur "." m] = 1
      next
    }
    if ($0 ~ /^  [A-Za-z_][A-Za-z0-9_]* *:/) {
      m = $0
      sub(/^  /, "", m)
      sub(/[^A-Za-z0-9_].*$/, "", m)
      if (!((cur "." m) in treeMem)) { ntreeMem++ }
      treeMem[cur "." m] = 1
      next
    }
  }
  END {
    printf "tree_classes %d\n", ntreeClass
    printf "tree_members %d\n", ntreeMem
    printf "ref_classes %d\n", nrefClass
    printf "ref_members %d\n", nrefMem

    present = 0
    absent = ""
    for (i = 1; i <= nrefClass; i++) {
      c = refClass[i]
      if (c in treeIsClass) { present++ } else { absent = absent "  " c "\n" }
    }
    printf "ref_present %d\n", present

    missing = 0
    missingList = ""
    for (i = 1; i <= nrefClass; i++) {
      c = refClass[i]
      if (!(c in treeIsClass)) { continue }
      split("", out, "")
      split("", rseen, "")
      refreach(c, "")
      split("", tout, "")
      split("", tseen, "")
      treereach(c)
      for (m in out) {
        if (!(m in tout)) {
          missingList = missingList "  " c "." m "\n"
          missing++
        }
      }
    }
    printf "ref_missing_members %d\n", missing
    printf "ABSENT_BEGIN\n%sABSENT_END\n", absent
    printf "MISSING_BEGIN\n%sMISSING_END\n", missingList
  }
' "$REF" src/*.tdm
)

get() { printf '%s\n' "$counts" | awk -v k="$1" '$1 == k { print $2 }'; }

tree_classes=$(get tree_classes)
tree_members=$(get tree_members)
ref_classes=$(get ref_classes)
ref_members=$(get ref_members)
ref_present=$(get ref_present)
ref_missing=$(get ref_missing_members)

case_files=$(ls tests/cases/*.tdm 2>/dev/null | wc -l | tr -d ' ')
areas=$(grep -h -o 'await area(' tests/cases/*.tdm | wc -l | tr -d ' ')
assertions=$(grep -h -o -E '\b(eq|check|throws)\(' tests/cases/*.tdm | wc -l | tr -d ' ')
src_lines=$(cat src/*.tdm | wc -l | tr -d ' ')

echo "source"
echo "  files              $(ls src/*.tdm | wc -l | tr -d ' ')"
echo "  lines              $src_lines"
echo "  exported classes   $tree_classes"
echo "  class members      $tree_members"
echo
echo "tests"
echo "  case files         $case_files"
echo "  case areas         $areas"
echo "  assertions         $assertions"
echo
echo "reference: discord.js 14.28.1, from $REF"
echo "  exported classes   $ref_classes"
echo "  class members      $ref_members"
echo "  classes present    $ref_present of $ref_classes"
echo "  members missing    $ref_missing on the classes that do exist"
echo
echo "absent classes — a name discord.js exports, this tree does not:"
printf '%s\n' "$counts" | awk '/^ABSENT_BEGIN$/{f=1;next} /^ABSENT_END$/{f=0} f'
echo
echo "missing members on classes that do exist:"
printf '%s\n' "$counts" | awk '/^MISSING_BEGIN$/{f=1;next} /^MISSING_END$/{f=0} f'

if [ "${1:-}" = "--check" ]; then
  status=0
  want() {
    label=$1; actual=$2
    stated=$(grep -o -E "$label[^0-9]*[0-9]+" README.md | head -1 | grep -o -E '[0-9]+$')
    if [ -z "$stated" ]; then
      echo "README.md: no stated $label" >&2
      status=1
    elif [ "$stated" != "$actual" ]; then
      echo "README.md: says $label $stated, the tree says $actual" >&2
      status=1
    fi
  }
  want "exported classes" "$tree_classes"
  want "class members" "$tree_members"
  want "case files" "$case_files"
  want "case areas" "$areas"
  [ "$status" -eq 0 ] && echo "README.md numbers match the tree"
  exit "$status"
fi
