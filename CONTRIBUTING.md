# Contributing to Anbu

## The layout

| Where | What |
|---|---|
| `package.sb` | the manifest: the modules and their tiers |
| `sable-toolchain` | the toolchain version this repository is built with |
| `cli/` | the `anbu` command's entry; its subcommands are `Anbu.CommandLine` |
| `src/lib.sb` | the `Anbu` module's index: its comment, and no declarations |
| `src/<Type>.sb` | one file per type of `Anbu` itself |
| `src/<Module>/<Module>.sb` | that module's index: its comment, and no declarations |
| `src/<Module>/<Type>.sb` | one file per type, named after it |
| `src/<Module>/<Control>/` | a control's directory: its `<Control>.sb`, the types only it uses, and its look, `<Control>.acss` (`TypeStyles`) |
| `tests/<Type>Tests.sb` | one per type of `Anbu` itself, its module `<Type>Tests` |
| `tests/<Module>/…/<Type>Tests.sb` | one per type of another module, in the folder mirroring the type's under `src/`, with the data and snapshots it reads beside it |
| `tests/fonts/`, `tests/golden/` | the test fonts, and the golden images `GoldenImage` compares with |
| `generators/` | the source generators a package using Anbu runs (Sable docs/08), and their snapshot cases under `generators/tests/` |
| `tools/conformance/` | the scripts that fetch and run the conformance suites |
| `tools/bench/` | the benchmarks workflow's report |
| `tools/terminal/` | the script that records the terminal's test sessions |
| `tools/symbols/` | the script that writes the icons of `Anbu.Symbols`; `--check` downloads the release and compares |
| `tools/check-*.py` | what CI asks of the tree itself: a file for each type, and its tests and example (`check-type-files.py`), a reach for each golden (`check-golden-reaches.py`) |
| `tools/spelling/` | US spelling: `us.py` lists and respells what is not (see [Spelling](#spelling)); its tests are run with `python3 -I tools/spelling/us_tests.py` |
| `tools/tests/` | the tests of the other scripts: `python3 -I -m unittest discover -s tools/tests -p '*_test.py'` |
| `benches/` | `@bench` programs, with a C# port where there was C# to compare with, where `sable bench` finds them |
| `fuzz/` | the fuzz targets' seeds |
| `docs/` | the architecture and the formats |
| `examples/` | programs built on the toolkit |

A module's directory name is the part of its name after `Anbu.`, dots and
all: `Anbu.Styling.Utilities` is `src/Styling.Utilities/`, whose index file
is `Utilities.sb`.

**One public type per file, named after it**, and nothing else in it — see
[AGENTS.md](AGENTS.md). A file holds a type, or it holds a module's comment
and no declarations. It never holds two types because they are both short.

## The commands

```bash
sable check --deny-warnings
```

```bash
sable test --affected origin/master
```

```bash
sable test --doc --affected origin/master
```

```bash
sable fmt
```

```bash
sable test --coverage
```

`--affected origin/master` runs only the tests a change since master can
reach (`--list` says which and why); a pull request's CI runs the same, and
master's CI runs every test. The doc examples run on Linux there, and each night
on macOS and Windows too.

A failed test names the files it leaves in `target/test-attachments`: the
images of a golden that did not match, and `trace.html`, each step of the test
with the element tree, the accessible tree and the frame it came to.

## Spelling

US spelling, in code and in text: `initializer`, `color`, `canceled`,
`optimize`, `behavior`, `center`, `license`; one `l` in `labeled` and
`signaled`, two in `cancellation`. It holds for names, messages, comments,
documents, tests and the names of files.

```bash
python3 -I -X utf8 tools/spelling/us.py --check
```

lists what is not, as CI does, and `--write` in its place respells and
renames. Names from outside (CSS's colors, ARIA's attributes, GitHub Actions'
functions), misspellings an example makes on purpose and data from elsewhere
stay as they are: `EXCEPTIONS` in
[tools/spelling/us.py](tools/spelling/us.py) is the one list of them, each
with its reason. The words it knows come from Sable's repository, which has
the same tool.

## Results that may be dropped

A public function that does something and gives back only whether it did, or
how much, is `@discardable`: `document.moveFocus(.Next)` is a statement. One
whose result is the point is not: a question, a value it made, a count that
says whether the caller has more to do. What starts a listener gives back a
`Subscription`, and is `@discardable`, as one that is to stay needs no keeping.

## Names of properties

The same thing has the same name on every control, in code and in markup:

| What it says | Name | As in |
|---|---|---|
| More than one may be chosen or open | `allowsMultiple` | `Accordion`, `DataGrid`, `TreeView` |
| What it holds may be dragged | `allowsDrag` | `TreeView` |
| What it holds may be renamed | `allowsRename` | `TreeView` |
| A part of it is shown | `shows` and the part | `ColorPicker.showsOpacity`, `CodeDiffEditor.showsReverts`, `CodeMergeEditor.showsBase` |
| What closes it | `closesOn` and what does | `Overlay.closesOnPressOutside`, `Overlay.closesOnEscape` |
| Someone may do something to it | `is` and `-able` | `DockPanel.isClosable`, `DataGridColumn.isSortable`, `SplitView.isCollapsible` |
| How many items it is given | `itemCount` | `DataGrid`, `VirtualizingPanel`, `VirtualizingGrid` |
| What is none | an optional, never -1 or a NaN | `CodeEditor.rowOf(_:)` |
| Items or lines from one to another | a `Range<Int>` | `CodeFold.lines`, `CodeLineChange.original` |
| A point of the document | a `PointF`, at `at:` | `Document.hitTest(at:)` |

The code editors keep Monaco's name for a switch Monaco has (`minimap`,
`glyphMargin`, `stickyScroll`, `dragAndDrop`, `hideUnchangedRegions`), so that
its documentation serves; the type's comment says so.

## Adding a module

1. Make `src/<Name>/` with an index file `src/<Name>/<Name>.sb` holding the
   module's comment and no declarations.
2. Give each type its own file beside it, named after the type.
3. Add the module to `modules:` in `package.sb` with its tier, `.core` or
   `.extension`. A core module may not import an extension one.
4. Add a `tests/<Name>/<Type>Tests.sb` per type, and a row to the table in
   [README.md](README.md).

## The conformance suites

```bash
python3 -I tools/conformance/layout/fetch.py
```

```bash
tools/conformance/css/fetch.sh
```

```bash
python3 -I tools/conformance/shaping/fetch.py
```

```bash
python3 -I tools/conformance/text/fetch.py
```

```bash
python3 -I tools/conformance/scales/fetch.py
```

```bash
python3 -I tools/conformance/markdown/fetch.py --run
```

```bash
python3 -I tools/conformance/tailwind/fetch.py
```

```bash
tools/conformance/styling/collect.sh --vixen ~/Projects/Vixen
```

```bash
tools/conformance/markup/collect.sh --vixen ~/Projects/Vixen
```

```bash
tools/conformance/utilities/collect.sh --vixen ~/Projects/Vixen
```

None of them runs in the unit-test job, and a test that reads a suite skips
with the reason until its script has been run. The layout, CSS, shaping,
text, scales, markdown and tailwind ones run nightly in CI, with the golden-image comparisons
(`.github/workflows/conformance.yml`); the styling, markup and utilities
ones read a Vixen checkout on the machine, so they are local only, and will
stay that way — a job for any of them could only skip every case and report
success over data a runner never had. [tools/conformance/README.md](tools/conformance/README.md)
says what each one fetches, which revision it is at, and where the two
differ from a browser on purpose.

## The benchmarks in CI

`.github/workflows/benchmarks.yml` runs every benchmark under `benches/`
with `sable bench --counters` on Linux, nightly at 04:00 UTC on master. Its
summary has a table of each one's instructions, allocations, bytes and
retains against the last successful master run, and it fails when one
misses a target in [benches/targets.toml](benches/targets.toml). To run it
on a branch, once it is pushed:

```bash
gh workflow run benchmarks.yml --ref <branch>
```

```bash
gh run list --workflow benchmarks.yml --branch <branch>
```

A pull request that changes the workflow, `tools/bench/` or the targets runs
it too. [benches/README.md](benches/README.md) says what it checks and why
times are shown there and not checked.

## Before opening a pull request

- `sable fmt --check` and `sable check --deny-warnings` pass, and so do
  `sable test --affected origin/master` and `sable test --doc --affected
  origin/master`.
- Anything not run or not verified is said plainly in the description.

## License

Anbu is under the [Apache License 2.0](LICENSE), and so is what you contribute
to it, by the license's section 5. What is copied from elsewhere (code, data,
a font, test cases) goes into [NOTICE](NOTICE) with its license, in the same
change.
