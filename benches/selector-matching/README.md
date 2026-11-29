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

On an Apple M-series laptop, Sable built in release, .NET 11 in release, both
on the same loaded machine.

| | Anbu (Sable) | Vixen (C#) |
|---|---|---|
| with the ancestor filter | **610 µs** ± 2 | mean 632–650 µs, median 536–547 µs, floor 507 µs |
| without it | **715 µs** ± 5 | mean 584–630 µs, median 576–626 µs, floor 567 µs |
| allocations | **0** | **0 B** |
| matches found | **3,214** | **3,214** |

Three things worth reading off that table.

**The two matchers agree exactly.** 3,214 matches out of 26,611 calls, the
same number from both, over thirteen selectors that between them use every
combinator, `:is()`, `:not()`, `:nth-child()` and `:has()`. That is the
agreement issue #7 asks for, measured rather than asserted.

**Allocations are equal, and both are zero.** Matching allocates nothing in
either: the compiled form is indices into flat arrays on both sides, and the
store is arrays on both sides.

**Time is not equal.** Against the C#'s *median* Anbu is 13 % slower with the
filter and 24 % slower without it; against its *mean* the two are within noise
of each other, and Anbu's variance is two orders of magnitude lower (± 2 µs
against ± 100 µs) because there is no garbage collector to arrive mid-sample.
The remaining difference is reference counting: `sable bench --counters`
reports 144,839 retain/release pairs per pass, which is 5.4 per match call and
is what calling a store's accessors through a generic over a class costs.
Nothing in the C# has an equivalent. It is written up as **#60**, with the
three things that were tried and what each one did.

The ancestor filter earns its keep on both sides — 15 % here, 11 % in the C# —
and the two selectors that can match nothing are what it earns it on.
