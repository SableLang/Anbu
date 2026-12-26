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
# anything. What is collected is what its HEAD holds. The documents are still data, read and never executed,
# and they are not committed — tools/conformance/data is left out of git.
#
# Usage: tools/conformance/markup/collect.sh [--out DIR] [--vixen DIR]
#
#   --out DIR    where to put it (default tools/conformance/data/markup)
#   --vixen DIR  the Vixen checkout (default $VIXEN_ROOT, else ~/Projects/Vixen)
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$here/../vixen.sh"

out=$(CDPATH= cd -- "$here/../../.." && pwd)/tools/conformance/data/markup
vixen=${VIXEN_ROOT:-$HOME/Projects/Vixen}
read_options "$@"
require_checkout
collect_into CENSUS

# As git defines the tree, not as the disk holds it: a .claude/worktrees
# checkout is arbitrary other work and belongs to nobody's census.
list_tracked
sed -n '/\.vxml$/p' "$hold/tracked" > "$hold/documents"
[ -s "$hold/documents" ] || say_no "$vixen tracks no .vxml files"

# The headers of one document: every line above its '@code' block that
# starts with a directive keyword. 'sed' stops at the '@code' line so that a
# body which writes '@using' in a string or a comment is not counted.
headers() {
    sed -n '1,/^@code/p' "$1" | grep -c "^@$2 " || true
}

count=0
lines=0
mkdir "$new/documents"
: > "$new/MANIFEST"
printf '# document\tcomponent\tnamespace\tusing\ttag\tinherits\tinject\n' > "$new/CENSUS"
while IFS= read -r document; do
    local_name=documents/$(flat "${document%.vxml}.axml")
    collected=$new/$local_name
    copy "$document" "$collected"
    printf '%s\t%s\n' "$document" "$local_name" >> "$new/MANIFEST"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "$local_name" \
        "$(headers "$collected" component)" \
        "$(headers "$collected" namespace)" \
        "$(headers "$collected" using)" \
        "$(headers "$collected" tag)" \
        "$(headers "$collected" inherits)" \
        "$(headers "$collected" inject)" >> "$new/CENSUS"
    count=$((count + 1))
    lines=$((lines + $(wc -l < "$collected" | tr -d ' ')))
done < "$hold/documents"

printf '%s\n' "$revision" > "$new/REVISION"
finish

echo "collect.sh: Vixen at $revision"
echo "collect.sh: $count documents, $lines lines, into $out/documents"
echo "collect.sh: wrote $out/MANIFEST and $out/CENSUS"
