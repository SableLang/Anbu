# Conformance suites

Each suite is fetched by a script here, read as data by `@test(arguments:)`,
and never committed: the data goes to `tools/conformance/data`, which
`.gitignore` leaves out. Treat everything downloaded as untrusted — it is
read, never executed.

| Area | Suite | Source |
|---|---|---|
| `layout/` | Yoga's and Taffy's fixtures | facebook/yoga, DioxusLabs/taffy |
| `css/` | the parsing tests for each CSS module ACSS targets — Syntax 3, Selectors 4, Cascade 5, Nesting 1, Scoping 1, Containment 3, Conditional 4, Media Queries 4, Values 4, Color 4, `@property` | web-platform-tests/wpt |
| `text/` | UAX #14 line breaking, UAX #9 bidi | unicode.org |
| `shaping/` | HarfBuzz's shaping cases | harfbuzz/harfbuzz |
| `styling/` | every stylesheet of Vixen's editor and tests | ~/Projects/Vixen |
| `markup/` | every markup document of Vixen's editor, samples and tests | ~/Projects/Vixen |

A small set of passing cases, and the fonts they need, may live under
`tests/` where the licence allows it and the size is measured in kilobytes.

Each script takes `--out <dir>` (default `data/<area>`), is repeatable, and
prints what it fetched and the revision it fetched it at. Nothing here runs
in the unit-test job: the suites run nightly, or when their paths change
(`.github/workflows/conformance.yml`). A test that reads a suite skips with
the reason when its data is absent, so `sable test` on a fresh checkout is
green and says which script to run.

## The four that exist

| Script | What it does |
|---|---|
| `layout/fetch.py` | downloads Yoga and Taffy at pinned revisions and converts their committed generated tests — Yoga's `tests/generated/*.cpp`, Taffy's `tests/xml/**/*.xml` — into one JSON file per case, plus an `index.json` a runner filters on. Python 3's standard library alone; run it as `python3 -I tools/conformance/layout/fetch.py` |
| `css/fetch.sh` | sparse-clones web-platform-tests at a pinned revision for the CSS modules ACSS targets, and extracts `test_valid_selector` / `test_invalid_selector` / `test_valid_forgiving_selector` into `selectors.tsv`, `test_valid_rule` / `test_invalid_rule` into `rules.tsv`, and `test_valid_value` / `test_invalid_value` into `values.tsv` |
| `styling/collect.sh` | copies every `.vcss` Vixen tracks (as `.acss`: the extension is renamed) and `CombinatorPairs.txt`, the census ExCSS gave Vixen of them |
| `markup/collect.sh` | copies every `.vxml` Vixen tracks (as `.axml`: the extension is renamed) and writes `CENSUS`, the count of each header directive of each document, read from the text with grep |

`css/fetch.sh` and `layout/fetch.py` run in CI; `styling/collect.sh` and
`markup/collect.sh` read a Vixen checkout on the machine (`--vixen`, or
`VIXEN_ROOT`) rather than downloading anything, so they run locally and CI
does not pretend to have run them.

⚠ **Both layout suites' expected numbers come from Chrome**, which is what
makes them worth passing — and Chrome's own geometry is fixed-point in
sixty-fourths of a pixel, so a fixture compared unrounded is only ever right
to within one of those. The comparison allows that much, and the handful of
cases where a suite and the pass genuinely disagree are named one at a time
in `tests/LayoutDivergences.txt`, with what each one disagrees about. None of
them is skipped: a fixture a row names is laid out and compared like any
other and is expected to disagree, so the suite fails the day one starts to
agree and the row should come out. What IS skipped is a fixture that cannot
run — one needing a mode this pass has not got — and nothing is skipped
without a reason said.

⚠ **WPT's selector verdict is a browser's, not a grammar's.**
`querySelector` knows which pseudo-classes a browser implements, so
`:not(:unknownpseudo)` is invalid there and cannot be here. Those
disagreements are enumerated one by one, with reasons, in
`tests/WptSelectorDifferences.txt`; anything not in that file fails the
suite, and so does a row there that has started to agree. Every row is Anbu
taking a selector a browser refuses — nothing a browser takes is refused.

⚠ **WPT has no parse data for `@media`, `@supports` or `@container`.** Those
are tested there through CSSOM — `CSS.supports(…)`, `matchMedia(…)`, a style
element a browser has already parsed — which is behaviour and not cases a
parser can be held to. `AcssParserTests` covers their parsing instead.

⚠ **The markup census is of the headers, and only of the headers.** Nothing
that is not a parser can count the elements of a document: a `@code` body's
doc comments are full of `<summary>` tags, and a count that called those
elements would agree with no parser at all. So `CENSUS` holds the six header
directives of each document and `AxmlParserTests` holds its trees to them,
while the two claims that need no second implementation are made over the
whole corpus — every document parses with no diagnostic, which is the
verdict Vixen's own build gives them, and every document comes back byte
for byte.

⚠ **One document does not parse clean, and it is C# rather than AXML.**
`tests/VixenCodeBodyDifferences.txt` enumerates it with the reason: a C#
interpolated string puts its holes in braces, so a nested string literal
inside a hole pairs its quotes the other way round and the scan for the
`@code` body's closing brace runs past it. Sable writes the same thing
`"\(x.format("0.###"))"`, which parses. The suite fails on any diagnostic
that file does not enumerate, and on any row in it that has started to
agree.
