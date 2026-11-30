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
