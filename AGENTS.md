# Working on Anbu: notes for coding agents

Anbu is a UI toolkit written in Sable, ported from the C# UI framework of
Vixen (`~/Projects/Vixen`, the `Core/Vixen.Ui*` projects). It depends on
nothing but the Sable toolchain. [README.md](README.md) has the modules and
their tiers; [CONTRIBUTING.md](CONTRIBUTING.md) has the layout and the
commands; this file is what to hold to while changing things.

## Ground rules

- **Nothing but the toolchain.** No packages, no C, no bindings. Where
  something is missing, it is written here or in Sable's standard library —
  never pulled in.
- **No engine, no GPU, no window.** Nothing here opens a window, touches
  Vulkan or names Vixen. The draw list (`Anbu.Draw`) is the seam: the
  software back end over `Sable.Drawing` lives here, the GPU one and the
  window host in [SableLang/Platform](https://github.com/SableLang/Platform)
  (`platform-ui`). A dependency may point
  from those at Anbu, never the other way.
- **A gap in Sable is fixed in Sable.** Where the fix is too big for the
  change at hand, a workaround may stay only with an issue here that shows
  the gap, links the Sable issue, and names every place the workaround is
  used (file, line, what to undo), so it can be taken out when the gap
  closes. Label it `blocked: sable`.
- **Breaking changes are fine:** there are no users. No deprecation shims.
- **One spelling for each thing.** Before adding API, look for what exists
  (and in the other modules); extend it rather than add a rival.
- **US spelling,** in code and in text: names, messages, comments, documents,
  tests and file names (`initializer`, `color`, `canceled`, `behavior`,
  `center`). `python3 -I -X utf8 tools/spelling/us.py --check`, run by CI,
  lists what is not, and `--write` respells it. What stays (names and data
  from outside) is in its `EXCEPTIONS`, each with the reason; a new one is
  added there and nowhere else.
- **One public type per file, named after it.** `Specificity` is in
  `src/Styling/Specificity.sb` and nothing else is. Not two enums because
  they are short, not a struct and its error, not a type and its helpers —
  a type is a domain boundary and the file is that boundary. A private type
  that exists only to serve the public one in the same file may stay with
  it; the moment it is used elsewhere it gets its own file.
  `python3 -I tools/check-type-files.py`, run by CI, fails when one is
  named from another file; a use that never names it (an enum's `.Case`
  passed to a function of its file) is for the reader to catch.
- **Each module has an index file,** `src/<Module>/<Module>.sb`
  (`src/lib.sb` for `Anbu` itself), holding the module's own comment — what
  belongs in it, what it was ported from, what it is waiting on — and
  declaring nothing at all.
- **Every module is core or an extension,** listed in `package.sb`. A core
  module never imports an extension one, even through another (S3239); a new
  module gets a tier.
- **ACSS targets the current level of each CSS module** (the CSS Snapshot
  2026), not what ExCSS supported: Syntax 3, Selectors 4, Cascade 5,
  Nesting 1, Scoping 1, Containment 3, Conditional 4, Media Queries 4,
  Values 4, Color 4 and the Properties and Values API 1. `src/Styling/
  Styling.sb` has the list with each one's maturity. There is no CSS Syntax
  Level 4: Level 3 is the current level.
- Conformance data from official sources (Yoga, Taffy, web-platform-tests,
  Unicode) may be downloaded into `tools/conformance/data`, treated as
  untrusted and never executed. It is not committed: a repeatable script goes
  under `tools/conformance/<area>/` and small cases under `tests/`.

## Building and testing

```bash
sable check --deny-warnings
sable test --affected origin/master
sable test --doc --affected origin/master
sable fmt --check
```

- Run from the repository root: tests find their data from there.
- **Run only the tests your change reaches, never the whole suite.**
  `sable test --affected origin/master` selects the test modules of the
  units your branch changed (commits, staged and unstaged edits, new files)
  and of every unit depending on them; `--list` says which and why. A pull
  request's CI runs the same selection, with the doc examples on Linux alone,
  and master's CI runs everything after the merge and, on every system, each
  night. While developing, a filter (`sable test <TestClass>`) is enough.
- A change to `package.sb`, `sable.lock` or `sable-toolchain` selects every
  test. That is the one case where the whole suite runs, and it does so
  through `--affected` too.
- A changed file `--affected` lists as unmapped (a data file, a script)
  reaches no test: declare it in the manifest's `[tests]` inputs or data, or
  run the tests that read it by name.
- The toolchain is pinned in `sable-toolchain`. Raising it is a change of its
  own, with the reason in the commit message.

## Tests

- `expect`, `require`, `expectThrows`, cases with `@test(arguments:)`,
  fixtures, `forAll`. One test file per type, named `<Type>Tests.sb`, its
  module `<Type>Tests`, in the folder of `tests/` that mirrors the type's
  folder of `src/`: `src/Controls/Select/Select.sb` is tested by
  `tests/Controls/Select/SelectTests.sb`, and a type of `Anbu` itself
  (`src/Document.sb`) by `tests/DocumentTests.sb`. A type's tests are in
  that one file, in sections (`// ---- ... ----`) where it has many, never
  split across `<Type><Topic>Tests.sb` files beside it.
- Three kinds of suite are allowed beside that rule, each named for what
  it tests rather than for a type: a **feature** suite, for behavior no
  one type owns, `<Feature>Tests.sb` (`AccessibilityTests`,
  `KeyboardNavigationTests`, `OrderTests`, and inline layout's
  `Inline<Topic>Tests`); a **conformance** suite, reading an outside
  suite's data, `<Area>ConformanceTests.sb` (`CascadeConformanceTests`,
  `ShapingConformanceTests`); and a **protocol**'s, which is tested through
  the types that conform to it, in their files (`Window` and `WindowHost`
  in `SurfaceTests`), and has a `<Protocol>Tests.sb` only where it has
  behavior of its own. A concrete type still has its own file. A suite
  goes in the folder of its main subject's module (`InlineConformanceTests`
  in `tests/Layout/`), and the data it reads beside it.
- A module name is the file's own `module` line, not its folder, so a test
  file moves without renaming its tests; its snapshots move with it
  (`__snapshots__/` is beside the test's file). The test fonts
  (`tests/fonts/`) and the goldens (`tests/golden/`, where `GoldenImage`
  looks) stay at the top of `tests/`.
- **No test may depend on the clock, the network or scheduling.** A UI test
  says which pass to run (`Anbu.Testing`'s `TestPass`) rather than waiting
  for one. Use a `TestClock` for time and animation.
- The conformance suites are read as data by `@test(arguments:)`, never
  generated into tests: that is what made Vixen's suite 64,000 lines.
- What a runner may lack is a `skip(if:)` with the reason, not a silent pass.
- Each type has tests, doc comments with ```sable examples, and coverage of
  at least 85% of lines and 70% of branches.

## Porting from Vixen

- Read the C# before writing the Sable: the projects are in
  `~/Projects/Vixen/Core/Vixen.Ui*`, and their tests say what the behavior
  is meant to be.
- Keep the names where they still fit, so a file can be read beside its
  original. Drop the `Vixen.Ui` prefix: `Vixen.Ui.Layout` is `Anbu.Layout`.
- Vixen's workarounds are not to be ported. The three ExCSS ones (`@layer`,
  system color keywords, relative selectors in `:has()`) are to be right
  here.
- Port bottom-up: `Anbu.Reactive`, `Anbu.Input` and `Anbu.Layout` first,
  since they depend on nothing, then `Anbu.Text` and `Anbu.Styling`, then
  `Anbu.Markup`, then the core, and `Anbu.Controls` last — it is worth
  nothing until layout, text and the cascade pass their own suites.

## Language habits

[Sable's best practices](https://github.com/Rikarin/Sable/blob/master/docs/10-best-practices.md)
say which construct to reach for, what each costs, and what to write in place
of a habit from C#. On top of it:

- `_ = expr` discards a value; `let _ = expr` is a lint warning.
- An `if let`/`while let` binding ends with the statement or the loop turn.
- A computed property is `var x: T => expr`, or `var x: T { get { ... } }`.

## Commits and issues

- No `Co-Authored-By` lines in commit messages.
- `Fixes #N` only when every "Done when" item of the issue is truly met;
  otherwise `Part of #N`.
- A report or issue says what was not run or not verified, plainly.
