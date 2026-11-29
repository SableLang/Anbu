#!/bin/sh
# Collects every stylesheet of Vixen's editor and tests, and the census ExCSS
# gave Vixen of them, so that Anbu's parser can be held against what ExCSS
# produced over the same sheets.
#
# ⚠ The census is the comparison, and it is ExCSS's rather than a count:
# Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt holds every `A > B` between
# two compounds that each name a type, read out of ExCSS's compiled selector
# table, with the sheet each pair was first seen in. 112 rows over 9 sheets.
# `AcssParserTests` computes the same set from Anbu's trees and holds it
# against that file exactly, in both directions. A count would agree with
# four different parsers; a set agrees with one.
#
# ⚠ The extension is renamed. Vixen's `.vcss` is Anbu's `.acss`, so the
# sheets are copied under the new extension and MANIFEST maps each to the
# path the census records it under.
#
# Vixen is a checkout on this machine, not a download: nothing here fetches
# anything. The collected sheets are still data, read and never executed, and
# they are not committed — tools/conformance/data is left out of git.
#
# Usage: tools/conformance/styling/collect.sh [--out DIR] [--vixen DIR]
#
#   --out DIR    where to put it (default tools/conformance/data/styling)
#   --vixen DIR  the Vixen checkout (default $VIXEN_ROOT, else ~/Projects/Vixen)
set -eu

out=tools/conformance/data/styling
vixen=${VIXEN_ROOT:-$HOME/Projects/Vixen}

while [ $# -gt 0 ]; do
    case $1 in
        --out) out=${2?--out needs a directory}; shift 2 ;;
        --vixen) vixen=${2?--vixen needs a directory}; shift 2 ;;
        -h|--help) sed -n '2,27p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "collect.sh: '$1' is not an option; --help says what is" >&2; exit 2 ;;
    esac
done

if [ ! -d "$vixen/.git" ]; then
    echo "collect.sh: no Vixen checkout at $vixen — pass --vixen or set VIXEN_ROOT" >&2
    exit 1
fi

census=Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt
if [ ! -f "$vixen/$census" ]; then
    echo "collect.sh: $vixen/$census is missing, so there is nothing to compare against" >&2
    exit 1
fi

rm -rf "$out"
mkdir -p "$out/sheets"
cp "$vixen/$census" "$out/CombinatorPairs.txt"

# As git defines the tree, not as the disk holds it: a .claude/worktrees
# checkout is arbitrary other work and the census never read one.
sheets=$(git -C "$vixen" ls-files '*.vcss' | LC_ALL=C sort)
if [ -z "$sheets" ]; then
    echo "collect.sh: $vixen tracks no .vcss files" >&2
    exit 1
fi

count=0
lines=0
: > "$out/MANIFEST.tmp"
for sheet in $sheets; do
    target=$out/sheets/$(echo "${sheet%.vcss}.acss" | tr '/' '%')
    cp "$vixen/$sheet" "$target"
    printf '%s\t%s\n' "$sheet" "${target#"$out"/}" >> "$out/MANIFEST.tmp"
    count=$((count + 1))
    lines=$((lines + $(wc -l < "$target" | tr -d ' ')))
done
mv "$out/MANIFEST.tmp" "$out/MANIFEST"

revision=$(git -C "$vixen" rev-parse HEAD)
printf '%s\n' "$revision" > "$out/REVISION"

rows=$(grep -vc '^#' "$out/CombinatorPairs.txt" || true)
echo "collect.sh: Vixen at $revision"
echo "collect.sh: $count stylesheets, $lines lines, into $out/sheets"
echo "collect.sh: the ExCSS census has $rows rows, in $out/CombinatorPairs.txt"
echo "collect.sh: wrote $out/MANIFEST"
