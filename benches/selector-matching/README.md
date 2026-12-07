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

On an Apple M-series laptop, Sable 0.9.2 built in release, .NET 11 in
release, both on the same loaded machine (#60).

| | Anbu (Sable) | Vixen (C#) |
|---|---|---|
| with the ancestor filter | **507 µs** ± 3, median 508 µs | mean 611–612 µs, median 514–516 µs, floor 501–508 µs |
| without it | **577 µs** ± 2, median 577 µs | mean 565–569 µs, median 564–569 µs, floor 561 µs |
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

**Time is equal with the filter and 2 % behind without it.** Against the
C#'s median Anbu is level with the filter on, the path the cascade takes, and
1.5–2.5 % slower with it off; against its mean Anbu is ahead on both, because
the C# has collections in its samples. Reference counting is no longer in it:
one retain a pass. What closed the gap (#60) was the store's accessors:
`StyleTree`'s check that an id is one of its elements was a `precondition`,
which builds its message where it stands and so kept every accessor from
being inlined, and a class test asked the store for the element's slot once
per class. The remaining 2 % is open in #60.

The ancestor filter earns its keep on both sides — 12 % here, 9 % in the C# —
and the two selectors that can match nothing are what it earns it on.
