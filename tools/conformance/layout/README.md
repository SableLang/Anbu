# The layout conformance suites

`fetch.py` fetches Yoga's and Taffy's layout test suites, and web-platform-tests'
check-layout tests of floats and subgrids, at pinned revisions and converts them into one JSON
file per suite, in a shape `Anbu.Layout`'s tests can
read as data through `@test(arguments:)`.

Both projects *generate* their layout tests from HTML fixtures by driving Chrome,
and commit the generated tests with the expected numbers in them. CI has no
Chrome to run, so the script reads the **committed generated tests**, which carry both
the input style tree and the expected layout:

| Suite | What is read | Shape |
|---|---|---|
| `yoga` | `tests/generated/*.cpp` | gtest C++ over the `YGNodeStyleSet*` API, with `ASSERT_FLOAT_EQ(x, YGNodeLayoutGetLeft(node))` assertions |
| `taffy` | `tests/xml/**/*.xml` | Taffy's own XML fixtures: `<viewport>`, `<input>` and `<expectations>` |
| `wpt` | the files `WPT_FILES` names | HTML tests that load `check-layout-th.js`, whose checked boxes carry `data-offset-x`/`-y`, `data-expected-width`/`-height` or `data-expected-margin-left`/`-right` |

Taffy used to generate Rust tests under `tests/generated/`; as of the pinned
revision it generates these XML fixtures instead, read at run time by
`tests/xml.rs`.

### The `wpt` suite: floats and subgrids from web-platform-tests (#33)

Almost every float test in web-platform-tests is a reftest, which compares two
renderings and carries no number a layout tree can be held to. The exception is a
test that loads `/resources/check-layout-th.js`: its boxes are plain markup and
each checked box carries its answer in `data-*` attributes. `WPT_FILES` in
`fetch.py` lists 30 at the pinned revision. Seventeen are the check-layout tests
of `css/css-grid/subgrid`, all but one whose script changes the grid before it
checks. The other thirteen are every one whose subject is a float
or `clear`: the four in `css/CSS2/floats` (of the directory's 230 files, 130 are
reftests and the rest crash tests, script tests and their references;
`css/CSS2/floats-clear` has none), and nine elsewhere, found by a search of the
repository for check-layout tests that set `float` or `clear`. A test that uses a
float only as a shrink-to-fit wrapper around what it is really about is left
out. The WPT checkout is far too large to download: the script fetches those
files alone from `raw.githubusercontent.com`, and caches them.

Each file is one case. Its root is the `<body>`, as wide as WPT's 800-pixel
window less the body's margins (8 unless a `<style>` says otherwise), and the
body's elements are its children. The style is what the file's `<style>` rules
(selectors by specificity; which are read is below) and `style` attributes give each
element, from HTML's defaults: `display: block`, `box-sizing: content-box`. An
offset is translated from the `offsetParent`'s padding edge, where CSSOM View
measures it, to the parent's border edge, where a case records it, where the
parent is that `offsetParent` (or the body). From a farther ancestor it is
written as `offsetLeft` or `offsetTop`, from that ancestor's border edge. A used
`margin-left` is read as the left edge it puts a block-level box at, in a
horizontal writing mode, and one that is `auto` on the right as
where it leaves the box's right edge: `right` in `expected`, from the parent's
right border edge.
What another assertion holds that a case does not carry stands in the case's
`notCompared`, and the script prints how many there are.

Selectors are compounds of a type, ids, classes and `:nth-child(<n>)`, joined by
descendant and child combinators. The flow-relative properties
(`margin-block-start`, `padding-inline-end`, `inline-size`…) are read as the
physical ones they are in the writing mode and direction of the box that has
them, and `rem` as 16 pixels. `writing-mode` is inherited and written on each box that is vertical
(`writingMode`, below); offsets and sizes are physical in any mode, as the DOM's
are. A `<div>` holding one word of text and nothing else is a measured leaf in Ahem:
`font`, `font-size`, `font-family` and `line-height` are inherited down to it,
and its `measure` carries the font size as `fontSize`, each glyph a square of
that size with its baseline 0.8 of it down; text in any other font, or with a
line height that is not 1, `normal` or the font size in pixels, is refused.

A `<span>` is inline, an `inline-block` one mostly, and a `<br>` is a leaf whose
`measure` is `{"kind": "lineBreak"}`: it ends its line and takes no room on it.
Both are read only where what a case does not carry cannot show: `line-height`
is 0, so a line is as high as the boxes on it, no block-level box stands beside
them, and no white space between two of them on one line. An item of a grid or a
flex container is made block-level, as CSS Display 3 § 2.7 has it.

A `<p>` of plain text above every checked box is the test's prose, and is left
out where only sizes are checked, which its height does not reach. `display:
table`, `table-row` and `table-cell` are read as they are.

A file the converter cannot read whole — text beside elements or in a font
other than Ahem, an element that is not a `<div>`, a `<span>` or a `<br>`,
inline content other than the above, a selector, property or external stylesheet
it does not know, an assertion a box does not hold
(`data-expected-scroll-height`) — is kept as an `unparsed` case whose `note`
says why, and `LayoutConformanceTests.wptFixture` skips it with that note.
`SUITES` in `fetch.py` has how many of each suite's cases there are and how many
are `unparsed`.

### The `chrome` suite: our own fixtures, measured in Chrome (#402)

`chrome.html` has fixtures of our own, for what no fetched suite holds to
numbers. Its header says what the names of each group begin with:

- subgrids: each edge, gutter, name, baseline and repetition in each writing mode
  and direction, and a few nested ones a program made up. web-platform-tests holds
  an orthogonal subgrid, a wider gutter or a `repeat(auto-fill, …)` to a reference
  page;
- ordinary grids: spans, locked items, `justify-self: baseline`, areas and
  `fit-content()`;
- flex containers: lines, flexible lengths, bases, columns that wrap and
  percentages;
- orthogonal and vertical flows, and what they are fitted to;
- baselines of what is measured before it is placed;
- percentages in boxes sized for their content;
- trees of flex containers, grids and floats that size one another.

`measure.py` opens it in headless Chrome, reads the markup with `fetch.py`'s
converter, and writes both with the boxes Chrome gave to
`tests/Layout/LayoutChromeCases.json`. That file is committed, since no CI runner has
the browser to make it, and `LayoutConformanceTests.chromeFixture` runs it with
nothing fetched. What every box says unless it says otherwise is written once,
as `defaults`.

    python3 -I tools/conformance/layout/measure.py [--chrome PATH]

## Running it

```bash
python3 -I tools/conformance/layout/fetch.py                  # every suite
python3 -I tools/conformance/layout/fetch.py --out /some/dir
python3 -I tools/conformance/layout/fetch.py --suite yoga
python3 -I tools/conformance/layout/fetch.py --no-cache        # replace the cache
```

Python 3 standard library only — no packages, nothing to install. Run it with
`-I` so the interpreter cannot pick up modules from the working directory.

`--out DIR` defaults to `data/layout`. A **relative** `--out` is resolved against
`tools/conformance/`, not against the working directory, so the default lands in
`tools/conformance/data/layout`, which `.gitignore` leaves out. The tarballs are
cached under `<out>/cache`, keyed by revision, so a re-run is offline-fast.
Each file, downloaded or cached, is held to a SHA-256 in `fetch.py`: GitHub
makes a tarball again as it likes, so it is that of the files in it. A cached
copy that is damaged is said and downloaded again; `--no-cache` downloads all
again, and replaces what is cached.

It prints, per suite, the URL, the pinned revision, the tarball's sha256, how
many source files were read, how many cases came out, how many of those are
`unparsed`, and the three output paths with the per-case file count.

Running it twice gives byte-identical output, every file of it: `cases` is sorted
by name and all JSON is written with `indent=1, sort_keys=True`.

## What it writes

Each suite is written twice, in two shapes over the same cases.

```
<out>/yoga.json                 every case in one document
<out>/yoga/index.json           name + features + file per case
<out>/yoga/cases/0.json         one case each, numbered by position
<out>/yoga/cases/1.json
…
<out>/taffy.json
<out>/taffy/index.json
<out>/taffy/cases/<i>.json
```

**`<suite>/index.json` is the machine entry point.** A test runner reads it
once, filters on `features` while *listing* the tests, and then reads only the
case files it will actually run. It is the only thing that maps a case name to a
file.

```json
{
  "suite": "yoga",
  "source": "https://github.com/facebook/yoga",
  "revision": "<full sha>",
  "generator": "tools/conformance/layout/fetch.py",
  "caseCount": 1086,
  "cases": [
    { "name": "absolute_layout_align_items_and_justify_content_center",
      "features": [],
      "file": "cases/0.json" }
  ]
}
```

`file` is relative to the suite directory. `<i>` is the case's **0-based
position in `index.json`'s `cases` array**, which is the same sorted-by-name
order the combined file uses — so `index.json`'s entry *i* and
`<suite>.json`'s `cases[i]` are always the same case. Numbered files rather than
names keep `#rtl` and the long fixture names out of path handling entirely.
`<suite>/cases/<i>.json` holds **exactly** the single case object the combined
file carries, with the same keys and nothing added. Case files a shorter run
leaves stale are removed, so the directory never holds a numbered file
`index.json` does not name.

**`<out>/<suite>.json` is for reading by hand**, not for the runner: it is the
same cases in one document (`{suite, source, revision, generator, caseCount,
cases}`), many megabytes for Taffy. Parsing it per test process would
cost far more than it saves; `index.json` is a twentieth of it.

## The data is untrusted

Everything downloaded is untrusted data. It is **read, never executed**: the
tarballs are opened in memory over a `BytesIO`, member paths are validated
(absolute paths, `..` and anything that is not a regular file are refused),
nothing from them is imported or run, and no interpreter or build tool is
pointed at them. The data is **never committed** — every output above, the
combined files, the indexes and the case files alike, lands under
`tools/conformance/data`, which `.gitignore` excludes.

## The pinned revisions

| Suite | Repository | Revision |
|---|---|---|
| `yoga` | [facebook/yoga](https://github.com/facebook/yoga) | `3a201ff472877df6558e05a1719edd273c2373e7` |
| `taffy` | [DioxusLabs/taffy](https://github.com/DioxusLabs/taffy) | `497de49c200daee81a18ce627bec98d5340ae57a` |
| `wpt` | [web-platform-tests/wpt](https://github.com/web-platform-tests/wpt) | `e18fbe34b8b26992a6908709dcdbc29f663f9228` (the same as `text/fetch.py`'s) |

To raise one: put the new **full** commit sha in `YOGA_REVISION`,
`TAFFY_REVISION` or `WPT_REVISION` in `fetch.py`, and the SHA-256 the script then
says beside it (for `wpt`, one beside each of the pages in `WPT_FILES`), re-run the script, and say in the
commit message why it was raised and how the case counts moved. How many cases
come of each revision, and how many of them `unparsed`, stands beside it in
`SUITES`: where what was read differs, the script writes it and ends with an
error, and so it does where two cases have one name. If a suite changes shape,
the parser says so by marking cases `unparsed`, a test whose first line it does
not know among them, rather than dropping them quietly.

## The JSON contract

The combined document. One element of its `cases` array is exactly what a
`<suite>/cases/<i>.json` file holds, on its own.

```json
{
  "suite": "yoga",
  "source": "https://github.com/facebook/yoga",
  "revision": "<full sha>",
  "generator": "tools/conformance/layout/fetch.py",
  "caseCount": 1086,
  "cases": [
    {
      "name": "align_content_flex_start",
      "file": "tests/generated/YGAlignContentTest.cpp",
      "direction": "ltr",
      "features": [],
      "viewport": { "width": 100.0, "height": 100.0 },
      "root": { "style": { ... }, "measure": { ... }, "children": [ ... ] },
      "expected": { "left": 0.0, "top": 0.0, "width": 100.0, "height": 100.0,
                    "children": [ ... ] }
    }
  ]
}
```

- **`name`** — unique within a suite. A Yoga test that lays its tree out twice
  gives two cases: `<name>` (ltr) and `<name>#rtl`. Taffy's fixture names
  already carry their own `_ltr` / `_rtl` suffix and are kept verbatim; the few
  that repeat across test groups get `#<group>` appended (e.g.
  `…__border_box_ltr#flex`).
- **`direction`** — `"ltr"` or `"rtl"`, the direction the layout was computed
  in. For Taffy this is the root input element's `direction`, which is *not*
  always what the fixture's name suffix says.
- **`viewport`** — the available width/height the layout call was given. `null`
  for an axis the source leaves undefined (Yoga's `YGUndefined`, Taffy's
  `max-content`).
- **`expected`** — mirrors the node tree. Positions are relative to the parent,
  as the suites assert them, and a node has the keys its suite asserts: `left`,
  `top`, `width` and `height`, and of a `wpt` case also `right` (from the parent's
  right border edge), `offsetLeft` and `offsetTop` (from the border edge of the
  nearest positioned ancestor, or of the root) and `notCompared` (the names of the
  assertions a case does not carry). Where a suite also asserts a scroll/content size
  (Taffy's `scroll_width`/`scroll_height`), a resolved grid track list
  (`resolved-rows`/`resolved-columns`) or computed margins, that is ignored.

### A node

```json
{
  "style": { ... },
  "measure": { "kind": "text", "text": "HHHH", "writingMode": "horizontal" },
  "children": [ ...nodes... ]
}
```

`measure` is present only for a leaf the harness sizes with a measure function.
A `wpt` case's also carries `fontSize`, the size of its Ahem glyphs; a Taffy
case's are ten. The `kind` is `"text"`, or `"lineBreak"` for a `wpt` case's
`<br>`.
`children` is omitted for a leaf.

### A style

Two groups of keys, with different rules:

**Always written, as the suite's own effective value.** The suites have
different defaults, so "key absent" would be ambiguous between them; a reader
never needs per-suite knowledge for these.

`flexDirection`, `flexWrap`, `justifyContent`, `alignItems`, `alignSelf`,
`alignContent`, `position`, `display`, `boxSizing`, `flexGrow`, `flexShrink`,
and the overflow keys (`overflow` for Yoga, `overflowX`/`overflowY` for Taffy —
see "Where the suites disagree").

**Written only when the source sets them**, because "not set" is a distinct,
meaningful state there; an unset one is *not* filled in with `auto` or `0`:

`width`, `height`, `minWidth`, `maxWidth`, `minHeight`, `maxHeight`,
`flexBasis`, `aspectRatio`, `flex`, `margin`, `padding`, `border`, `inset`,
`gap`, `scrollbarWidth`, and the suite-specific keys below.

```json
{
  "flexDirection": "row|rowReverse|column|columnReverse",
  "flexWrap": "noWrap|wrap|wrapReverse|balance|wrapReverseBalance",
  "justifyContent": "<alignment>",
  "alignItems": "<alignment>",
  "alignSelf": "<alignment>",
  "alignContent": "<alignment>",
  "position": "relative|absolute|static",
  "display": "flex|none|contents|block|flowRoot|grid|inline|inlineBlock|inlineFlex|inlineGrid|table|tableRow|tableCell",
  "overflow": "visible|hidden|scroll",
  "boxSizing": "borderBox|contentBox",
  "flex": 1.0, "flexGrow": 1.0, "flexShrink": 1.0,
  "flexBasis": { "unit": "...", "value": 10.0 },
  "width": { "unit": "...", "value": 10.0 }, "height": { ... },
  "minWidth": { ... }, "maxWidth": { ... },
  "minHeight": { ... }, "maxHeight": { ... },
  "aspectRatio": 1.5,
  "margin":  { "left": {dim}, "top": {dim}, "right": {dim}, "bottom": {dim},
               "start": {dim}, "end": {dim} },
  "padding": { "...same edges..." },
  "border":  { "...same edges..." },
  "inset":   { "...same edges..." },
  "gap":     { "row": {dim}, "column": {dim} }
}
```

`<alignment>` is the camelCase of the CSS keyword:
`normal`, `auto`, `start`, `end`, `flexStart`, `flexEnd`, `selfStart`,
`selfEnd`, `center`, `baseline`, `lastBaseline`, `stretch`, `spaceBetween`, `spaceAround`,
`spaceEvenly` — optionally with a CSS Box Alignment overflow-position prefix
folded in: `safeCenter`, `safeEnd`, `unsafeCenter`, `unsafeEnd` (Taffy only).

A **dimension** is always `{"unit": …, "value": …}`. The units are `point`,
`percent`, `auto`, `maxContent`, `minContent`, `fitContent`, `stretch` and
`content`. Everything but `point` and `percent` carries no meaningful value and
is written with `"value": 0.0`.

Edge keys are kept only for the edges the source actually sets. Yoga's
`YGEdgeAll`, `YGEdgeHorizontal` and `YGEdgeVertical` are **expanded** by the
script into the concrete physical edges; `YGEdgeStart` and `YGEdgeEnd` are kept
as `start` and `end`.

**Style keys that Yoga does not have**, written only when set by Taffy or `wpt`: `direction` (`"ltr"`/`"rtl"`,
written only where a node's direction differs from its parent's, the case's for
the root: a box inherits it), `overflowX`, `overflowY`, `scrollbarWidth`,
`justifyItems`, `justifySelf`, `float`, `clear`, `contain`, `textAlign`,
`flexLineCount`, `writingMode` (`"verticalRl"` or `"verticalLr"`, of `wpt` alone,
on every box that is vertical), and the grid keys `gridTemplateRows`, `gridTemplateColumns`,
`gridAutoRows`, `gridAutoColumns`, `gridAutoFlow` (raw CSS strings, e.g.
`"0fr minmax(0px, 1fr)"`) and `gridRow` / `gridColumn` (`{"start": …, "end": …}`
of raw CSS placement strings, e.g. `"span 2"`, `"-2 mid"`).

## The `features` tokens

A sorted array naming everything a case needs that is **not** flexbox. Flexbox,
absolute positioning, writing direction (ltr/rtl), gaps, min/max,
margins/padding/borders and aspect ratio are all in scope and are never marked.

| Token | Means |
|---|---|
| `grid` | CSS Grid: `display:grid`, or any `grid-*` property |
| `block` | CSS block layout: `display:block` or `display:flow-root` |
| `float` | `float` / `clear` (also sets `block`) |
| `text` | a leaf sized by the harness measure function |
| `baseline` | a measured leaf is aligned on its baseline, so the harness must report one for it |
| `display-contents` | `display:contents` |
| `box-sizing` | `box-sizing:content-box` (`yoga` and `taffy` default to `border-box`, `wpt` to `content-box`) |
| `scrollbar` | a non-zero scrollbar width that takes up space |
| `overflow-scroll` | `overflow:scroll` on either axis |
| `contain` | the `contain` property (Taffy only) |
| `text-align` | the `text-align` property (Taffy only, block layout) |
| `vertical-writing-mode` | `writing-mode:vertical-*`: Taffy's on a measured leaf (`measure.writingMode`), a `wpt` case's on any box (`style.writingMode`, `verticalRl` or `verticalLr`) |
| `table` | `display:table`, `table-row` or `table-cell` (`wpt` only) |
| `inline` | an inline-level box or a `<br>` (`wpt` only) |
| `flex-balance` | `flex-wrap:balance` / `flex-line-count`, from CSS Flexbox Level 2 (Taffy only) |
| `no-rounding` | the suite asserts unrounded layout for this case |
| `unparsed` | the parser could not fully understand the case |

An `unparsed` case is **kept**, never dropped, and carries a `"note"` saying
what defeated the parser.

## The measurement rules

A case with `"text"` in its features needs the harness to size its measured
leaves exactly the way the suite's own test harness does. The two rules differ,
so each suite's cases must be run with its own.

### Yoga — `IntrinsicSizeMeasure`

`tests/util/TestUtil.cpp:67-162`. 10px per character, 10px per line, words break
on ASCII spaces, and the measured string is the node's context string (`measure.text`).

- **Width.** `Exactly` → the given width. `AtMost` → `min(len(text) * 10, width)`.
  Otherwise → `len(text) * 10`. (`len` is the byte length of the string.)
- **Height.** `Exactly` → the given height. Otherwise `calculateHeight(text, w, 10, 10)`,
  clamped to the given height under `AtMost`, where `w` is the measured width for a
  `column` flex direction and `max(longestWordWidth, measuredWidth)` otherwise.
- `longestWordWidth` (`:114-126`) is the longest run between spaces, times 10.
- `calculateHeight` (`:128-162`): if `len(text) * 10 <= measuredWidth`, one line.
  Otherwise split on `' '` and, per word of width `len(word) * 10`: a word wider
  than `measuredWidth` takes a line of its own (plus one more if the current line
  had anything); a word that still fits goes on the current line and advances it
  by `wordWidth + 10` (the trailing space); otherwise it starts a new line at
  `wordWidth + 10`. The result is `lines * 10`, less one line when the running
  length ended at exactly 0.

### Taffy — the Ahem text measure

`tests/common/src/lib.rs:156-211`, with the constants at `:165-167`
(`ZWS = U+200B`, `H_WIDTH = 10.0`, `H_HEIGHT = 10.0`).

Break opportunities are **ZERO WIDTH SPACE (U+200B)** characters, not spaces:
`measure.text` is split on U+200B into segments, and a segment's length is its
**byte** length (every segment in the fixtures is ASCII, so that is its character
count). `measure.writingMode` picks which axis is the inline one
(`horizontal` → x, `vertical` → y); the sizes below are inline/block and are
swapped back for `vertical`.

- `minLineLength` = the longest segment; `maxLineLength` = the sum of all of them.
- **Inline size** = the known inline size, else by available space:
  `MinContent → minLineLength * 10`, `MaxContent → maxLineLength * 10`,
  `Definite(x) → min(x, maxLineLength * 10)` — then floored at `minLineLength * 10`.
- **Block size** = the known block size, else `lineCount * 10`, where lines are
  filled greedily over the segments against `floor(inlineSize / 10)` characters:
  starting at `lineCount = 1` and `current = 0`, a segment that would take
  `current + len` past the limit starts a new line (bumping `lineCount` only when
  `current > 0`) and sets `current = len`; otherwise `current += len`.
- **Baselines** (`:100-107`), for `horizontal` only: `first = paddingTop +
  borderTop + 8`, `last = max(height - paddingBottom - borderBottom - 2, first)` —
  i.e. Ahem at 10px with line-height 1 has an 8px ascent and a 2px descent.

## Where the suites disagree

Worth knowing when reading both files with one reader.

- **Defaults.** The script resolves these against each suite's own source, so the
  JSON already differs where the suites do:

  | Key | Yoga (`yoga/style/Style.h:930-948`, `:47-49`) | Taffy (`src/style/mod.rs:876-950`) |
  |---|---|---|
  | `flexDirection` | `column` | `row` |
  | `flexShrink` | `0.0` | `1.0` |
  | `alignContent` | `flexStart` | `normal` |
  | `alignItems` | `stretch` | `normal` |
  | `justifyContent` | `flexStart` | `normal` |
  | `position` | `relative` | `static` |
  | `display` | `flex` | `flex` (`Display::DEFAULT`, `mod.rs:271`) |

  Yoga's generated tests build their config with `YGConfigNew()`, so web
  defaults are **off** and `flexShrink` really does default to `0`.

- **`normal`.** Taffy keeps CSS's `normal` as a value of its own rather than
  resolving it, so Taffy cases carry `"normal"` where Yoga carries a concrete
  keyword. For a flex container `normal` means `stretch` for `alignItems` and
  `alignContent` and `flexStart` for `justifyContent`. Yoga agrees on the first
  and last but **not** on `alignContent`: Yoga's default really is `flexStart`
  where CSS's is `stretch`. Resolve `normal` per layout mode; do not assume the
  two suites' defaults mean the same thing.

- **Position vocabulary.** Yoga's `YGPositionType` and Taffy's `Position` are
  both written as `position`; Yoga's `YGNodeStyleSetPosition(node, edge, …)`
  offsets and Taffy's `inset` rect are both written as `inset`. Yoga's default
  is `relative`, Taffy's is `static`.

- **Logical edges.** Only Yoga has them: `YGEdgeStart` / `YGEdgeEnd` become
  `start` / `end` alongside the physical edges, and a node can carry both. Taffy
  has no logical edges at all — it resolves direction itself and its fixtures
  only ever set `left`/`top`/`right`/`bottom`.

- **`auto` margins.** Both spell it the same way in the output — the edge is
  present with `{"unit": "auto", "value": 0.0}` — but they get there differently:
  Yoga has a separate setter (`YGNodeStyleSetMarginAuto(node, edge)`), Taffy just
  writes `margin-left="auto"`.

- **`overflow`.** Yoga has one value per node, written as `overflow`. Taffy has
  one per axis, written as `overflowX` and `overflowY`. A Yoga case never has the
  per-axis keys and a Taffy case never has the single one.

- **`direction`.** Yoga passes it to the layout call, so it only ever appears as
  the case-level `direction`. Taffy has it per node, and 118 cases mix two
  directions in one tree; those nodes carry a `direction` in their style.

- **Scope.** Yoga's generated suite is flexbox only. Taffy's covers block, float,
  grid and `contain` as well, which is what most of the `features` tokens are
  for. Filter on `features` to run only what `Anbu.Layout` implements so far.
