# Utility generation

Generating the utilities one document uses: the sheet `Anbu.Styling.Utilities`
writes from the classes a document names, and what issue #8 asks to cost no
more than Vixen's generator.

| | |
|---|---|
| The document | 153 distinct classes: spacing, sizing, the type scale, colours with and without an opacity, borders, rings, shadows, transforms, gradients, scoped families, under states, breakpoints, a container query, `dark:`, `group-*`, `peer-*`, an attribute, an arbitrary variant and an arbitrary property |
| The measurement | one `generate` of all of them, the families already built (the steady state of both); the same with a generator of its own each time; and generating then loading the sheet |

```bash
sable bench
```

`generation.sb` is the benchmark; `generation.cs` is the same classes
through **Vixen.Ui.Styling.Utilities' own generator**, which writes the same
sheet byte for byte (151 rules, 11,597 bytes — two of the 153 are refused by
both). It is not part of any solution; its header says how to run it.

## What it measured

On an Apple M-series laptop under a load average of 5–8, Sable built by
`sable bench` (v0.5.0 toolchain), .NET 11 in release.

| | Anbu (Sable) | Vixen (C#) |
|---|---|---|
| one generation, families built | **98 µs** ± 2 | mean 411–419 µs, median 313–384 µs, floor 119–123 µs |
| allocated | **145.5 KiB**, 1,433 allocations | **174.2 KiB** (178,408 B) |
| instructions | 1.23 M | — |
| the sheet | 151 rules, 11,597 bytes | 151 rules, 11,597 bytes — the same text |

`generatingThemFromNothing` (every family built inside the measurement:
194 µs, 249 KiB) has no Vixen equal, since Vixen builds all 328 families once
in a static constructor; `generatingAndLoadingThem` (1.15 ms, 2.6 MiB) is
mostly `StyleSheetLoader`'s, and Vixen's loader is ExCSS, so it is not held
against anything.

What took the allocations under .NET's: reading a class through its UTF-8
view rather than a copy, keeping each class name's cut into family and
value, writing a selector that is the class alone straight into the sheet,
and writing a whole number without the seven-significant-digit route.
