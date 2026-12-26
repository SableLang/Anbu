#!/bin/sh
# Collects every markup document of Vixen's editor, samples and tests, so
# that Anbu's parser can be held against the files Vixen's own parser and
# generator compile every build.
#
# ⚠ The extension is renamed. Vixen's `.vxml` is Anbu's `.axml`, so the
# documents are copied under the new extension and MANIFEST maps each to the
# path it has in Vixen.
#
# ⚠ **The census is of the headers, and only of the headers.** Nothing that
# is not a parser can count the elements of a document — `@code` bodies hold
# Sable (C#, in Vixen) whose doc comments are full of `<summary>` tags, and
# a count that called those elements would agree with no parser at all. What
# *can* be counted without parsing is the directives at the start of a line
# above the `@code` block, which is where every header is: this writes those
# counts per document, from the text, with grep, and `AxmlParserTests` holds
# the tree's own count of each against them. It is a small claim honestly
# arrived at, rather than a large one that quietly compares the parser with
# itself.
#
# What the suite proves beyond the census: every document parses with no
# diagnostic at all — the same verdict Vixen's build gives them, since these
# are the files it compiles — and every one of them comes back byte for byte
# from its tree.
#
# Vixen is a checkout on this machine, not a download: nothing here fetches
# anything. The collected documents are still data, read and never executed,
# and they are not committed — tools/conformance/data is left out of git.
#
# Usage: tools/conformance/markup/collect.sh [--out DIR] [--vixen DIR]
#
#   --out DIR    where to put it (default tools/conformance/data/markup)
#   --vixen DIR  the Vixen checkout (default $VIXEN_ROOT, else ~/Projects/Vixen)
set -eu

out=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)/tools/conformance/data/markup
vixen=${VIXEN_ROOT:-$HOME/Projects/Vixen}

while [ $# -gt 0 ]; do
    case $1 in
        --out) out=${2?--out needs a directory}; shift 2 ;;
        --vixen) vixen=${2?--vixen needs a directory}; shift 2 ;;
        -h|--help) sed -n '2,/^set -eu$/{/^#/p;}' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "collect.sh: '$1' is not an option; --help says what is" >&2; exit 2 ;;
    esac
done

if [ ! -d "$vixen/.git" ]; then
    echo "collect.sh: no Vixen checkout at $vixen — pass --vixen or set VIXEN_ROOT" >&2
    exit 1
fi

rm -rf "$out"
mkdir -p "$out/documents"

# As git defines the tree, not as the disk holds it: a .claude/worktrees
# checkout is arbitrary other work and belongs to nobody's census.
documents=$(git -C "$vixen" ls-files '*.vxml' | LC_ALL=C sort)
if [ -z "$documents" ]; then
    echo "collect.sh: $vixen tracks no .vxml files" >&2
    exit 1
fi

# The headers of one document: every line above its '@code' block that
# starts with a directive keyword. 'sed' stops at the '@code' line so that a
# body which writes '@using' in a string or a comment is not counted.
headers() {
    sed -n '1,/^@code/p' "$1" | grep -c "^@$2 " || true
}

count=0
lines=0
: > "$out/MANIFEST.tmp"
: > "$out/CENSUS.tmp"
printf '# document\tcomponent\tnamespace\tusing\ttag\tinherits\tinject\n' >> "$out/CENSUS.tmp"
for document in $documents; do
    local_name=$(echo "${document%.vxml}.axml" | tr '/' '%')
    cp "$vixen/$document" "$out/documents/$local_name"
    printf '%s\t%s\n' "$document" "documents/$local_name" >> "$out/MANIFEST.tmp"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "documents/$local_name" \
        "$(headers "$vixen/$document" component)" \
        "$(headers "$vixen/$document" namespace)" \
        "$(headers "$vixen/$document" using)" \
        "$(headers "$vixen/$document" tag)" \
        "$(headers "$vixen/$document" inherits)" \
        "$(headers "$vixen/$document" inject)" >> "$out/CENSUS.tmp"
    count=$((count + 1))
    lines=$((lines + $(wc -l < "$out/documents/$local_name" | tr -d ' ')))
done
mv "$out/MANIFEST.tmp" "$out/MANIFEST"
mv "$out/CENSUS.tmp" "$out/CENSUS"

revision=$(git -C "$vixen" rev-parse HEAD)
printf '%s\n' "$revision" > "$out/REVISION"

echo "collect.sh: Vixen at $revision"
echo "collect.sh: $count documents, $lines lines, into $out/documents"
echo "collect.sh: wrote $out/MANIFEST and $out/CENSUS"
