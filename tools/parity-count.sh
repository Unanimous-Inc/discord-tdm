#!/usr/bin/env bash
# Prints what this tree actually implements, what the suite actually exercises,
# and what discord.js exports that this tree does not. Every number comes out of
# src/ and tests/, nothing is typed by hand.
#
#   ./tools/parity-count.sh           print the numbers
#   ./tools/parity-count.sh --check   exit 1 when README.md's stated numbers disagree
#   ./tools/parity-count.sh --fix     rewrite the stated numbers to match the tree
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
    if ($0 ~ /^  static [A-Za-z_][A-Za-z0-9_]* *\(/) {
      m = $0
      sub(/^  static /, "", m)
      sub(/[^A-Za-z0-9_].*$/, "", m)
      if (!((cur "." m) in treeMem)) { ntreeMem++ }
      treeMem[cur "." m] = 1
      next
    }
    if ($0 ~ /^  static [A-Za-z_][A-Za-z0-9_]* *[=:]/) {
      m = $0
      sub(/^  static /, "", m)
      sub(/[^A-Za-z0-9_].*$/, "", m)
      if (!((cur "." m) in treeMem)) { ntreeMem++ }
      treeMem[cur "." m] = 1
      next
    }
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
events=$(awk '/^export const Events/,/^};/' src/constants.tdm | grep -cE '^  [A-Za-z][A-Za-z0-9_]*:')
coverage=$(./tools/coverage-count.sh 2>/dev/null)
cov_rows=$(printf '%s\n' "$coverage" | awk '/^rows +[0-9]/ { print $2 }')
cov_impl=$(printf '%s\n' "$coverage" | awk '/^implemented +[0-9]/ { print $2 }')
cov_total=$(printf '%s\n' "$coverage" | awk '/^implemented +[0-9]/ { print $4 }')
cov_full=$(printf '%s\n' "$coverage" | awk '/^tested +[0-9]/ { print $2 }')
cov_partial=$(printf '%s\n' "$coverage" | awk '/^tested +[0-9]/ { print $4 }')
cov_none=$(printf '%s\n' "$coverage" | awk '/^tested +[0-9]/ { print $6 }')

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
echo "  events in Events   $events"
echo
echo "reference: discord.js 14.28.1, from $REF"
echo "  exported classes   $ref_classes"
echo "  class members      $ref_members"
echo "  classes present    $ref_present of $ref_classes"
echo "  members missing    $ref_missing on the classes that do exist"
echo
echo "docs/coverage.md, from tools/coverage-count.sh"
echo "  rows               $cov_rows"
echo "  implemented        $cov_impl of $cov_total"
echo "  tested             $cov_full full, $cov_partial partial, $cov_none not at all"
echo
echo "absent classes — a name discord.js exports, this tree does not:"
printf '%s\n' "$counts" | awk '/^ABSENT_BEGIN$/{f=1;next} /^ABSENT_END$/{f=0} f'
echo
echo "missing members on classes that do exist:"
printf '%s\n' "$counts" | awk '/^MISSING_BEGIN$/{f=1;next} /^MISSING_END$/{f=0} f'

mode=${1:-}
case "$mode" in
  ""|--check|--fix) ;;
  *) echo "usage: $0 [--check|--fix]" >&2; exit 2 ;;
esac

if [ "$mode" = "--check" ] || [ "$mode" = "--fix" ]; then
  status=0
  changed=0

  # Every derivable number states itself in README.md's parity table, one row
  # per measure. The row's first cell is matched whole, so a measure cannot be
  # found by a prefix of its own name.
  row() {
    label=$1; actual=$2
    stated=$(awk -F'|' -v l="$label" '
      { cell = $2; gsub(/^ +| +$/, "", cell); gsub(/`/, "", cell) }
      cell == l { v = $3; gsub(/[^0-9]/, "", v); print v; exit }
    ' README.md)
    if [ -z "$stated" ]; then
      echo "README.md: no row for '$label'" >&2
      status=1
    elif [ "$stated" != "$actual" ]; then
      if [ "$mode" = "--fix" ]; then
        tmp=$(mktemp)
        awk -F'|' -v l="$label" -v v="$actual" '
          BEGIN { OFS = "|" }
          {
            cell = $2; gsub(/^ +| +$/, "", cell); gsub(/`/, "", cell)
            if (!done && cell == l) {
              $3 = " " v " "
              done = 1
            }
            print
          }
        ' README.md > "$tmp" && mv "$tmp" README.md
        echo "README.md: '$label' $stated -> $actual"
        changed=1
      else
        echo "README.md: '$label' says $stated, the tree says $actual" >&2
        status=1
      fi
    fi
  }

  row "exported classes in src/" "$tree_classes"
  row "class members" "$tree_members"
  row "case files under tests/cases/" "$case_files"
  row "case areas" "$areas"
  row "assertions" "$assertions"
  row "events in Events" "$events"
  row "reference classes" "$ref_classes"
  row "reference class members" "$ref_members"
  row "reference classes present here" "$ref_present"
  row "reference members not here" "$ref_missing"

  # docs/coverage.md's totals come from tools/coverage-count.sh, so the match is
  # against the sentence that script's own output produces.
  stated_cov=$(tr '\n' ' ' < docs/coverage.md | grep -o -E '[0-9]+ rows, [0-9]+ of [0-9]+ implemented, [0-9]+ full, [0-9]+ partial, [0-9]+ not at all' | head -1)
  actual_cov="$cov_rows rows, $cov_impl of $cov_total implemented, $cov_full full, $cov_partial partial, $cov_none not at all"
  if [ "$stated_cov" != "$actual_cov" ]; then
    if [ "$mode" = "--fix" ]; then
      if [ -z "$stated_cov" ]; then
        echo "docs/coverage.md: no coverage totals sentence" >&2
        status=1
      else
        tmp=$(mktemp)
        awk -v from="$stated_cov" -v to="$actual_cov" '
          BEGIN {
            n = split(from, part, " ")
            pattern = part[1]
            for (i = 2; i <= n; i++) { pattern = pattern "[[:space:]]+" part[i] }
          }
          { buf = (NR == 1 ? $0 : buf "\n" $0) }
          END {
            sub(pattern, to, buf)
            printf "%s\n", buf
          }
        ' docs/coverage.md > "$tmp" && mv "$tmp" docs/coverage.md
        echo "docs/coverage.md: '$stated_cov' -> '$actual_cov'"
        changed=1
      fi
    else
      echo "docs/coverage.md: says '$stated_cov'" >&2
      echo "docs/coverage.md: coverage-count.sh says '$actual_cov'" >&2
      status=1
    fi
  fi

  if [ "$mode" = "--fix" ]; then
    [ "$changed" -eq 0 ] && echo "README.md and docs/coverage.md already match the tree"
    exit "$status"
  fi

  # A matrix whose row ids repeat cannot be counted, and a repeated id is
  # invisible to every check that asks "how many rows". Inside each section the
  # ids are unique and consecutive from 1.
  bad_ids=$(awk -F'|' '
    {
      id = $2; gsub(/^ +| +$/, "", id)
      if (id !~ /^[A-G][0-9]+$/) { next }
      prefix = substr(id, 1, 1)
      n = substr(id, 2) + 0
      if (id in seen) { printf "  %s is used twice\n", id; next }
      seen[id] = 1
      want = ++count[prefix]
      if (n != want) { printf "  %s is out of order, expected %s%d\n", id, prefix, want; count[prefix] = n }
    }
  ' docs/coverage.md)
  if [ -n "$bad_ids" ]; then
    printf 'docs/coverage.md row ids:\n%s\n' "$bad_ids" >&2
    status=1
  fi

  [ "$status" -eq 0 ] && echo "README.md and docs/coverage.md numbers match the tree"
  exit "$status"
fi
