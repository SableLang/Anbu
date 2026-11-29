# Contributing to Anbu

## The layout

| Where | What |
|---|---|
| `package.sb` | the manifest: the modules and their tiers |
| `sable-toolchain` | the toolchain version this repository is built with |
| `src/lib.sb` | the `Anbu` module: the element tree and the passes |
| `src/<Module>/` | one directory per module, its files declaring `module Anbu.<Module>` |
| `tests/` | `<Type>Tests.sb`, one per type |
| `tools/conformance/` | the scripts that fetch and run the conformance suites |
| `benchmarks/` | `@bench` programs and their C# ports |
| `docs/` | the architecture and the formats |
| `examples/` | programs built on the toolkit |

A module's directory name is the part of its name after `Anbu.`, dots and
all: `Anbu.Styling.Utilities` is `src/Styling.Utilities/`.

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

1. Make `src/<Name>/`, its files declaring `module Anbu.<Name>`.
2. Add it to `modules:` in `package.sb` with its tier, `.core` or
   `.extension`. A core module may not import an extension one.
3. Add its tests under `tests/`, and a row to the table in
   [README.md](README.md).

## Before opening a pull request

- `sable fmt --check`, `sable check`, `sable test` and `sable test --doc` all
  pass.
- The suite was run unfiltered, and in the three modes.
- Anything not run or not verified is said plainly in the description.
