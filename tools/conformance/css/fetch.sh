#!/bin/sh
# Fetches the web-platform-tests parsing tests for every CSS module ACSS
# targets, and extracts the cases a Sable test can read as data.
#
# The data is downloaded, treated as untrusted, never executed and never
# committed: it goes under tools/conformance/data, which .gitignore leaves
# out. Nothing here runs anything from the clone — the files are read by awk
# and nothing else.
#
# What is extracted, from the helpers WPT's
# css/support/parsing-testcommon.js declares:
#
#   test_valid_selector(s) / test_invalid_selector(s)  -> selectors.tsv
#   test_valid_forgiving_selector(s)                   -> selectors.tsv
#   test_valid_rule(r)     / test_invalid_rule(r)      -> rules.tsv
#   test_valid_value(p, v) / test_invalid_value(p, v)  -> values.tsv
#
# and, for grid-template-areas alone, those two and grid-definition's
# testGridTemplateAreas with the serialization each asserts
#                                                    -> grid-areas.tsv
# and the '@container' prelude cases of container-queries' own helpers
#                                                    -> container-queries.tsv
# and the '@scope' preludes and evaluation templates of css-cascade
#                                       -> scope-rules.tsv, scope-evaluation.tsv
# and the '@property' syntax and initial-value cases -> property-syntax.tsv
# and the '@supports' cases of CSS.supports()          -> supports.tsv
#
# selectors.tsv and rules.tsv hold '<what><TAB>valid|invalid<TAB>case<TAB>source'
# and are what this module answers for; values.tsv holds
# '<what><TAB>valid|invalid<TAB>property<TAB>case<TAB>source' and is the
# per-property parser's (#7), fetched here so that one script fetches the
# suite once.
#
# ⚠ These helpers are every generic parsing case WPT has for the
# modules in #6's table. '@media' is tested there through CSSOM
# ('matchMedia(…)'), which is behavior and not parse data, and its parsing
# is covered by AcssParserTests instead. '@container' and '@supports' are
# the exceptions: a container case is one string handed to a helper whose
# assertion its name says, and a 'CSS.supports(…)' case is one or two string
# literals compared with a literal true or false, so both are data.
#
# Usage: tools/conformance/css/fetch.sh [--out DIR] [--revision SHA] [--keep]
#
#   --out DIR       where to put it (default tools/conformance/data/css of the
#                   repository this script is in); the clone goes to DIR/wpt, which must not be there already
#                   unless this script made it
#   --revision SHA  the WPT commit to pin (default: the tip of master)
#   --keep          keep the clone, for later runs to bring up to date rather
#                   than clone again: they keep it too. Without it, it is
#                   removed at the end, also where the run failed.
#
# What was in DIR stays as it is until every file has been extracted: a run
# that fails changes none of them.
set -eu

# Bytes are all these tools need, and macOS' awk stops at the first that is
# not UTF-8 in a locale that is.
LC_ALL=C
export LC_ALL

out=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)/tools/conformance/data/css
revision=
keep=0

while [ $# -gt 0 ]; do
    case $1 in
        --out | --revision)
            if [ -z "${2:-}" ]; then
                if [ "$1" = --out ]; then what="a directory"; else what="a commit"; fi
                echo "fetch.sh: $1 needs $what" >&2
                exit 2
            fi
            if [ "$1" = --out ]; then out=$2; else revision=$2; fi
            shift 2
            ;;
        --keep) keep=1; shift ;;
        -h|--help) sed -n '2,/^set -eu$/{/^#/p;}' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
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
css/css-grid/parsing
css/css-grid/grid-definition
"

mkdir -p -- "$out"
# A whole path: awk takes 'a=b/file' for an assignment, and no path that
# starts at the root.
out=$(CDPATH= cd -- "$out" && pwd)
clone=$out/wpt
ANBU_CLONE=$clone
export ANBU_CLONE

# The clone's own '.git' says that it was made here, and whether it is to be
# kept: 'kept' or 'temporary'. Nothing without that file is touched.
marker=$clone/.git/made-by-anbu-fetch
# Whether this run made the folder, for the time before the marker is there.
made=0
new=

cleanup() {
    status=$?
    trap - EXIT HUP INT TERM
    if [ -n "$new" ]; then
        rm -rf "$new"
    fi
    if [ "$made" -eq 1 ] && [ ! -f "$marker" ]; then
        rm -rf "$clone"
    fi
    # The cases are extracted; the clone is 300 MB of HTML nobody reads again.
    if [ -f "$marker" ] && [ "$(cat "$marker")" = temporary ]; then
        rm -rf "$clone"
    fi
    exit "$status"
}

if [ -L "$clone" ] || { [ -e "$clone" ] && [ ! -f "$marker" ]; }; then
    echo "fetch.sh: $clone is there already and was not made by this script: it is left as it is. Move it, or give another --out" >&2
    exit 1
fi

trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

if [ -f "$marker" ]; then
    echo "fetch.sh: bringing the clone in $clone up to date"
else
    echo "fetch.sh: cloning web-platform-tests (blobless, sparse) into $clone"
    mkdir "$clone"
    made=1
    git init --quiet "$clone"
    echo temporary > "$marker"
    git -C "$clone" remote add origin https://github.com/web-platform-tests/wpt.git
fi
if [ "$keep" -eq 1 ]; then
    echo kept > "$marker"
fi

git -C "$clone" sparse-checkout init --cone
# shellcheck disable=SC2086
git -C "$clone" sparse-checkout set $directories
git -C "$clone" fetch --quiet --filter=blob:none --depth 1 origin "${revision:-refs/heads/master}"
git -C "$clone" checkout --quiet --detach FETCH_HEAD

pinned=$(git -C "$clone" rev-parse HEAD)
when=$(git -C "$clone" show -s --format=%cI HEAD)

# ---- Extraction -----------------------------------------------------------

# Every file is written here first, and put in place with the others once all
# of them are there.
new=$(mktemp -d "$out/.new-XXXXXX")

# What the programs below share. Each reads JavaScript a line at a time.
#
#   uncommented(s)  the line without its comments: '//', '/* */' and
#                   '<!-- -->', the last two over several lines. One in a
#                   string is none, as in "http://…". It is asked for each
#                   line of a file, once, as it keeps where it is in one.
#   place(file)     the file's path in the clone: what is before it is taken
#                   off as text, whatever characters it has.
#   ends(s)         whether what follows a literal ends the argument: a ','
#                   or a ')'. After anything else, as the '+' of
#                   ":is(" + x + ")", the literal is not all of the case.
shared='
    function uncommented(s,   i, c, n, quote, out) {
        if (FNR == 1) inside = ""
        if (inside == "" && !index(s, "//") && !index(s, "/*") && !index(s, "<!--")) return s
        out = ""
        quote = ""
        n = length(s)
        for (i = 1; i <= n; i++) {
            if (inside != "") {
                if (substr(s, i, length(inside)) == inside) { i += length(inside) - 1; inside = ""; out = out " " }
                continue
            }
            c = substr(s, i, 1)
            if (c == "\\") { out = out c substr(s, i + 1, 1); i++; continue }
            if (quote != "") { if (c == quote) quote = "" }
            else if (c == "\"" || c == "\047" || c == "`") quote = c
            else if (substr(s, i, 2) == "//") return out
            else if (substr(s, i, 2) == "/*") { inside = "*/"; i++; continue }
            else if (substr(s, i, 4) == "<!--") { inside = "-->"; i += 3; continue }
            out = out c
        }
        return out
    }
    function place(file) {
        prefix = ENVIRON["ANBU_CLONE"] "/"
        return index(file, prefix) == 1 ? substr(file, length(prefix) + 1) : file
    }
    function ends(s) { return s ~ /^[ \t]*[,)]/ }
'

# A '.tentative.' file tests a proposal nobody has agreed to, by WPT's own
# convention, and a '-ref.html' is a rendering reference with no cases in it.
find "$clone/css" \( -name '*.html' -o -name '*.js' \) \
    ! -name '*.tentative.*' ! -name '*-ref.html' -print | sort > "$new/.files"

# Reads the first string literal of each test_(valid|invalid)_<what> call and
# writes '<what><TAB>valid|invalid<TAB>text<TAB>source'. The text is escaped
# so that a case is one line: '\\' for a backslash, '\n', '\t' and '\r'.
#
# A case whose literal this cannot read exactly — a template literal, a
# variable, a '\u', '\x' or '\0' escape, one joined to something else — is
# counted and left out rather than guessed at, and the count is printed. A
# call in a comment is no case. Nothing is run: awk reads.
extract() {
    tr '\n' '\0' < "$new/.files" | xargs -0 awk -v want="$1" -v second="${2:-0}" "$shared"'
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
            source = place(FILENAME)
            line = uncommented($0)
            while (match(line, "test_(valid|invalid)_" want "[ \t]*\\(")) {
                head = substr(line, RSTART, RLENGTH)
                validity = (index(head, "_valid_") > 0) ? "valid" : "invalid"
                rest = substr(line, RSTART + RLENGTH)
                line = rest
                sub(/^[ \t]+/, "", rest)
                body = literal(rest, 1)
                if (body == "\001" || !ends(substr(rest, ending + 1))) { skipped++; continue }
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
                if (body == "\001" || !ends(substr(tail, ending + 1))) { skipped++; continue }
                text = unescape(body)
                if (text == "\001" || text == "") { skipped++; continue }
                printf "%s\t%s\t%s\t%s\t%s\n", want, validity, encode(first), encode(text), source
                kept++
            }
        }
        END { printf "#counts\t%d\t%d\n", kept + 0, skipped + 0 }
    '
}

collect() {
    file=$1
    second=$2
    shift 2
    : > "$new/.raw"
    for want in "$@"; do
        extract "$want" "$second" >> "$new/.raw"
    done
    grep -v '^#counts' "$new/.raw" | sort -u > "$file"
    kept=$(awk -F'\t' '$1 == "#counts" { k += $2 } END { print k + 0 }' "$new/.raw")
    skipped=$(awk -F'\t' '$1 == "#counts" { s += $3 } END { print s + 0 }' "$new/.raw")
    rm -f "$new/.raw"
    unique=$(wc -l < "$file" | tr -d ' ')
    echo "fetch.sh: $(basename "$file") — $unique unique cases ($kept read, $skipped left out as unreadable literals)"
}

collect "$new/selectors.tsv" 0 selector forgiving_selector
collect "$new/rules.tsv" 0 rule
collect "$new/values.tsv" 1 value
rm -f "$new/.files"

# grid-template-areas, for Anbu.Layout's GridAreaTemplate (#63): every
# case of the two parsing files' test_valid_value / test_invalid_value and
# of grid-support-grid-template-areas-001.html's
# TestingUtils.testGridTemplateAreas(id, written, serialized), as
# 'valid|invalid<TAB>written<TAB>serialized<TAB>source', escaped as above.
# A testGridTemplateAreas case serialized as 'none' that was not written
# 'none' is a refusal; a test_valid_value with no third literal serializes
# as written. Read by awk, never run.
areas() {
    awk "$shared"'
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
        # Reads the string literals of one call, from just past its "(",
        # into args[1..n]; answers n, or -1 where one is not a plain literal.
        function literals(s,   n, i, c, quote, body, depth) {
            n = 0
            i = 1
            while (i <= length(s)) {
                c = substr(s, i, 1)
                if (c == ")") return n
                if (c == " " || c == "\t" || c == ",") { i++; continue }
                if (c != "\"" && c != "'"'"'") return -1
                quote = c
                body = ""
                i++
                while (i <= length(s)) {
                    c = substr(s, i, 1)
                    if (c == "\\") {
                        c = substr(s, i + 1, 1)
                        if (c == "n") body = body "\n"
                        else if (c == "t") body = body "\t"
                        else if (c == "u" || c == "x" || c == "0") return -1
                        else body = body c
                        i += 2
                        continue
                    }
                    if (c == quote) break
                    body = body c
                    i++
                }
                if (i > length(s)) return -1
                args[++n] = body
                i++
            }
            return -1
        }
        {
            source = place(FILENAME)
            line = uncommented($0)
            args[1] = ""
            if (match(line, "test_(valid|invalid)_value[ \t]*\\(")) {
                validity = (index(substr(line, RSTART, RLENGTH), "_valid_") > 0) ? "valid" : "invalid"
                n = literals(substr(line, RSTART + RLENGTH))
                if (args[1] != "" && args[1] != "grid-template-areas") next
                if (n < 2) { skipped++; next }
                printf "%s\t%s\t%s\t%s\n", validity, encode(args[2]), encode(n >= 3 ? args[3] : (validity == "valid" ? args[2] : "")), source
            } else if (match(line, "testGridTemplateAreas[ \t]*\\(")) {
                n = literals(substr(line, RSTART + RLENGTH))
                if (n != 3) { skipped++; next }
                validity = (args[3] == "none" && args[2] != "none") ? "invalid" : "valid"
                printf "%s\t%s\t%s\t%s\n", validity, encode(args[2]), encode(validity == "valid" ? args[3] : ""), source
            }
        }
        END { if (skipped > 0) printf "fetch.sh: grid-areas.tsv left out %d calls it could not read\n", skipped > "/dev/stderr" }
    ' "$clone/css/css-grid/parsing/grid-template-areas-valid.html" \
      "$clone/css/css-grid/parsing/grid-template-areas-invalid.html" \
      "$clone/css/css-grid/grid-definition/grid-support-grid-template-areas-001.html" \
      > "$new/grid-areas.tsv"
    echo "fetch.sh: grid-areas.tsv — $(wc -l < "$new/grid-areas.tsv" | tr -d ' ') cases"
}
areas

# '@container', for Anbu.Styling's container queries (#49): every case of
# container-queries/at-container-parsing.html's helpers, as
# '<helper><TAB>case<TAB>source', escaped as above. The helper says what WPT
# asserts of the case (cq-testcommon.js, read, never run):
#
#   cq_condition_known / cq_condition_unknown / cq_condition_invalid
#       '@container name <case> {}' parses, and '(<case>) or (not (<case>))'
#       is true / is unknown / the rule does not parse;
#   cq_rule_valid / cq_rule_invalid    '@container <case> {}' parses or not;
#   container_name_valid / container_name_invalid
#                                      '@container <case> not (width) {}'.
#
# Only single-literal calls are read; anything else is left out and counted.
containers() {
    awk "$shared"'
        function encode(s,   out, i, c, n) {
            out = ""
            n = length(s)
            for (i = 1; i <= n; i++) {
                c = substr(s, i, 1)
                if (c == "\\") { out = out "\\\\"; continue }
                if (c == "\t") { out = out "\\t"; continue }
                out = out c
            }
            return out
        }
        {
            source = place(FILENAME)
            line = uncommented($0)
            if (!match(line, "^[ \t]*test_(cq_condition_(known|unknown|invalid)|cq_rule_(valid|invalid)|container_name_(valid|invalid))[ \t]*\\(")) next
            head = substr(line, RSTART, RLENGTH)
            sub(/^[ \t]*test_/, "", head)
            sub(/[ \t]*\($/, "", head)
            rest = substr(line, RSTART + RLENGTH)
            quote = substr(rest, 1, 1)
            if (quote != "\"" && quote != "'"'"'") { skipped++; next }
            body = substr(rest, 2)
            end = index(body, quote)
            if (end == 0) { skipped++; next }
            text = substr(body, 1, end - 1)
            if (index(text, "\\") > 0 || substr(body, end + 1, 1) != ")") { skipped++; next }
            printf "%s\t%s\t%s\n", head, encode(text), source
            kept++
        }
        END { if (skipped > 0) printf "fetch.sh: container-queries.tsv left out %d calls it could not read\n", skipped > "/dev/stderr" }
    ' "$clone/css/css-conditional/container-queries/at-container-parsing.html" \
      > "$new/container-queries.tsv"
    echo "fetch.sh: container-queries.tsv — $(wc -l < "$new/container-queries.tsv" | tr -d ' ') cases"
}
containers

# '@scope', for Anbu.Styling's scoped cascade (#50), from two files of
# css-cascade, read by awk and never run:
#
#   at-scope-parsing.html's test_valid / test_invalid, the prelude each is
#   handed, as 'valid|invalid<TAB>prelude<TAB>source'  -> scope-rules.tsv
#
#   scope-evaluation.html's templates, one line each, as
#   'description<TAB>style<TAB>markup<TAB>assertions<TAB>source', where the
#   assertions are 'green <selector>' or 'not <selector>' joined by '\n'
#   (each the argument of assert_green / assert_not_green, the selector a
#   querySelector on <main>). A template whose script asserts anything else
#   is left out and counted.                          -> scope-evaluation.tsv
scopes() {
    awk "$shared"'
        {
            source = place(FILENAME)
            line = uncommented($0)
            if (!match(line, "^[ \t]*test_(valid|invalid)\\(")) next
            validity = (index(line, "test_valid") > 0) ? "valid" : "invalid"
            rest = substr(line, RSTART + RLENGTH)
            quote = substr(rest, 1, 1)
            if (quote != "'"'"'" && quote != "\"") { skipped++; next }
            body = substr(rest, 2)
            end = index(body, quote)
            if (end == 0) { skipped++; next }
            text = substr(body, 1, end - 1)
            if (index(text, "\\") > 0 || !ends(substr(body, end + 1))) { skipped++; next }
            printf "%s\t%s\t%s\n", validity, text, source
        }
        END { if (skipped > 0) printf "fetch.sh: scope-rules.tsv left out %d calls it could not read\n", skipped > "/dev/stderr" }
    ' "$clone/css/css-cascade/at-scope-parsing.html" > "$new/scope-rules.tsv"
    echo "fetch.sh: scope-rules.tsv — $(wc -l < "$new/scope-rules.tsv" | tr -d ' ') cases"

    awk "$shared"'
        function encode(s,   out, i, c, n) {
            out = ""
            n = length(s)
            for (i = 1; i <= n; i++) {
                c = substr(s, i, 1)
                if (c == "\\") { out = out "\\\\"; continue }
                if (c == "\t") { out = out "\\t"; continue }
                if (c == "\n") { out = out "\\n"; continue }
                out = out c
            }
            return out
        }
        BEGIN { state = "" }
        {
            source = place(FILENAME)
            line = $0
            if (state == "" && line ~ /^<template>/) { state = "template"; style = ""; markup = ""; next }
            if (state == "template" && line ~ /^[ \t]*<style>/) { state = "style"; next }
            if (state == "style") {
                if (line ~ /^[ \t]*<\/style>/) { state = "template"; next }
                style = style line "\n"
                next
            }
            if (state == "template") {
                if (line ~ /^<\/template>/) { state = "script"; asserts = ""; other = 0; next }
                markup = markup line "\n"
                next
            }
            if (state == "script") {
                if (match(line, /assert_(not_)?green\(.[^)]*.\)/)) {
                    call = substr(line, RSTART, RLENGTH)
                    kind = (index(call, "assert_not_green") > 0) ? "not" : "green"
                    sub(/^assert_(not_)?green\(./, "", call)
                    sub(/.\)$/, "", call)
                    asserts = asserts (asserts == "" ? "" : "\n") kind " " call
                } else if (line ~ /assert_/) {
                    other = 1
                }
                if (match(line, /^}, ['"'"'"].*['"'"'"]\);/)) {
                    description = substr(line, 5, RLENGTH - 7)
                    if (other || asserts == "") { skipped++ }
                    else {
                        printf "%s\t%s\t%s\t%s\t%s\n", encode(description), encode(style), encode(markup), encode(asserts), source
                    }
                    state = ""
                }
            }
        }
        END { if (skipped > 0) printf "fetch.sh: scope-evaluation.tsv left out %d templates that assert something else\n", skipped > "/dev/stderr" }
    ' "$clone/css/css-cascade/scope-evaluation.html" > "$new/scope-evaluation.tsv"
    echo "fetch.sh: scope-evaluation.tsv — $(wc -l < "$new/scope-evaluation.tsv" | tr -d ' ') templates"
}
scopes

# '@property', for Anbu.Styling's registered custom properties (#51):
# css-properties-values-api/register-property-syntax-parsing.html's
# assert_valid(syntax, initial) and assert_invalid(syntax, initial) — whether
# a registration of that syntax with that initial value is valid — as
# 'valid|invalid<TAB>syntax<TAB>initial<TAB>source', escaped as above. A call
# whose literals this cannot read exactly is left out and counted. Read by
# awk, never run.                                    -> property-syntax.tsv
properties() {
    awk "$shared"'
        function encode(s,   out, i, c, n) {
            out = ""
            n = length(s)
            for (i = 1; i <= n; i++) {
                c = substr(s, i, 1)
                if (c == "\\") { out = out "\\\\"; continue }
                if (c == "\t") { out = out "\\t"; continue }
                if (c == "\n") { out = out "\\n"; continue }
                if (c == "\r") { out = out "\\r"; continue }
                out = out c
            }
            return out
        }
        # One JavaScript string literal at the start of s: its value, with
        # "rest" left after it; "\001" where it is not one this can read.
        function literal(s,   quote, body, i, c) {
            sub(/^[ \t]*/, "", s)
            quote = substr(s, 1, 1)
            if (quote != "\"" && quote != "'"'"'") return "\001"
            body = ""
            for (i = 2; i <= length(s); i++) {
                c = substr(s, i, 1)
                if (c == "\\") {
                    i++
                    c = substr(s, i, 1)
                    if (c == "n") body = body "\n"
                    else if (c == "t") body = body "\t"
                    else if (c == "r") body = body "\r"
                    else if (c == "u" || c == "x" || c == "0") return "\001"
                    else body = body c
                    continue
                }
                if (c == quote) { rest = substr(s, i + 1); return body }
                body = body c
            }
            return "\001"
        }
        {
            source = place(FILENAME)
            line = uncommented($0)
            if (!match(line, /^[ \t]*assert_(valid|invalid)\(/)) next
            validity = (index(line, "assert_valid") > 0) ? "valid" : "invalid"
            syntax = literal(substr(line, RSTART + RLENGTH))
            if (syntax == "\001" || !ends(rest)) { skipped++; next }
            after = rest
            sub(/^[ \t]*,/, "", after)
            initial = literal(after)
            if (initial == "\001" || !ends(rest)) { skipped++; next }
            printf "%s\t%s\t%s\t%s\n", validity, encode(syntax), encode(initial), source
        }
        END { if (skipped > 0) printf "fetch.sh: property-syntax.tsv left out %d calls it could not read\n", skipped > "/dev/stderr" }
    ' "$clone/css/css-properties-values-api/register-property-syntax-parsing.html" > "$new/property-syntax.tsv"
    echo "fetch.sh: property-syntax.tsv — $(wc -l < "$new/property-syntax.tsv" | tr -d ' ') cases"
}
properties

# '@supports', for Anbu.Styling's SupportsCondition (#48): every
# 'assert_equals(CSS.supports(…), true|false)' of css-conditional's js/
# tests whose arguments are string literals, as
# '<true|false><TAB>condition|declaration<TAB>case<TAB>source', escaped as
# above. One argument is CSS.supports(conditionText), kept as written; two
# are CSS.supports(property, value), kept as 'property: value'. Read by awk,
# never run; a call with anything else in it is left out and counted.
supports() {
    awk "$shared"'
        function encode(s,   out, i, c, n) {
            out = ""
            n = length(s)
            for (i = 1; i <= n; i++) {
                c = substr(s, i, 1)
                if (c == "\\") { out = out "\\\\"; continue }
                if (c == "\t") { out = out "\\t"; continue }
                out = out c
            }
            return out
        }
        # The string literal at the start of rest, or "\001" where there is
        # none it can read exactly; after it, rest is what follows it.
        function literal(   quote, body, end, text) {
            sub(/^[ \t]*/, "", rest)
            quote = substr(rest, 1, 1)
            if (quote != "\"" && quote != "'"'"'") return "\001"
            body = substr(rest, 2)
            end = index(body, quote)
            if (end == 0) return "\001"
            text = substr(body, 1, end - 1)
            if (index(text, "\\") > 0) return "\001"
            rest = substr(body, end + 1)
            return text
        }
        {
            source = place(FILENAME)
            rest = uncommented($0)
            if (!match(rest, /assert_equals\([ \t]*CSS\.supports\(/)) next
            rest = substr(rest, RSTART + RLENGTH)
            first = literal()
            if (first == "\001") { skipped++; next }
            form = "condition"
            text = first
            if (rest ~ /^[ \t]*,/) {
                sub(/^[ \t]*,/, "", rest)
                second = literal()
                if (second == "\001") { skipped++; next }
                form = "declaration"
                text = first ": " second
            }
            if (!match(rest, /^[ \t]*\)[ \t]*,[ \t]*(true|false)[ \t]*\)/)) { skipped++; next }
            expected = substr(rest, RSTART, RLENGTH)
            expected = (expected ~ /true/) ? "true" : "false"
            printf "%s\t%s\t%s\t%s\n", expected, form, encode(text), source
        }
        END { if (skipped > 0) printf "fetch.sh: supports.tsv left out %d calls it could not read\n", skipped > "/dev/stderr" }
    ' "$clone"/css/css-conditional/js/CSS-supports-*.html > "$new/supports.tsv"
    echo "fetch.sh: supports.tsv — $(wc -l < "$new/supports.tsv" | tr -d ' ') cases"
}
supports

printf '%s\n' "$pinned" > "$new/REVISION"
{
    echo "web-platform-tests"
    echo "revision: $pinned"
    echo "committed: $when"
    echo "fetched: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "directories:"
    for directory in $directories; do
        echo "  $directory"
    done
} > "$new/MANIFEST"

# The old REVISION goes first and the new one comes last, so that a run ended
# in between leaves no files said to be of a revision they are not of.
rm -f "$out/REVISION" "$out/MANIFEST" "$new/.files"
for file in "$new"/*.tsv "$new/MANIFEST" "$new/REVISION"; do
    mv -f "$file" "$out/"
done

echo "fetch.sh: web-platform-tests at $pinned ($when)"
echo "fetch.sh: wrote $out/selectors.tsv, $out/rules.tsv, $out/values.tsv, $out/grid-areas.tsv, $out/container-queries.tsv, $out/scope-rules.tsv, $out/scope-evaluation.tsv, $out/property-syntax.tsv, $out/supports.tsv, $out/MANIFEST"
