# Utility classes

A utility is a class that no sheet has to declare. `p-4` is `padding: 16px`,
and `hover:bg-blue-500` a background while the pointer is over the element.
They are Tailwind CSS's, with the names, the scales and the theme of its
version 4. [What differs](#what-differs-from-tailwind) is at the end.

Only the classes that are used make a rule. The rules are in
`@layer utilities`, after the layers `theme`, `base` and `components`. So a
utility counts over a control's own look, and a rule in no layer counts over
a utility.

## Turning them on

They are off until a program asks for them. A `HotReloadHost`
(`Anbu.HotReload`) made with `utilities: true` writes the rules for the
classes its documents name, reads the `@theme`, `@utility` and `@apply` of
the sheets it loads, and does all of it again on each reload.

```sable
let document = Document()
let host = HotReloadHost(document: document, utilities: true)
host.loadStyleSheet(FilePath("ui/app.acss"), "@theme { --spacing: 2px; }")
_ = host.mount(FilePath("ui/page.axml"), "<panel class=\"p-4\"/>", in: document.root)
document.update()
assert(document.styleText(of: document.root.child(at: 0), "padding-top") == "8px")
```

A view written in code ([`Anbu.Views`](09-views.md#the-look)) has them with
`ViewUtilities(in: document)`, whose `load(_:)` takes the sheets.

A class that the program adds to an element by itself (`addClass`) is not seen:
the rules are for what the documents and the views say. A class that is no utility, and that no rule names, is in
`utilityDiagnostics`, with what was probably meant.

A `PreviewBoard` takes `utilities: true` too, for the pictures of
`anbu preview`. A program without a host does the steps itself with
`Anbu.Styling.Utilities`: `ThemeTokens.parse(_:)`, `ThemeTokens.strip(_:)`,
`ApplyExpander.expand(_:)` and `UtilityGenerator.generate(_:)`, whose sheet
`Document.load(_:)` takes.

## The theme

A `@theme` block in a sheet declares the values the utilities have. This
sheet has a color, a radius and a size of text of its own, and a rule made of
utilities:

```css
@theme {
    --color-brand: #3366cc;
    --radius-card: 10px;
    --text-note: 13px;
}

note {
    @apply px-3 text-note hover:bg-brand/20;
}
```

```xml
<card class="flex-col gap-2 p-4 rounded-card bg-brand">
    <note>Saved</note>
</card>
```

Tailwind's own theme is there to begin with, and a project's is laid over it.

| Name | What reads it |
|---|---|
| `--color-*` | `bg-*`, `text-*`, `border-*` and every other class of a color |
| `--spacing` | one step: `p-4` is four of them |
| `--spacing-*` | a step with a name of its own |
| `--text-*`, `--text-*--line-height` | `text-*`, a size with its line height |
| `--font-*`, `--font-weight-*` | `font-*` |
| `--leading-*`, `--tracking-*` | `leading-*`, `tracking-*` |
| `--radius-*` | `rounded-*` |
| `--shadow-*`, `--inset-shadow-*`, `--drop-shadow-*`, `--text-shadow-*` | the class of each |
| `--blur-*` | `blur-*`, `backdrop-blur-*` |
| `--ease-*`, `--animate-*` | `ease-*`, `animate-*`; a `@keyframes` in the block is written with it |
| `--breakpoint-*` | the variants `sm:`, `max-sm:` and the rest |
| `--container-*` | the variants `@sm:`, `@max-sm:` and the rest, and `max-w-*` |
| `--dark-mode` | `class` has `dark:` ask for the class `dark` on an element above; anything else asks for the reader's color scheme |

`initial` takes one out (`--color-blue-500: initial`), a whole group
(`--color-*: initial`) or everything (`--*: initial`).

A word after `@theme` says how its block counts. `default` gives way to what
the project declares elsewhere, `static` has every variable written whether a
sheet names it or not, and `reference` has none written. `inline` changes
nothing, as every block is read that way: a class holds the value and not a
`var()` of it, so `--color-brand` set on an element does not change `bg-brand`
there. For a color that is to change as the program runs, name a variable:
`--color-brand: var(--brand)`.

`@apply` writes the declarations of the classes it lists into the rule it is
in, in the order the utilities have among each other and not that of the list.
One with a variant becomes a nested rule.

`@utility` at the top of a sheet makes a class of your own, which takes
variants, `!` and `@apply` as the others do:

```css
@utility tidy { padding: 1px }

.card { @apply tidy; }
```

It holds declarations alone. Named like a class there is, `container`, it adds
to it.

## The parts of a class

| Class | What it says |
|---|---|
| `p-4` | a family and a value |
| `-mt-4` | a negative value |
| `md:hover:p-4` | variants, the outermost first |
| `bg-blue-500/50` | a color at an opacity |
| `w-1/2` | a fraction |
| `text-sm/6` | a size of text and a line height |
| `w-[calc(100%-2rem)]` | any value, with `_` for a space |
| `bg-(--accent)` | the value of a variable |
| `bg-[color:var(--accent)]` | a value with its type said |
| `[z-index:3]` | any property |
| `p-4!` | `!important` |

## The variants

A width of the theme and wider:

<!-- begin: breakpoints -->

`2xl:`, `lg:`, `md:`, `sm:`, `xl:`

<!-- end: breakpoints -->

With `max-` before it, narrower than that; `min-[600px]:` and `max-[600px]:`
take any width. `@sm:`, `@max-sm:` and `@[30rem]:` ask the same of the nearest
container (`@container`), and `@sm/name:` of one by its name.

The others, in the order their rules are written, the later one counting where
two are equal otherwise. A `*` stands for what goes on: `group-hover:`,
`not-first:`, `data-[state=open]:`, `nth-3:`, `supports-[display:grid]:`.

<!-- begin: variants -->

`*:`, `**:`, `not-*:`, `group-*:`, `peer-*:`, `marker:`, `selection:`,
`placeholder:`, `backdrop:`, `details-content:`, `before:`, `after:`,
`first:`, `last:`, `only:`, `odd:`, `even:`, `first-of-type:`,
`last-of-type:`, `only-of-type:`, `open:`, `default:`, `checked:`,
`indeterminate:`, `placeholder-shown:`, `optional:`, `required:`, `valid:`,
`invalid:`, `user-valid:`, `user-invalid:`, `in-range:`, `out-of-range:`,
`read-only:`, `empty:`, `focus-within:`, `hover:`, `focus:`, `focus-visible:`,
`active:`, `enabled:`, `disabled:`, `inert:`, `in-*:`, `has-*:`, `aria-*:`,
`data-*:`, `nth-*:`, `nth-last-*:`, `nth-of-type-*:`, `nth-last-of-type-*:`,
`supports-*:`, `motion-safe:`, `motion-reduce:`, `contrast-more:`,
`contrast-less:`, `max-*:`, `min-*:`, `@max-*:`, `@min-*:`, `portrait:`,
`landscape:`, `ltr:`, `rtl:`, `dark:`, `starting:`, `print:`,
`forced-colors:`, `inverted-colors:`, `pointer-none:`, `pointer-coarse:`,
`pointer-fine:`, `any-pointer-none:`, `any-pointer-coarse:`,
`any-pointer-fine:`, `noscript:`

<!-- end: variants -->

`[&>label]:` is a selector of one's own, with `&` for the element, and
`[@media_print]:` an at-rule.

## The families

What a class can begin with. `space-x-*`, `space-y-*` and `divide-*` are about
the children of the element.

<!-- begin: families -->

`@container`, `absolute`, `accent`, `align`, `animate`, `aspect`, `auto-cols`,
`auto-rows`, `backdrop-blur`, `backdrop-brightness`, `backdrop-contrast`,
`backdrop-filter`, `backdrop-grayscale`, `backdrop-hue-rotate`,
`backdrop-invert`, `backdrop-opacity`, `backdrop-saturate`, `backdrop-sepia`,
`basis`, `bg`, `bg-clip`, `bg-conic`, `bg-linear`, `bg-origin`, `bg-position`,
`bg-radial`, `bg-size`, `block`, `blur`, `border`, `border-b`, `border-be`,
`border-bs`, `border-e`, `border-l`, `border-r`, `border-s`, `border-spacing`,
`border-spacing-x`, `border-spacing-y`, `border-t`, `border-x`, `border-y`,
`bottom`, `box-border`, `box-content`, `box-decoration`, `break-all`,
`break-keep`, `break-normal`, `break-words`, `brightness`, `capitalize`,
`caret`, `clear`, `col`, `col-end`, `col-span`, `col-start`, `collapse`,
`contain`, `container`, `content`, `contents`, `contrast`, `cursor`,
`decoration`, `delay`, `diagonal-fractions`, `divide`, `divide-x`, `divide-y`,
`drop-shadow`, `duration`, `ease`, `end`, `fill`, `filter`, `fixed`, `flex`,
`float`, `flow-root`, `font`, `font-features`, `font-stretch`, `from`, `gap`,
`gap-x`, `gap-y`, `grayscale`, `grid`, `grid-cols`, `grid-flow`, `grid-rows`,
`grow`, `h`, `hidden`, `hue-rotate`, `hyphens`, `indent`, `inline`,
`inline-block`, `inline-flex`, `inline-grid`, `inset`, `inset-be`, `inset-bs`,
`inset-e`, `inset-ring`, `inset-s`, `inset-shadow`, `inset-x`, `inset-y`,
`invert`, `invisible`, `isolate`, `isolation-auto`, `italic`, `items`,
`justify`, `justify-items`, `justify-self`, `leading`, `left`, `line-clamp`,
`line-through`, `lining-nums`, `list`, `list-image`, `list-item`, `lowercase`,
`m`, `mask`, `mask-add`, `mask-alpha`, `mask-b-from`, `mask-b-to`,
`mask-clip`, `mask-conic`, `mask-conic-from`, `mask-conic-to`, `mask-exclude`,
`mask-intersect`, `mask-l-from`, `mask-l-to`, `mask-linear`,
`mask-linear-from`, `mask-linear-to`, `mask-luminance`, `mask-match`,
`mask-no-clip`, `mask-none`, `mask-origin`, `mask-position`, `mask-r-from`,
`mask-r-to`, `mask-radial`, `mask-radial-at`, `mask-radial-from`,
`mask-radial-to`, `mask-size`, `mask-subtract`, `mask-t-from`, `mask-t-to`,
`mask-x-from`, `mask-x-to`, `mask-y-from`, `mask-y-to`, `max-block`, `max-h`,
`max-inline`, `max-w`, `mb`, `mbe`, `mbs`, `me`, `min-block`, `min-h`,
`min-inline`, `min-w`, `ml`, `mr`, `ms`, `mt`, `mx`, `my`, `no-underline`,
`normal-case`, `normal-nums`, `not-italic`, `not-sr-only`, `object`,
`oldstyle-nums`, `opacity`, `order`, `ordinal`, `origin`, `outline`,
`outline-hidden`, `outline-offset`, `overflow`, `overflow-x`, `overflow-y`,
`overline`, `overscroll`, `overscroll-x`, `overscroll-y`, `p`, `pb`, `pbe`,
`pbs`, `pe`, `pl`, `place-content`, `place-items`, `place-self`,
`placeholder`, `pointer-events`, `pr`, `proportional-nums`, `ps`, `pt`, `px`,
`py`, `relative`, `right`, `ring`, `ring-offset`, `rotate`, `rotate-x`,
`rotate-y`, `rotate-z`, `rounded`, `rounded-b`, `rounded-bl`, `rounded-br`,
`rounded-e`, `rounded-ee`, `rounded-es`, `rounded-l`, `rounded-r`,
`rounded-s`, `rounded-se`, `rounded-ss`, `rounded-t`, `rounded-tl`,
`rounded-tr`, `row`, `row-end`, `row-span`, `row-start`, `saturate`, `scale`,
`scale-3d`, `scale-none`, `scale-x`, `scale-y`, `scale-z`, `scheme`, `scroll`,
`scroll-m`, `scroll-mb`, `scroll-mbe`, `scroll-mbs`, `scroll-me`, `scroll-ml`,
`scroll-mr`, `scroll-ms`, `scroll-mt`, `scroll-mx`, `scroll-my`, `scroll-p`,
`scroll-pb`, `scroll-pbe`, `scroll-pbs`, `scroll-pe`, `scroll-pl`,
`scroll-pr`, `scroll-ps`, `scroll-pt`, `scroll-px`, `scroll-py`, `scrollbar`,
`scrollbar-thumb`, `scrollbar-track`, `select`, `self`, `sepia`, `shadow`,
`shrink`, `size`, `skew`, `skew-x`, `skew-y`, `slashed-zero`, `snap`,
`space-x`, `space-y`, `sr-only`, `stacked-fractions`, `start`, `static`,
`sticky`, `stroke`, `tab`, `table`, `table-cell`, `table-row`, `tabular-nums`,
`text`, `text-shadow`, `to`, `top`, `tracking`, `transform`, `transition`,
`translate`, `translate-3d`, `translate-none`, `translate-x`, `translate-y`,
`translate-z`, `truncate`, `underline`, `underline-offset`, `uppercase`,
`via`, `visible`, `w`, `whitespace`, `wrap`, `z`

<!-- end: families -->

## What differs from Tailwind

- **A few variants style a part of a control.** `placeholder:` and
  `placeholder-*` are about the prompt of a control that has a
  `placeholder`, `backdrop:` about what is behind a dialog or a drawer, and
  `details-content:` about the content of an expander. `open:` is a control's `:open` state.
- **`selection:` takes a background only**, as that is the one thing a
  selection paints.
- **`hover:` has no `(hover: hover)` around it.** The state comes from a
  pointer that hovers and from nothing else.
- **`ltr:` and `rtl:` ask for the direction of the element**, not for a `dir`
  attribute above it.
- **These variants are not there:** `first-letter:`, `first-line:`, `file:`,
  `visited:`, `target:` and `autofill:`.
- **These utilities are not there**, since nothing in Anbu reads their
  property: `appearance-*`, `bg-blend-*`, `mix-blend-*`, `border-collapse`,
  `border-separate`, `caption-*`, `inline-table`, the
  `table-*` of captions, columns and row groups,
  `break-after-*`, `break-before-*`, `break-inside-*`, `columns-*`,
  `field-sizing-*`, `antialiased`, `subpixel-antialiased`, `resize`,
  `will-change-*`, `zoom-*`, `scrollbar-gutter-*`, `touch-*`, `backface-*`,
  `perspective-*`, `transform-3d` and the others of `transform-style` and
  `transform-box`, `mask-type-*` and `forced-color-adjust-*`.
- **`sr-only` does not clip**, as nothing reads `clip-path`.
- **`transition` is of every property**, where Tailwind lists some.
- **A `@theme` is always `inline`**, as above, and `prefix()` is refused.
- **An `@utility` takes no value** (`@utility tab-*`), and holds no rules.

[`TailwindDifferences.txt`](../tests/Styling.Utilities/TailwindDifferences.txt)
has every class of Tailwind's own tests whose rule is another here, with the
reason. Most of them say the same in other words.
