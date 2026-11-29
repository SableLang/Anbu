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
in the unit-test job: the suites run nightly, or when their paths change.
