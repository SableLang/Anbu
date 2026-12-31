# Stylesheets

A sheet is an `.acss` file: CSS, read by Anbu's own parser. A program loads
one with `Document.load(_:)`, a control brings its own, and a component has
one in its `<style>`. [The architecture page](01-architecture.md) lists the
CSS modules and the level of each that is the target. Classes such as `p-4`,
which no sheet has to declare, are on [their own page](08-utilities.md).

```css
:root { --accent: #3366cc; font-family: Helvetica, Arial; }

card {
    flex-direction: column;
    gap: 8px;
    padding: 12px;
    border-radius: 6px;

    &:hover { background-color: color-mix(in oklab, var(--accent), white 85%); }
    > heading { font-size: 20px; }
}

@media (prefers-color-scheme: dark) {
    :root { --accent: #88aaff; }
}
```

## What differs from a browser

- **The initial `display` is `flex`.** An element is a flex container in a
  row unless a rule says otherwise. Two elements in the root are side by
  side; write `flex-direction: column` or `display: block` on what holds
  them.
- **There is no sheet of a browser's own.** `div`, `p` and `h1` are tags like
  any other and look like nothing until a rule names them.
- **A control is selected by its tag, not by its name in markup.** `<Button>`
  makes an element whose tag is `button`, so the selector is `button`.
  `Button { … }` selects nothing. [The controls](05-controls.md) lists each
  tag. A plain `<button>` in markup has the same tag and none of the
  behavior, and binding warns of it (M326).
- **A sheet's mistakes are said where someone asks.** `anbu check` and a build
  with `@markupCode` report a property nothing reads, a value a property
  does not take, and a selector that is refused, each at its line. A running
  document reports them in `Document.styles.diagnostics`, and those of the
  values only where `Document.checksStyleSheets` is set. Without it, a
  declaration that is not understood is left out, as in a browser.
- **Text needs a font.** A document that was given none, neither
  `Document.fonts` nor a `Document.fontCollection` that has the family,
  measures every text as empty.
- **States of its own.** `:leaving` matches an element that is on its way out,
  and `:moving` a row that glides to its new place. `:open` matches what is
  open.
- **Text cannot be selected unless a sheet says so.** `user-select` is `none`
  at the root of a document, where a browser's is `text`: an application's
  headings and labels are not a page's. `user-select: text` turns it on for a
  part, and `:root { user-select: text }` for all of it. Text fields and the
  editors have a selection of their own.

## Which selectors are read

Type, class, id and attribute selectors, `*`, `&`, the combinators `>`, `+`,
`~` and the descendant's space. Of the pseudo-elements, these:

<!-- begin: pseudo-elements -->

`::after`, `::before`, `::marker`, `::part`, `::slotted`

<!-- end: pseudo-elements -->

Any other is refused, `::placeholder` among them, and the rule goes with it.
A field's placeholder is an element of its own, `field-placeholder`, and
`:placeholder-shown` matches the field while it shows one:

```css
textbox field-placeholder { color: gray; }
textbox:placeholder-shown { border-color: gray; }
```

Of the pseudo-classes, these:

<!-- begin: pseudo-classes -->

`:active`, `:checked`, `:default`, `:dir`, `:disabled`, `:empty`, `:enabled`,
`:first-child`, `:first-of-type`, `:focus`, `:focus-visible`, `:focus-within`,
`:has`, `:host`, `:hover`, `:in-range`, `:indeterminate`, `:invalid`, `:is`,
`:lang`, `:last-child`, `:last-of-type`, `:leaving`, `:moving`, `:not`,
`:nth-child`, `:nth-last-child`, `:nth-last-of-type`, `:nth-of-type`,
`:only-child`, `:only-of-type`, `:open`, `:optional`, `:out-of-range`,
`:placeholder-shown`, `:read-only`, `:read-write`, `:required`, `:root`,
`:scope`, `:user-invalid`, `:user-valid`, `:valid`, `:where`

<!-- end: pseudo-classes -->

A pseudo-class that is not in the list, such as `:any-link` or `:modal`,
matches nothing, and the sheet has a warning that names it. A namespace
(`ns|a`) and the column combinator (`a || b`) are refused, and the rule goes
with them.

## Which properties are read

Any custom property (`--name`), and these. A property that is not in the list
does nothing.

<!-- begin: properties -->

`accent-color`, `align-content`, `align-items`, `align-self`, `all`,
`animation-delay`, `animation-direction`, `animation-duration`,
`animation-fill-mode`, `animation-iteration-count`, `animation-name`,
`animation-play-state`, `animation-timing-function`, `aspect-ratio`,
`backdrop-filter`, `background-attachment`, `background-clip`,
`background-color`, `background-image`, `background-origin`,
`background-position`, `background-repeat`, `background-size`, `block-size`,
`border-block-end-color`, `border-block-end-style`, `border-block-end-width`,
`border-block-start-color`, `border-block-start-style`,
`border-block-start-width`, `border-bottom-color`,
`border-bottom-left-radius`, `border-bottom-right-radius`,
`border-bottom-style`, `border-bottom-width`, `border-end-end-radius`,
`border-end-start-radius`, `border-inline-end-color`,
`border-inline-end-style`, `border-inline-end-width`,
`border-inline-start-color`, `border-inline-start-style`,
`border-inline-start-width`, `border-left-color`, `border-left-style`,
`border-left-width`, `border-right-color`, `border-right-style`,
`border-right-width`, `border-spacing`, `border-start-end-radius`,
`border-start-start-radius`, `border-top-color`, `border-top-left-radius`,
`border-top-right-radius`, `border-top-style`, `border-top-width`, `bottom`,
`box-decoration-break`, `box-shadow`, `box-sizing`, `caret-color`, `clear`,
`color`, `color-scheme`, `column-gap`, `contain`, `container-name`,
`container-type`, `content`, `counter-increment`, `counter-reset`,
`counter-set`, `cursor`, `direction`, `display`, `fill`, `filter`,
`flex-basis`, `flex-direction`, `flex-grow`, `flex-line-count`, `flex-shrink`,
`flex-wrap`, `float`, `font-family`, `font-feature-settings`,
`font-optical-sizing`, `font-size`, `font-style`, `font-synthesis-style`,
`font-synthesis-weight`, `font-variant-caps`, `font-variant-emoji`,
`font-variant-ligatures`, `font-variant-numeric`, `font-variation-settings`,
`font-weight`, `font-width`, `grid-auto-columns`, `grid-auto-flow`,
`grid-auto-rows`, `grid-column-end`, `grid-column-start`, `grid-row-end`,
`grid-row-start`, `grid-template-areas`, `grid-template-columns`,
`grid-template-rows`, `height`, `hyphens`, `inline-size`, `inset-block-end`,
`inset-block-start`, `inset-inline-end`, `inset-inline-start`, `isolation`,
`justify-content`, `justify-items`, `justify-self`, `left`, `letter-spacing`,
`line-break`, `line-clamp`, `line-height`, `list-style-image`,
`list-style-position`, `list-style-type`, `margin-block-end`,
`margin-block-start`, `margin-bottom`, `margin-inline-end`,
`margin-inline-start`, `margin-left`, `margin-right`, `margin-top`,
`mask-clip`, `mask-composite`, `mask-image`, `mask-mode`, `mask-origin`,
`mask-position`, `mask-repeat`, `mask-size`, `max-block-size`, `max-height`,
`max-inline-size`, `max-width`, `min-block-size`, `min-height`,
`min-inline-size`, `min-width`, `object-fit`, `object-position`, `opacity`,
`order`, `outline-color`, `outline-offset`, `outline-style`, `outline-width`,
`overflow`, `overflow-wrap`, `overflow-x`, `overflow-y`,
`overscroll-behavior-x`, `overscroll-behavior-y`, `padding-block-end`,
`padding-block-start`, `padding-bottom`, `padding-inline-end`,
`padding-inline-start`, `padding-left`, `padding-right`, `padding-top`,
`pointer-events`, `position`, `quotes`, `right`, `rotate`, `row-gap`, `scale`,
`scroll-behavior`, `scroll-margin-block-end`, `scroll-margin-block-start`,
`scroll-margin-bottom`, `scroll-margin-inline-end`,
`scroll-margin-inline-start`, `scroll-margin-left`, `scroll-margin-right`,
`scroll-margin-top`, `scroll-padding-block-end`, `scroll-padding-block-start`,
`scroll-padding-bottom`, `scroll-padding-inline-end`,
`scroll-padding-inline-start`, `scroll-padding-left`, `scroll-padding-right`,
`scroll-padding-top`, `scroll-snap-align`, `scroll-snap-stop`,
`scroll-snap-type`, `scrollbar-color`, `scrollbar-width`, `stroke`,
`stroke-width`, `tab-size`, `table-layout`, `text-align`, `text-align-last`,
`text-decoration-color`, `text-decoration-line`, `text-decoration-skip-ink`,
`text-decoration-style`, `text-decoration-thickness`, `text-indent`,
`text-orientation`, `text-overflow`, `text-shadow`, `text-transform`,
`text-underline-offset`, `text-underline-position`, `text-wrap-mode`,
`text-wrap-style`, `top`, `transform`, `transform-origin`,
`transition-behavior`, `transition-delay`, `transition-duration`,
`transition-property`, `transition-timing-function`, `translate`,
`unicode-bidi`, `user-select`, `vertical-align`, `visibility`,
`white-space-collapse`, `width`, `word-break`, `word-spacing`, `writing-mode`,
`z-index`

<!-- end: properties -->

These are shorthands. The cascade keeps their longhands:

<!-- begin: shorthands -->

`-webkit-line-clamp`, `animation`, `background`, `border`, `border-block`,
`border-block-color`, `border-block-end`, `border-block-start`,
`border-block-style`, `border-block-width`, `border-bottom`, `border-color`,
`border-inline`, `border-inline-color`, `border-inline-end`,
`border-inline-start`, `border-inline-style`, `border-inline-width`,
`border-left`, `border-radius`, `border-right`, `border-style`, `border-top`,
`border-width`, `container`, `flex`, `flex-flow`, `font`, `font-stretch`,
`font-synthesis`, `font-variant`, `gap`, `grid`, `grid-area`, `grid-column`,
`grid-column-gap`, `grid-gap`, `grid-row`, `grid-row-gap`, `grid-template`,
`inset`, `inset-block`, `inset-inline`, `list-style`, `margin`,
`margin-block`, `margin-inline`, `mask`, `outline`, `overflow`,
`overscroll-behavior`, `padding`, `padding-block`, `padding-inline`,
`place-content`, `place-items`, `place-self`, `scroll-margin`,
`scroll-margin-block`, `scroll-margin-inline`, `scroll-padding`,
`scroll-padding-block`, `scroll-padding-inline`, `text-decoration`,
`text-wrap`, `transition`, `white-space`, `word-wrap`

<!-- end: shorthands -->

`PropertySupport` answers the same for a program, and `@supports` for a sheet:
whether a property is read, and with which values.
