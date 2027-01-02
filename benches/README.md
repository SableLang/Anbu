# Benchmarks

Each benchmark is a directory holding the `@bench` program and its ports,
where it has any: `.cs` where there was C# in Vixen to compare with, and
`.rs` where Taffy or another Rust library has an equal. What is new in Anbu
has no port.

The directory is `benches/` because that is where `sable bench` looks for a
package's own benchmarks — a program under it is built against the library,
which is the point of having it here rather than standing alone.

```bash
sable bench
```

```bash
sable bench --counters
```

A port in another language is not built by this repository, which depends on
nothing but the Sable toolchain: each one says at the top how to run it, and
prints the same check string as the `@bench` program so that the two are
known to have done the same work.

The target is Vixen's C# at least, in time **and** memory. Judge by
instruction and allocation counts on a loaded machine, not by wall-clock
alone. No change may make a benchmark slower, bigger or allocate more.

## In CI, and the targets

`.github/workflows/benchmarks.yml` runs all of them with
`sable bench --counters --metric processor --json` on a Linux runner,
nightly at 04:00 UTC on master, and on a branch when asked:

```bash
gh workflow run benchmarks.yml --ref <branch>
```

The run's summary has a table of each benchmark's instructions, allocations,
bytes and retains an operation, against the last successful master run (its
numbers are kept as the artifact `bench-results`), with the processor time
beside them. A count that grew is marked ▲; it does not fail the run.
Without an earlier master run, the table has the run's own numbers.

What fails it is a target missed. The targets are in
[targets.toml](targets.toml), one `[[target]]` a benchmark, which
`tools/bench/report.py` reads; add one there. A target may limit
`instructions`, `allocations`, `bytes`, `retains` and `ms`. A time is shown
beside the measured one and not checked, unless the target says
`check_time = true`: #130's chart targets were met on an Apple M machine
with as little as 5% to spare, and a shared runner's clock is slower and
noisier than that: two runs of one commit took 18.6 ms and 31.7 ms for the
same first draw. Where the target is a time, the instructions are checked
instead, against a budget that `targets.toml` says how it came to. Some
runners give no instruction counter; on those the summary says which
budgets went unchecked, and that does not fail the run.

A benchmark whose result differs from one iteration to another fails its
own check, and fails the run, unless it is a `[[known-failure]]` in the same
file: those are reported in the summary as known failures, and the summary
says when one no longer fails, so that it can be taken off.

## What there is

| Benchmark | What it measures |
|---|---|
| `layout-deep-tree` | one flexbox pass over 2,047 boxes, eleven deep |
| `block-margin-collapse` | one block pass over 2,047 boxes whose margins fold |
| `inline-layout` | one inline formatting pass over a page of 48 paragraphs, 4,657 boxes: words, padded spans that fragment across lines, `inline-block` badges, `super` and `middle` alignment, struts, four `text-align` keywords, and figures that split a run into two anonymous block boxes |
| `float-layout` | one block pass over 1,616 boxes with floats in every section: placement, boxes that keep clear of them, and `clear` |
| `length-comparisons` | one block pass over a thousand rows whose width and padding are a percentage, a `calc()` of one and a length, or a `min()` of the two, each its own benchmark: a `min()` is to cost what a `calc()` does, to a few percent |
| `grid-track-sizing` | one grid pass over 833 boxes, three grids deep, whose tracks mix every class § 12 branches on |
| `grid-line-names` | one grid pass over twelve items placed by a line's name among 1,000 named lines, and among 4,000, which is to cost four times as much |
| `draw-record` | a screenful of controls recorded into a draw list, played back in software, and the damage between two frames |
| `draw-text` | a screenful of text, 48 runs of 180 glyphs, played back in software from outlines read once, beside the same glyphs drawn with `Canvas.drawGlyphs`; one of emoji, from pictures made once; and a line that changes font at each letter, recorded with its text |
| `selector-matching` | thirteen selectors against every element of a 2,047-element tree, with the ancestor filter and without it, and a whole cascade over the same tree |
| `condition-groups` | a step of a resize over 1,000 rules with an `@media` nested in each, all of one condition and each of another, and a pass over 100 panels of different widths that 100 `@container` rules ask; no answer changes |
| `text-shape` | a paragraph of Latin, Cyrillic, Greek and Japanese shaped in a chain of two fonts: bidi, font fallback by grapheme cluster, and OpenType shaping |
| `text-wrap` | a paragraph of 6,912 bytes, shaped once, broken into lines at a width: UAX #14's opportunities, each segment's width, greedy first fit |
| `text-balance` | sixteen headings, shaped once, wrapped with `text-wrap: balance`: their opportunities collected once each, greedy first fit, ten bisections of the width |
| `text-layout` | a 7,000-byte paragraph of both directions laid out at a width: lines ordered by bidi, runs and clusters placed, heights, every glyph's place |
| `vertical-text` | a vertical paragraph of Japanese with Latin words and figures, `text-orientation: mixed`: shaped, its characters cut into upright and turned runs; and laid out in columns 600 pixels tall, every glyph's place read out |
| `element-tree` | a document of 2,047 elements built and styled from nothing, and restyled after one class changes, a row put in while a screen reader listens, and the order of Tab through many groups |
| `controls-screen` | a screenful of controls — sixty rows of a button, a toggle button, a check box, a switch, a radio group of three, a link and a separator — built, themed and shown, and the two frames after one check box is ticked and unticked |
| `hit-test` | what is under the pointer on a page of a hundred sections of a hundred rows, nearly all out of view, beside one section: a section that does not reach the point is passed over with all in it |
| `inline-fragments` | a frame of one inline box over 4,000 lines with a gradient, a shadow and corners in percent, beside one of 100: only its fragments in view are drawn |
| `text-typing` | a key typed at the end of a text area of forty lines and taken back with Backspace, a frame after each: what a keystroke costs a document showing a page of text |
| `text-selection` | a selection dragged back and forth over two lines of a long document, all the rest of it selected: a move of the pointer over 200 paragraphs and over 2,000, the frame after one beside a frame where one paragraph's color changed, and a move within one text of a thousand lines and of a hundred thousand |
| `theme-switch` | the same 2,047 elements colored through twelve tokens, switched from a light theme to a dark one and styled again, beside Vixen's switch by a class on the root, and the frame after a switch |
| `utility-generation` | the utility sheet for one document's 153 classes, steady and from nothing, and generated then loaded |
| `charts-data` | a sample appended to a full ring of 100,000 rows (time, value, category), and a thousand values into a column's reserved room: neither allocates |
| `charts-stream` | 20 line series, each a ring of 100,000 samples, two samples a series a frame and the document drawn: M4 kept between frames, axes moved in place (target 2 ms, no allocation) |
| `charts-candles` | a live candle chart: a ring of 50,000 candles in three panes (candles and an SMA, volume, an RSI), a candle a frame at ten a second, the indicators folded forward a step each (target 2 ms, no allocation) |
| `charts-static-1m` | a line of 1,000,000 points drawn the first time: its pyramid built, decimated to its pixels (target 30 ms, 4 vertices a pixel column) |
| `charts-scatter-1m` | a scatter of 1,000,000 points as a density raster: the first draw, and a pan (targets 50 ms and 1 ms) |
| `charts-zoom` | ten years of minute samples zoomed from all of it to a minute, a frame a step, through the pyramid (target 4 ms a frame) |
| `charts-geo` | a world map of 250 regions and half a million vertices panned and zoomed, a frame a step, re-recorded from the vertices kept at each zoom (target 2 ms a frame); projecting it once; and the region under a pointer moving across it, through the map's index of its rings (no allocation a move) |
| `charts-force` | one step of a force-directed layout over 10,000 nodes and 50,000 links, repulsion by Barnes–Hut (target 16 ms) |
| `charts-treemap` | a squarified treemap of 100,000 leaves in 400 groups laid out (target 50 ms) |
| `charts-pack` | 2,000 packed bubbles laid out: values alike, a long tail beside a few far greater, and most of them 0 |
| `charts-hover` | the row nearest the pointer in 1,000,000 points (target 10 µs) |
| `data-grid` | a hundred thousand rows of fifty columns in an 800 by 600 view, built and shown, and the frames after it scrolls down a page and across a page: only the rows and the cells in view are built, both ways |
| `code-editor` | a C# file of ten thousand lines in an 800 by 600 view, colored, built and shown, and a key typed and taken back halfway down it, a frame after each: only the lines in view are built, and an edit measures the lines it replaced (#431); the whole file read by the C# grammar; and a block comment opened and closed halfway down it, a frame a keystroke: only the rows in view are read again; and the same file a hundred thousand and a million lines long — opened, typed in at its middle and its end (wrapped too), scrolled and blinked — where a keystroke and a frame cost what they cost at ten thousand |
| `terminal` | a terminal's screen fed a 260 KB file shown whole, 4,000 lines of 64 characters, some colored, on a 120 by 40 screen with 10,000 lines of scrollback; and a hundred frames of a full-screen program redrawing itself on the alternate screen, every row put at its place, colored and erased to the end, as htop draws (#550) |
| `enter-leave` | an `@if` of a hundred cards flipped out and back in, each leaving as its `:leaving` rule says and entering from its `@starting-style`, and a keyed `@for` of two hundred rows reversed and back, each gliding from where it was (`:moving`, FLIP): each change run to the end of what it started, a whole cycle an iteration |
| `component-styles` | a page of two hundred components whose `<style>` is scoped to them (#447) — `:host`, `:host(.wide)`, rules of their own, `::slotted()`, and the page's `::part()` — restyled after a class on the page is put on and taken off, and the frame after one is made wide and narrow again, each beside the same tree built of plain elements under one global sheet that says the same, its title reached by the same `part` attribute: a whole cycle an iteration |
| `reactive-rows` | a list of one thousand and of four thousand rows, which an effect reads by index, each row written and then flushed: the effect is told through one edge, so four times the rows cost four times as much (#4233) |

