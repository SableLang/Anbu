# Selector matching

Matching a stylesheet's selectors against every element of a deep tree: the
cascade's inner loop, and what issue #7 asks to be no worse than the C# at.

| | |
|---|---|
| The tree | 2,047 elements, eleven deep, four tags, five classes, an id on every eleventh |
| The selectors | thirteen: a class, a descendant chain, a child pair, both sibling pairs, an id-rooted descendant, a compound, `:is()`, `:not()`, `:nth-child()`, `:has()`, and two that can match nothing |
| The measurement | every element against every selector — 26,611 match calls — with the ancestor filter and without it |

```bash
sable bench
```

`matching.sb` is the benchmark; `matching.cs` is the same tree, the same
selectors and the same loop against **Vixen.Ui.Styling's own matcher**, so the
comparison is against Vixen rather than against a guess. It is not part of any
solution; to run it:

```bash
dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.Styling/Vixen.Ui.Styling.csproj
```

and a four-line project of its own that compiles `matching.cs` against the
built `Vixen.Ui.Styling.dll`, `Vixen.Core.Mathematics.dll` and ExCSS 4.3.2
from the NuGet cache. It prints the mean, the median and the floor of fifteen
samples, because `sable bench` reports a mean with a confidence interval and
comparing a floor against a mean would flatter whichever was measured the
second way.

## What it measured

On an Apple M-series laptop, Sable 0.17.0 built in release, .NET 11 in
release, six runs of each in turn on the same loaded machine (#60).

| | Anbu (Sable) | Vixen (C#) |
|---|---|---|
| with the ancestor filter | **474–495 µs** | 497–511 µs |
| without it | **537–552 µs** | 554–566 µs |
| allocations | **0** | **0 B** |
| retains a pass | **1** | — |
| matches found | **3,214** | **3,214** |

Three things worth reading off that table.

**The two matchers agree exactly.** 3,214 matches out of 26,611 calls, the
same number from both, over thirteen selectors that between them use every
combinator, `:is()`, `:not()`, `:nth-child()` and `:has()`. That is the
agreement issue #7 asks for, measured rather than asserted.

**Allocations are equal, and both are zero.** Matching allocates nothing in
either: the compiled form is indices into flat arrays on both sides, and the
store is arrays on both sides.

**Anbu is a little ahead in time, with the filter and without it.** Neither
pair of ranges overlaps. Reference counting is not in it: one retain a pass.
It was 10–20 % behind once (#60). What closed the gap was Sable no longer
retaining a class passed through a generic, the store's accessors being
inlined, and a class test asking the store for the element's slot once
rather than once per class.

The ancestor filter earns its keep on both sides — 12 % here, 10 % in the C# —
and the two selectors that can match nothing are what it earns it on.
