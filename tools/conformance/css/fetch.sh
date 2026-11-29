#!/bin/sh
# Fetches the web-platform-tests parsing tests for every CSS module ACSS
# targets, and extracts the cases a Sable test can read as data.
#
# The data is downloaded, treated as untrusted, never executed and never
# committed: it goes under tools/conformance/data, which .gitignore leaves
# out. Nothing here runs anything from the clone — the files are read by awk
# and nothing else.
#
# What is extracted, from the three helpers WPT's
# css/support/parsing-testcommon.js declares:
#
#   test_valid_selector(s) / test_invalid_selector(s)  -> selectors.tsv
#   test_valid_rule(r)     / test_invalid_rule(r)      -> rules.tsv
#   test_valid_value(p, v) / test_invalid_value(p, v)  -> values.tsv
#
# selectors.tsv and rules.tsv hold '<what><TAB>valid|invalid<TAB>case<TAB>source'
# and are what this module answers for; values.tsv holds
# '<what><TAB>valid|invalid<TAB>property<TAB>case<TAB>source' and is the
# per-property parser's (#7), fetched here so that one script fetches the
# suite once.
#
# ⚠ These three helpers are every machine-readable parsing case WPT has for
# the modules in #6's table. '@media', '@supports' and '@container' are
# tested there through CSSOM — 'CSS.supports(…)', 'matchMedia(…)' and a
# style element a browser has already parsed — which is behaviour and not
# parse data, so nothing of them is extracted and this script does not
# pretend otherwise. Their parsing is covered by AcssParserTests instead.
#
# Usage: tools/conformance/css/fetch.sh [--out DIR] [--revision SHA] [--keep]
#
#   --out DIR       where to put it (default tools/conformance/data/css)
#   --revision SHA  the WPT commit to pin (default: the tip of master)
#   --keep          keep the clone; without it only the extracted data and
#                   the files it came from are kept
set -eu

out=tools/conformance/data/css
revision=
keep=0

while [ $# -gt 0 ]; do
    case $1 in
        --out) out=${2?--out needs a directory}; shift 2 ;;
        --revision) revision=${2?--revision needs a commit}; shift 2 ;;
        --keep) keep=1; shift ;;
        -h|--help) sed -n '2,27p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "fetch.sh: '$1' is not an option; --help says what is" >&2; exit 2 ;;
    esac
done

# The directories of the modules in #6's table, plus the helper the cases are
# written against. Everything else of WPT's 100,000 files is left unfetched.
directories="
css/support
css/css-syntax
css/selectors
css/css-cascade
css/css-nesting
css/css-scoping
css/css-contain
css/css-conditional
css/mediaqueries
css/css-values
css/css-color
css/css-properties-values-api
"

mkdir -p "$out"
clone=$out/wpt

if [ -d "$clone/.git" ]; then
    echo "fetch.sh: reusing the clone in $clone"
else
    echo "fetch.sh: cloning web-platform-tests (blobless, sparse) into $clone"
    rm -rf "$clone"
    git clone --quiet --filter=blob:none --no-checkout --depth 1 \
        https://github.com/web-platform-tests/wpt.git "$clone"
fi

git -C "$clone" sparse-checkout init --cone
# shellcheck disable=SC2086
git -C "$clone" sparse-checkout set $directories

if [ -n "$revision" ]; then
    git -C "$clone" fetch --quiet --filter=blob:none --depth 1 origin "$revision"
    git -C "$clone" checkout --quiet "$revision"
else
    git -C "$clone" checkout --quiet FETCH_HEAD 2>/dev/null || git -C "$clone" checkout --quiet master
fi

pinned=$(git -C "$clone" rev-parse HEAD)
when=$(git -C "$clone" show -s --format=%cI HEAD)

# ---- Extraction -----------------------------------------------------------

# A '.tentative.' file tests a proposal nobody has agreed to, by WPT's own
# convention, and a '-ref.html' is a rendering reference with no cases in it.
find "$clone/css" \( -name '*.html' -o -name '*.js' \) \
    ! -name '*.tentative.*' ! -name '*-ref.html' -print | LC_ALL=C sort > "$out/.files"

# Reads the first string literal of each test_(valid|invalid)_<what> call and
# writes '<what><TAB>valid|invalid<TAB>text<TAB>source'. The text is escaped
# so that a case is one line: '\\' for a backslash, '\n', '\t' and '\r'.
#
# A case whose literal this cannot read exactly — a template literal, a
# variable, a '\u', '\x' or '\0' escape — is counted and left out rather
# than guessed at, and the count is printed. Nothing is run: awk reads.
extract() {
    xargs awk -v want="$1" -v second="${2:-0}" -v prefix="$clone/" '
        function unescape(s,   out, i, c, n) {
            out = ""
            n = length(s)
            for (i = 1; i <= n; i++) {
                c = substr(s, i, 1)
                if (c != "\\") { out = out c; continue }
                i++
                c = substr(s, i, 1)
                if (c == "n") { out = out "\n"; continue }
                if (c == "t") { out = out "\t"; continue }
                if (c == "r") { out = out "\r"; continue }
                if (c == "u" || c == "x" || c == "0") return "\001"
                out = out c
            }
            return out
        }
        function encode(s,   out, i, c, n) {
            out = ""
            n = length(s)
            for (i = 1; i <= n; i++) {
                c = substr(s, i, 1)
                if (c == "\\") { out = out "\\\\"; continue }
                if (c == "\n") { out = out "\\n"; continue }
                if (c == "\t") { out = out "\\t"; continue }
                if (c == "\r") { out = out "\\r"; continue }
                out = out c
            }
            return out
        }
        function literal(s, at,   body, closed, i, c, quote) {
            quote = substr(s, at, 1)
            if (quote != "\"" && quote != "'"'"'") return "\001"
            body = ""
            closed = 0
            for (i = at + 1; i <= length(s); i++) {
                c = substr(s, i, 1)
                if (c == "\\") { body = body c substr(s, i + 1, 1); i++; continue }
                if (c == quote) { closed = 1; break }
                body = body c
            }
            if (!closed) return "\001"
            ending = i
            return body
        }
        {
            source = FILENAME
            sub(prefix, "", source)
            line = $0
            while (match(line, "test_(valid|invalid)_" want "[ \t]*\\(")) {
                head = substr(line, RSTART, RLENGTH)
                validity = (index(head, "_valid_") > 0) ? "valid" : "invalid"
                rest = substr(line, RSTART + RLENGTH)
                line = rest
                sub(/^[ \t]+/, "", rest)
                body = literal(rest, 1)
                if (body == "\001") { skipped++; continue }
                first = unescape(body)
                if (first == "\001" || first == "") { skipped++; continue }
                if (second == 0) {
                    printf "%s\t%s\t%s\t%s\n", want, validity, encode(first), source
                    kept++
                    continue
                }
                # In test_valid_value the case is the second literal, and
                # the first names the property it is for.
                tail = substr(rest, ending + 1)
                sub(/^[ \t]*,[ \t]*/, "", tail)
                body = literal(tail, 1)
                if (body == "\001") { skipped++; continue }
                text = unescape(body)
                if (text == "\001" || text == "") { skipped++; continue }
                printf "%s\t%s\t%s\t%s\t%s\n", want, validity, encode(first), encode(text), source
                kept++
            }
        }
        END { printf "#counts\t%d\t%d\n", kept + 0, skipped + 0 }
    ' < "$out/.files"
}

collect() {
    file=$1
    second=$2
    shift 2
    : > "$out/.raw"
    for want in "$@"; do
        extract "$want" "$second" >> "$out/.raw"
    done
    grep -v '^#counts' "$out/.raw" | LC_ALL=C sort -u > "$file"
    kept=$(awk -F'\t' '$1 == "#counts" { k += $2 } END { print k + 0 }' "$out/.raw")
    skipped=$(awk -F'\t' '$1 == "#counts" { s += $3 } END { print s + 0 }' "$out/.raw")
    rm -f "$out/.raw"
    unique=$(wc -l < "$file" | tr -d ' ')
    echo "fetch.sh: $(basename "$file") — $unique unique cases ($kept read, $skipped left out as unreadable literals)"
}

collect "$out/selectors.tsv" 0 selector forgiving_selector
collect "$out/rules.tsv" 0 rule
collect "$out/values.tsv" 1 value
rm -f "$out/.files"

printf '%s\n' "$pinned" > "$out/REVISION"
{
    echo "web-platform-tests"
    echo "revision: $pinned"
    echo "committed: $when"
    echo "fetched: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "directories:"
    for directory in $directories; do
        echo "  $directory"
    done
} > "$out/MANIFEST"

if [ "$keep" -eq 0 ]; then
    # The cases are extracted; the clone is 300 MB of HTML nobody reads again.
    rm -rf "$clone"
fi

echo "fetch.sh: web-platform-tests at $pinned ($when)"
echo "fetch.sh: wrote $out/selectors.tsv, $out/rules.tsv, $out/values.tsv, $out/MANIFEST"
