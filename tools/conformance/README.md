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

A small set of passing cases, and the fonts they need, may live under
`tests/` where the licence allows it and the size is measured in kilobytes.

Each script takes `--out <dir>` (default `data/<area>`), is repeatable, and
prints what it fetched and the revision it fetched it at. Nothing here runs
in the unit-test job: the suites run nightly, or when their paths change
(`.github/workflows/conformance.yml`). A test that reads a suite skips with
the reason when its data is absent, so `sable test` on a fresh checkout is
green and says which script to run.

## The two that exist

| Script | What it does |
|---|---|
| `css/fetch.sh` | sparse-clones web-platform-tests at a pinned revision for the CSS modules ACSS targets, and extracts `test_valid_selector` / `test_invalid_selector` / `test_valid_forgiving_selector` into `selectors.tsv`, `test_valid_rule` / `test_invalid_rule` into `rules.tsv`, and `test_valid_value` / `test_invalid_value` into `values.tsv` |
| `styling/collect.sh` | copies every `.vcss` Vixen tracks (as `.acss`: the extension is renamed) and `CombinatorPairs.txt`, the census ExCSS gave Vixen of them |

`css/fetch.sh` runs in CI; `styling/collect.sh` reads a Vixen checkout on
the machine (`--vixen`, or `VIXEN_ROOT`) rather than downloading anything, so
it runs locally and CI does not pretend to have run it.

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
