# Conformance suites

Each suite is fetched by a script here, read as data by `@test(arguments:)`,
and never committed: the data goes to `tools/conformance/data`, which
`.gitignore` leaves out. Treat everything downloaded as untrusted — it is
read, never executed.

| Area | Suite | Source |
|---|---|---|
| `layout/` | Yoga's and Taffy's fixtures, and WPT's check-layout tests of floats and subgrids; and our own fixtures of subgrids, grids, flex containers and orthogonal flows, as Chrome lays them out | facebook/yoga, DioxusLabs/taffy, web-platform-tests/wpt; Chrome on the machine |
| `css/` | the parsing tests for each CSS module ACSS targets — Syntax 3, Selectors 4, Cascade 5, Nesting 1, Scoping 1, Containment 3, Conditional 4, Media Queries 4, Values 4, Color 4, `@property` — and for Grid's properties and `grid-template-areas` | web-platform-tests/wpt |
| `text/` | UAX #14 line breaking, and CSS white-space processing, through `Anbu.Text` | unicode.org, web-platform-tests/wpt |
| `shaping/` | HarfBuzz's shaping cases, through `Anbu.Text` | harfbuzz/harfbuzz |
| `styling/` | every stylesheet of Vixen's editor and tests, and what Vixen's cascade resolves from them | ~/Projects/Vixen |
| `markup/` | every markup document of Vixen's editor, samples and tests | ~/Projects/Vixen |
| `utilities/` | every utility-class candidate of Vixen's editor, and what Vixen's own generator makes of each | ~/Projects/Vixen |
| `tailwind/` | every candidate of Tailwind v4's own utility and variant tests, and the CSS Tailwind makes of each (or its refusal), through `Anbu.Styling.Utilities` | tailwindlabs/tailwindcss |
| `generated/` | list items' markers, `@counter-style` and query containers, as Chrome lays our own fixtures out | Chrome on the machine |
| `inline/` | shared-line text, the bidirectional order across leaves, `unicode-bidi` and block-in-inline, as Chrome lays our own fixtures out | Chrome on the machine |
| `floats/` | the lines of a block's own text beside floats, as Chrome lays our own fixtures out | Chrome on the machine |
| `scales/` | d3's tick and nice tests, through `Anbu.Charts`' scales | d3/d3-array, d3/d3-scale |
| `markdown/` | CommonMark 0.31.2's own examples, through `CodeMarkup`'s reader | spec.commonmark.org |
| `painting/` | shadows, backgrounds, filters, transforms and other scenes, text decorations and the ink of vertical text, as Chrome draws our own fixtures | Chrome on the machine |

A small set of passing cases, and the fonts they need, may live under
`tests/` where the license allows it and the size is measured in kilobytes.

Each script says with `--help` what it takes, and is repeatable, whatever
folder it is run from. One that fetches or collects a suite takes
`--out <dir>` (default `data/<area>` here) and prints what it fetched and the
revision it fetched it at. One that measures in Chrome takes `--chrome <path>`,
writes to its files under `tests/`, and prints which Chrome it asked. They need
Python 3.9 or later and its standard library. Nothing here runs
in the unit-test job: the suites run nightly, or when their paths change
(`.github/workflows/conformance.yml`). A test that reads a suite skips with
the reason when its data is absent, so `sable test` on a fresh checkout is
green and says which script to run.

## The ones that exist

| Script | What it does |
|---|---|
| `download.py` | what the `fetch.py` scripts download with: tries again, after 2, 5, 15 and 30 seconds, where a server answers 429 or 5xx or the connection breaks, and fails at once on anything else. It also holds a download, and a copy in a cache (`data/<area>/cache`), to what the script pins: a damaged copy is said and downloaded again, and a download that is another file ends the run |
| `chrome.py` | what the scripts that ask Chrome share: where Chrome is found (`--chrome`, else `CHROME`, else the usual install paths or a headless shell Playwright installed; one that is named and cannot be run ends the script), the server the pages come from, and how Chrome is run. A page, font or picture that is not found ends the script before anything is written |
| `layout/fetch.py` | downloads Yoga and Taffy at pinned revisions and converts their committed generated tests — Yoga's `tests/generated/*.cpp`, Taffy's `tests/xml/**/*.xml` — into one JSON file per case, plus an `index.json` a runner filters on; and converts the web-platform-tests check-layout tests of floats and of subgrids (`css/css-grid/subgrid`) it names (`WPT_FILES`) into the same shape; a page that sets text in a font, a writing mode or a selector it does not read is kept as unparsed, with why. [layout/README.md](layout/README.md) has the shape and how many cases run |
| `layout/measure.py` | opens `layout/chrome.html` — our own fixtures: subgrids in every writing mode and direction, ordinary grids, flex containers, orthogonal flows, baselines, percentages and trees of them — in headless Chrome and writes each with the boxes Chrome gave it, in `layout/fetch.py`'s shape, to `tests/Layout/LayoutChromeCases.json`, committed. Read by `LayoutConformanceTests` (#402); a fixture Anbu answers otherwise on purpose is a row of `tests/Layout/LayoutDivergences.txt` |
| `css/fetch.sh` | sparse-clones web-platform-tests, at the tip of `master` unless `--revision` says otherwise, for the CSS modules ACSS targets, and extracts `test_valid_selector` / `test_invalid_selector` / `test_valid_forgiving_selector` into `selectors.tsv`, `test_valid_rule` / `test_invalid_rule` into `rules.tsv`, `test_valid_value` / `test_invalid_value` into `values.tsv`, and, from `css/css-grid`, every `grid-template-areas` case with the serialization it asserts into `grid-areas.tsv` (read by `GridAreaTemplateTests`, #63). The modules that read its data are `AcssParserTests`, `SelectorParserTests`, `GridAreaTemplateTests`, `StyleResolverTests` (scope evaluation), `ContainerQueryTests`, `ContainerTypeTests`, `StyleSheetLoaderTests` (scope rules), `PropertySyntaxTests`, `PropertySupportTests` (every value case of a property that is read; the cases that differ are rows of `tests/Styling/WptValueDifferences.txt`), `StyleValueParserTests` (the `rgb()` and `hsl()` ones, by the color they come to) and `SupportsConditionTests`, and the `css` job runs all of them |
| `styling/collect.sh` | copies every `.vcss` Vixen tracks (as `.acss`: the extension is renamed) and `CombinatorPairs.txt`, the census ExCSS gave Vixen of them; then builds Vixen.Ui from the checkout and runs `VixenCascade.cs` over every sheet alone and three stacks of them (the editor's themes, each sample's sheet over the controls' theme): a document made from each case's selectors, styled by Vixen's `UiDocument`, its tree and every element's resolved style written under `cases/` (`INDEX` lists them), and the selectors that match nothing in it listed in `UNMATCHED`. It needs the .NET 11 SDK (`dotnet`), and its build leaves `obj` folders in the checkout. Read by `CascadeConformanceTests`, which builds the same documents in Anbu; the differences in value are rows of `tests/Styling/VixenCascadeDifferences.txt`, which names the Vixen revision they are for |
| `markup/collect.sh` | copies every `.vxml` Vixen tracks (as `.axml`: the extension is renamed) and writes `CENSUS`, the count of each header directive of each document, read from the text with grep |
| `shaping/fetch.py` | downloads HarfBuzz 10.1.0 (the release Sable's own run of its shaper reads), checks its SHA-256, and digests `test/shape/data`'s in-house, AOTS and text-rendering-tests cases into `cases.tsv`: the cases Sable.Drawing's three tiers cover (Arabic, Hebrew, Indic, Khmer, Myanmar and the USE's scripts among them), each in the direction hb-shape is given or guesses, or down the page where it is given that, chosen by the same rules as Sable's `tools/conformance/drawing/shape.py` (ported into the script, which says at which version the two were compared last, its suites' `DISABLED` lists included), glyph names made ids from each font's `post`, each CFF font given a TrueType-flavored copy as Sable's runner gives one, and each font whose `cmap` is of format 10 or 13, which `Font` does not read (Rikarin/Sable#5634), a copy with one of format 12. `skipped.tsv` has every other line of the suites, with why. Read by `ShapingConformanceTests`; the cases that disagree on purpose are rows of `tests/Text/ShapingDifferences.txt` |
| `text/fetch.py` | downloads `LineBreakTest.txt` of Unicode 16.0.0 (the version of Sable 0.7.0's line-breaking tables) and checks its SHA-256. Read by `LineBreakConformanceTests`, which wraps each case at a width of zero, where `LineWrapper` takes every opportunity, and compares the lines' ends with the file's breaks; the cases that disagree on purpose would be rows of `tests/Text/LineBreakDifferences.txt` (there are none). UAX #9's own tests are Sable's: `Anbu.Text` resolves bidi with `Sable.Text`'s `BidiParagraph`, which passes all of `BidiTest.txt` and `BidiCharacterTest.txt` there. It then reads web-platform-tests' `css/css-text/white-space/` at a pinned revision and writes each testharness.js case that compares two spans' `offsetWidth` (text with white space to collapse, and the same text collapsed: equal in any font) to `white-space.tsv`, and each test file with its count of cases, and of the assertions that are none, to `white-space-files.tsv`. Read by `WhiteSpaceConformanceTests`; the files not run (reftests, crash tests), or not whole, are rows of `tests/Text/WptWhiteSpaceDifferences.txt`, each with its reason |
| `scales/fetch.py` | downloads six test files, each pinned by its SHA-256 — d3-array 3.2.4's ticks, tickIncrement and tickStep tests and d3-scale 4.0.2's linear, log and utcTime tests — and reads the assertions of the shapes it knows as text into `cases.tsv`, none of the JavaScript run; `skipped.tsv` has every other assertion, with why. Read by `ScaleConformanceTests`; the cases that disagree on purpose are rows of `tests/Charts/ScaleDifferences.txt` |
| `tailwind/fetch.py` | downloads `packages/tailwindcss/src/utilities.test.ts` and `variants.test.ts` of Tailwind CSS v4.3.3 (the release `DefaultTheme`'s theme is), each pinned by its SHA-256, and reads every ``expect(await run([...], css`...`))`` with its `toMatchInlineSnapshot(...)` or `toEqual('')` as text — none of the TypeScript is run — into `cases.tsv`: each candidate, the input sheet it was built against (`themes.tsv`), the theme variables the snapshot declares, and the rules whose selector names its class, or `refused`; `skipped.tsv` has every `expect(` and candidate left out, with why (an input sheet with `@utility` or `@custom-variant`, candidates built by code). Read by `TailwindConformanceTests`, which generates each candidate against a `ThemeTokens` of its input sheet alone and compares the two after normalizing both (theme `var()`s and `calc()` worked out, `--tw-*` chains as `composed`, logical properties as physical, one spelling of numbers, colors and selectors); every case that differs is a row of `tests/Styling.Utilities/TailwindDifferences.txt`, on purpose or a gap |
| `utilities/collect.sh` | replays Vixen's utility build step over the editor's participating assemblies: copies the `.cs`, `.vxml` and `.vcss` each scans and the editor's `@theme`, then builds Vixen's `Vixen.Ui.Styling.Utilities` from the checkout and runs its generator (`VixenUtilities.cs`) on every candidate one at a time (`CANDIDATES`, `RULES`), and on a probe of every family and variant under the default theme (`SURFACE`). It needs the .NET 11 SDK, and its build leaves `obj` folders in the checkout |
| `generated/measure.py` | serves the repository on a loopback port and opens `generated/generated.html` in headless Chrome at a device pixel ratio of 2, driven over the DevTools protocol on a pipe: for each fixture — an `ol` of `li`s in TestMono under a sheet of `list-style-*`, `::marker`, `counter-*` and `@counter-style` rules, or `p`s that are containers, their units and their `@container` queries — the page builds it and `DOMSnapshot.captureSnapshot` gives every element's border box and every `::marker`, `::before` and `::after` box's text and rectangle. The script writes them to `tests/GeneratedChromeCases.tsv`, which is committed, as `inline/`'s is. Read by `GeneratedContentConformanceTests`; the fixtures that disagree are rows of `tests/GeneratedChromeDifferences.txt` |
| `floats/measure.py` | opens `floats/float-lines.html` — our own fixtures of a block's text beside floats: left and right, wrapping and not, right to left and vertical — in headless Chrome and writes the block's border box and the rectangle of each line to `tests/FloatLinesCases.tsv`, committed. Read by `FloatLinesTests` |
| `inline/measure.py` | serves the repository on a loopback port and opens `inline/measure.html` in headless Chrome at the device pixel ratio the page's file is at, which builds each of our fixtures — a paragraph of text leaves, mixed directions, every `unicode-bidi` value, blocks inside spans, a span's own `::before` and `::after` (a node's CSS from its first `::` on) — in `tests/fonts`' TestMono and KufiTestArabic and prints every box's rectangles: a span's `getClientRects()`, a block's border box. The script writes what the page printed to `tests/Layout/InlineChromeCases.tsv`, which is committed — it is ours, small, and no CI runner has a browser to make it. Read by `InlineConformanceTests`; the fixtures that disagree are rows of `tests/Layout/InlineChromeDifferences.txt`, each excusing `all` of a fixture or only its boxes' `height`. `--page vertical` does the same with `inline/vertical.html` — vertical paragraphs in SableTestVert and TestMono in every `text-orientation`, `vertical-rl` and `vertical-lr`, wrapped, aligned, spaced, with inline boxes and each `vertical-align` — and adds each character's rectangle: `tests/Layout/VerticalChromeCases.tsv`, read by `VerticalTextConformanceTests`, whose differences are rows of `tests/Layout/VerticalChromeDifferences.txt` |
| `markdown/fetch.py` | downloads CommonMark 0.31.2's `spec.json`, checks its SHA-256, and writes each example's Markdown and HTML, escaped, to `cases.tsv`; nothing of it is run. With `--run` it then runs `MarkdownConformanceTests` and lists the examples that fail; a run that fails otherwise, or skips them, says so. Read by `MarkdownConformanceTests`, which writes each example with `CodeMarkup.html(keepingHtml: true)` and compares it with the spec's HTML as written; the examples that differ on purpose (GitHub's bare links) are rows of `tests/Controls.Advanced/CodeMarkup/MarkdownDifferences.txt` |
| `text/vertical_font.py` | downloads the font `tests/fonts/SableTestVert.otf` is cut from, at a pinned tag and checked against its SHA-256, and cuts it to the characters the vertical tests use, its vertical metrics and `vert` forms kept, under a name of our own. Needs HarfBuzz's `hb-subset`; the result is committed beside its license |
| `text/feature_tables.py` | prints, in hex, the GSUB and GPOS tables of the feature test font, which `FeatureTestFont` (`tests/FeatureTestFont.sb`) and `inline/measure.html` hold and add to `TestMono` in memory. Nothing is downloaded or written |
| `text/emoji_font.py` | makes the test fonts of emoji, `tests/fonts/AnbuTestEmoji.ttf` and `AnbuTestSymbols.ttf`, from shapes it draws itself: a glyph each of `sbix`, `CBDT`, `COLR` 0, `COLR` 1 and `SVG`, the ligatures of four kinds of sequence, and a second font that has some of the same characters as outlines alone, and U+65E5 with two ideographic variation sequences (U+E0100 and U+E0101). Nothing is downloaded and the bytes are the same each time; both are committed |
| `styling/properties.py` | downloads the W3C's index of every CSS property (`all-properties.en.json`), reads it as JSON, and writes the names, sorted, to `tests/Styling/CssProperties.txt`, committed: a few kilobytes, ours to read. Read by `PropertySupportTests`, which tells a property a reader in `src/` names from a keyword it interns, and asks `Document.support` about each (#412) |
| `painting/scenes.py` | serves the repository on a loopback port and screenshots each page of `painting/` that its table names — our own scenes of shadows, gradients, filters, outlines, stroke widths, inline boxes, transforms, stacking, paint order and SVG images, each a scene of the test its page names, drawn with CSS — in headless Chrome, one device pixel to a pixel, in sRGB, to `tests/golden/chrome/<name>.png`, committed, with the Chrome that drew each in `MEASURED.tsv` beside them. With names it draws those alone. The tests compare the software back end with each picture within a stated tolerance |
| `painting/decorations.py` | serves the repository on a loopback port, loads `painting/decorations.html` — each decoration line, style, thickness and offset `TextDecorationTests` checks, set in the test fonts — in headless Chrome at ten device pixels to a pixel, reads each line's top and bottom from the screenshot against the baseline from the DOM, and writes them to a tenth of a pixel to `tests/Text/DecorationChromeCases.tsv`, committed. Read by `TextDecorationTests`, which puts every line within three quarters of a pixel of Chrome's |
| `painting/vertical-text.py` | serves the repository on a loopback port and screenshots the runs of `painting/vertical-text.html` — glyphs and decorations of vertical text in each `text-orientation` — in headless Chrome at ten device pixels to a pixel, reads the edges of their ink, and writes them to a tenth of a pixel to `tests/Text/VerticalInkChromeCases.tsv`, committed. Read by `VerticalTextTests`, which puts the ink of Anbu's draw list within a fifth of a pixel of Chrome's |
| `painting/stacking.py` | makes small pages of overlapping boxes from a seed — positioned, with a `z-index`, an `opacity`, a transform, a clip, an `order`, a `display: contents` — screenshots them in headless Chrome, and writes each with the box seen every eight pixels to `tests/PaintOrderCases.tsv`, committed. Read by `PaintOrderTests`, which draws and hits them. `--count N` makes more than the 60 committed |

`css/fetch.sh`, `layout/fetch.py`, `markdown/fetch.py`, `scales/fetch.py`, `shaping/fetch.py`, `tailwind/fetch.py` and `text/fetch.py` run in CI; `floats/measure.py`, `generated/measure.py`, `inline/measure.py`, `layout/measure.py`,
`painting/scenes.py`, `painting/stacking.py`, `painting/decorations.py` and `painting/vertical-text.py` need a Chrome, so their output is committed and only the comparison runs in CI; `styling/collect.sh`,
`markup/collect.sh` and `utilities/collect.sh` read a Vixen checkout on the machine (`--vixen`, or
`VIXEN_ROOT`) rather than downloading anything, so they run locally and CI
does not pretend to have run them.

Those three share `vixen.sh`. They collect what the checkout's `HEAD` holds, which is what `REVISION`
names, into a new folder that takes the place of `--out` at the end; an `--out` that holds something
they did not make is refused.

## Which revision each suite is at

The script is the source of truth. How many cases there are and how many
agree is not written here: each script prints the first, and the tests hold it
to a number of their own where losing a case would not show.

| Suite | Pinned where | At |
|---|---|---|
| `layout/` Yoga | `YOGA_REVISION` in `layout/fetch.py` | `3a201ff472877df6558e05a1719edd273c2373e7` |
| `layout/` Taffy | `TAFFY_REVISION` in `layout/fetch.py` | `497de49c200daee81a18ce627bec98d5340ae57a` |
| `layout/` WPT floats and subgrids | `WPT_REVISION` in `layout/fetch.py` | `e18fbe34b8b26992a6908709dcdbc29f663f9228` |
| `layout/` our own | the Chrome that measured it, named in the `agent` of `tests/Layout/LayoutChromeCases.json` | Chrome 158.0.8127.18 |
| `css/` | **nothing**: see below | the tip of `master` the last run saw, written to `data/css/REVISION` |
| `styling/` | the Vixen checkout it is pointed at | its `HEAD`, written to `data/styling/REVISION` |
| `markup/` | the Vixen checkout it is pointed at | its `HEAD`, written to `data/markup/REVISION` |
| `utilities/` | the Vixen checkout it is pointed at | its `HEAD`, written to `data/utilities/REVISION` |
| `shaping/` | `RELEASE` and `SHA256` in `shaping/fetch.py` | HarfBuzz 10.1.0, `c758fdce8587641b00403ee0df2cd5d30cbea7803d43c65fddd76224f7b49b88` |
| `text/` | `VERSION` and `SHA256` in `text/fetch.py` | Unicode 16.0.0, `910759a611a479f37df4f535d2e64d7589be3c5ac5f7491cf1fb4fa4cdb211e9` |
| `scales/` | `FILES` in `scales/fetch.py` | d3-array 3.2.4 and d3-scale 4.0.2, each file by its SHA-256 |
| `markdown/` | `VERSION` and `SHA256` in `markdown/fetch.py` | CommonMark 0.31.2, `d431b29d97b6f73e69d547109cf5081578fac931e72afe95639ebe766c1b2a20` (2026-12-18) |
| `tailwind/` | `TAG`, `COMMIT` and `FILES` in `tailwind/fetch.py` | Tailwind CSS v4.3.3, `c2b24dd15fed1c59dd521bd86082f520c9f5ad0d` (2026-12-07) |
| `text/` white space | `WPT_REVISION` in `text/fetch.py` | `e18fbe34b8b26992a6908709dcdbc29f663f9228` (2026-12-02) |
| `generated/` | the Chrome that measured it, named in the file's header | Chrome 161.0.8219.4 (Playwright's headless shell, `measure.py` run with `--chrome`, 2026-12-24) |
| `floats/` | the Chrome that measured it, named in the file's header | Chrome 161.0.8219.4 (Playwright's headless shell, `measure.py` run with `--chrome`, 2026-12-24) |
| `inline/` | the Chrome that measured it, named in the file's header | Chrome 161.0.8219.4 (Playwright's headless shell, `measure.py` run with `--chrome`, 2026-12-24; every fixture Chromium 158 measured before came out the same) |
| `inline/` vertical | the Chrome that measured it, named in the file's header | Chrome 161.0.8219.4 |
| `painting/` | the Chrome that measured or drew it, named in the header of `tests/Text/DecorationChromeCases.tsv` and `tests/Text/VerticalInkChromeCases.tsv`, and for each picture in `tests/golden/chrome/MEASURED.tsv` | Chrome 161.0.8219.4, which draws and measures again byte for byte what was committed before the version was written down (2026-12-26). An upright glyph of a fallback font is placed on the central baseline where Chrome centers it about its own font's middle (`VerticalTextTests` adds the difference). `tests/PaintOrderCases.tsv` names none: it was written before `stacking.py` wrote its Chrome down, which it does the next time it is run |

The goldens of the image comparisons are not a revision of anything: the
PNGs under `tests/golden/draw/` are committed, and `sable test --bless`
(`SABLE_UPDATE_SNAPSHOTS=1`) is what moves them. A comparison that fails
attaches what it drew, the golden and a map of where they differ to the
test (`Anbu.Testing`'s `GoldenImage` and `ImageComparison`), which `sable
test` keeps in `target/test-attachments/` and the `images` job of
`.github/workflows/conformance.yml` and the test job of `ci.yml` upload as
artifacts — a log line about a pixel at (5, 7) is not a thing anyone can read.

⚠ **The CSS suite is the one that pins nothing.** `css/fetch.sh` clones the
tip of web-platform-tests' `master` unless `--revision <sha>` says otherwise,
and records what it got in `data/css/REVISION` and `data/css/MANIFEST`. That
is deliberate — a case WPT adds should arrive as a failure for somebody to
read, which is what `tests/Styling/WptSelectorDifferences.txt` says of itself — but it
means a run is only reproducible by passing the revision the failing run
recorded, and that a pull request can fail for something upstream did
overnight. The nightly job uploads the manifest on a failure so the revision
is at least known afterwards. Whether to pin it and raise the pin on purpose,
as the layout suites do, is not settled.

⚠ **Both layout suites' expected numbers come from Chrome**, which is what
makes them worth passing — and Chrome's own geometry is fixed-point in
sixty-fourths of a pixel, so a fixture compared unrounded is only ever right
to within one of those. The comparison allows that much, and the handful of
cases where a suite and the pass genuinely disagree are named one at a time
in `tests/Layout/LayoutDivergences.txt`, with what each one disagrees about. None of
them is skipped: a fixture a row names is laid out and compared like any
other and is expected to disagree, so the suite fails the day one starts to
agree and the row should come out. What IS skipped is a fixture that cannot
run — one needing a mode this pass has not got — and nothing is skipped
without a reason said.

⚠ **WPT's selector verdict is a browser's, not a grammar's.**
`querySelector` knows which pseudo-classes a browser implements, so
`:not(:unknownpseudo)` is invalid there and cannot be here. Those
disagreements are enumerated one by one, with reasons, in
`tests/Styling/WptSelectorDifferences.txt`; anything not in that file fails the
suite, and so does a row there that has started to agree. Every row is Anbu
taking a selector a browser refuses — nothing a browser takes is refused.

⚠ **WPT has no parse data for `@media`.** It is tested there through CSSOM
— `matchMedia(…)`, a style element a browser has already parsed — which is
behavior and not cases a parser can be held to; `AcssParserTests` covers
its parsing instead. `@container` and `@supports` have data after all: a
container case is a string handed to a helper whose assertion its name says
(`container-queries.tsv`), and a `CSS.supports(…)` case is string literals
compared with a literal `true` or `false` (`supports.tsv`). Every
declaration case agrees; the selector and font cases that do not are
enumerated with reasons in `tests/Styling/WptSupportsDifferences.txt`.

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
`tests/Markup.Core/VixenCodeBodyDifferences.txt` enumerates it with the reason: a C#
interpolated string puts its holes in braces, so a nested string literal
inside a hole pairs its quotes the other way round and the scan for the
`@code` body's closing brace runs past it. Sable writes the same thing
`"\(x.format("0.###"))"`, which parses. The suite fails on any diagnostic
that file does not enumerate, and on any row in it that has started to
agree.

⚠ **Some of the documents name element types Anbu does not have.**
`MarkupTemplateTests` binds and builds all of them, without a trap, and
`tests/Markup/VixenMarkupUnknownTypes.txt` enumerates every element type each one
names that no registry here has: components that other documents or the
editor's C# declare, and a few controls that Anbu has not. It fails on a
name it does not list and on a row that has stopped being true, so a control
that arrives takes its rows out. The documents that name only what Anbu has
build into trees, the only diagnostics left being what needs the
C# behind them: the `@code` body, expressions that are calls, `on:` and the
other attributes only code carries out.
