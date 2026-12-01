# Contributing to Anbu

## The layout

| Where | What |
|---|---|
| `package.sb` | the manifest: the modules and their tiers |
| `sable-toolchain` | the toolchain version this repository is built with |
| `src/lib.sb` | the `Anbu` module's index: its comment, and no declarations |
| `src/<Type>.sb` | one file per type of `Anbu` itself |
| `src/<Module>/<Module>.sb` | that module's index: its comment, and no declarations |
| `src/<Module>/<Type>.sb` | one file per type, named after it |
| `tests/<Type>Tests.sb` | one per type, its module `<Type>Tests` |
| `tools/conformance/` | the scripts that fetch and run the conformance suites |
| `benches/` | `@bench` programs and their C# ports, where `sable bench` finds them |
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
sable check
```

```bash
sable test
```

```bash
sable test --doc
```

```bash
sable fmt
```

```bash
sable test --coverage
```

The three modes every module is run in:

```bash
sable test && SABLE_GENERICS=unspecialised sable test && SABLE_CHECK_SHARED=1 sable test
```

## Adding a module

1. Make `src/<Name>/` with an index file `src/<Name>/<Name>.sb` holding the
   module's comment and no declarations.
2. Give each type its own file beside it, named after the type.
3. Add the module to `modules:` in `package.sb` with its tier, `.core` or
   `.extension`. A core module may not import an extension one.
4. Add a `tests/<Type>Tests.sb` per type, and a row to the table in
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
tools/conformance/styling/collect.sh --vixen ~/Projects/Vixen
```

```bash
tools/conformance/markup/collect.sh --vixen ~/Projects/Vixen
```

None of them runs in the unit-test job, and a test that reads a suite skips
with the reason until its script has been run. The layout, CSS, shaping and text ones run
nightly in CI, with the golden-image comparisons
(`.github/workflows/conformance.yml`); the styling and markup ones read a
Vixen checkout on the machine, so they are local only, and will stay that
way — a job for either could only skip every case and report success over
data a runner never had. [tools/conformance/README.md](tools/conformance/README.md)
says what each one fetches, which revision it is at, and where the two
differ from a browser on purpose.

## Before opening a pull request

- `sable fmt --check`, `sable check`, `sable test` and `sable test --doc` all
  pass.
- The suite was run unfiltered, and in the three modes.
- Anything not run or not verified is said plainly in the description.
