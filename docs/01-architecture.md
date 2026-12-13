# Architecture

## The seams

Anbu is the part of a UI framework that needs no device. Three seams keep it
that way, and each is a module here with the other side elsewhere:

| Seam | Here | The other side |
|---|---|---|
| drawing | `Anbu.Draw`: the draw list, and a software back end over `Sable.Drawing` | the GPU back end, in vixen-engine |
| input | `Anbu.Input`: the event types, as data | the devices that raise them, in vixen-platform |
| windowing | `Surface`, a document's place on a window; `WindowRequest`; and the `Window` and `WindowHost` protocols a host conforms to (#199). Nothing here opens a window | the window host, in vixen-platform |

A dependency may point from vixen-engine or vixen-platform at Anbu. None
points the other way, and no file here names Vixen outside a comment saying
what it was ported from.

## The passes

An element tree is taken through four passes, in order. A test runs them one
at a time (`Anbu.Testing`'s `TestPass`) rather than waiting for a frame.

1. **Style** — `Anbu.Styling` matches selectors against the tree and settles
   the cascade, so every element has its properties. `Anbu.Styling.Utilities`
   supplies the generated families a stylesheet may use undeclared.
2. **Layout** — `Anbu.Layout` measures and arranges, as Yoga and Taffy do.
   Text asks `Anbu.Text` for the size of a paragraph at a width, which is
   where shaping and line breaking happen.
3. **Draw** — the tree records into `Anbu.Draw`'s list: paths, glyph runs,
   images, clips, layers and transforms, and nothing device-specific.
4. **Input** — `Anbu.Input`'s events are hit-tested against what was
   arranged and routed to elements, which may change state and so start the
   next pass.

`Anbu.Reactive` sits under all four: an element reads state through it, and a
change marks what read it as needing the passes again.

## The dependency graph

```
Anbu.Reactive   Anbu.Input   Anbu.Layout        (nothing of their own)
      |             |            |
      |        Anbu.Styling --> Anbu.Styling.Utilities
      |             |            |
      |        Anbu.Text    Anbu.Draw            (both on Sable.Drawing)
      |             |            |
      +------- Anbu (the element tree) <-- Anbu.Markup (on Sable.Syntax)
                    |
              Anbu.Controls
                    |
              Anbu.Controls.Advanced   Anbu.Testing   Anbu.HotReload
                                                       Anbu.Charts <-- Anbu.Charts.Geo
```

The bottom five are extensions: nothing in the core imports them.
`Anbu.Controls.Advanced` is an extension because its property grid needs
reflection and its docking layout needs YAML.
`Anbu.Charts` is built on the controls, and `Anbu.Charts.Geo` on
`Anbu.Charts`; nothing in the core imports either, and only applications
import `Anbu.Charts.Geo`.

## The formats

- `.axml` — markup. Parsed into `Sable.Syntax`'s lossless trees, so a
  reparse is incremental and the editor can see the trivia. Read while the
  program runs, not generated into code: a `MarkupTemplate` binds a
  document's names against an `ElementTypes` registry once and builds it
  into elements as often as wanted, which is also what hot reload needs.
  Its `@code` is the exception: compiled with the program by Anbu's
  generator (`@markupCode`, `generatorInputs`) and never interpreted, so a
  document whose code was not compiled is an error (M323), and a change to
  `@code` needs the program built again (#436).
  A document that says `@component Card` is compiled in by the same
  generator, its text and its code, and the program registers every one at
  once (`types.register(components: Views.markupComponents())`), each the
  element type its `@component` names: a component is found because it
  exists, and no program parses a component or names it to register it
  (#444). A document without `@component` is a page or a view, which the
  program builds or mounts. A component's name is capitalised, as a type's
  is (M327), is declared by one document of a package, and is not one a
  control has (M332); components use one another, and themselves, in any
  order. `HotReloadHost.register(components:)` registers the same list,
  and reloads a component's file when it changes.
  A component's parameters are of any Sable type (`@param model: Quest`,
  `Quest[>..]`, an enum, `(Int) -> Void`), optional with a `?`, with a
  default after `=` (#446). The generator writes each as a typed member of
  the component's code and lists the types the component names with it
  (`MarkupParameterType`), so the markup, read while the program runs,
  finds the program's types by the names it writes, and a reload does too.
  A parameter the tag does not give holds its default, else none if it is
  optional, else its type's zero (`""`, `0`, `false`, an empty list), and
  is required where its type has none (M334: the element is not made).
  Text converts only to a type the registry converts it to, or to an enum
  that derives `CaseIterable`, by a case's name (M333 otherwise), and a
  value of another type is reported where it is given (M415).
  A component's events are declared beside its parameters (`@event
  closed`, `@event picked: Quest`, what each gives typed as a parameter
  is) and raised from its code through a function of each one's name the
  generator writes (`picked(quest)`); the parent hears one with `on:` on
  the component's tag, as it hears a routed event (`on:picked="@choose"`,
  `once`, `stop` and `handled` applying), its handler given what the event
  gives (#445). An event is raised at the component alone
  (`MarkupComponentEvent`, `EventRouter.direct`) and does not bubble, as
  Angular's outputs do not: it is part of the component's interface, of a
  type its document declares, and an ancestor's `on:` of the same name
  would hear another component's event, of another type. A component that
  wants its own parent told raises an event of its own. An `on:` of an
  event the component does not declare is M335, a handler that does not
  take what it gives M405, and code that raises an event its document does
  not declare, or with what it does not give, M416 and M417 on the build.
  A `<template>` written directly inside an element is passed to it, not
  built there (#448): Angular's `ng-template`, Vue's scoped slot, XAML's
  `DataTemplate`. `<template slot="item" let:quest let:index>` is given to
  the element's slot `item`, and its content reads `quest` and `index` of
  each instance's context — `let:title="heading"` reads `heading` as
  `title` — and, after those, the scope it was written in, never the
  element's: the scoped slot's rule. A component makes the template it was
  given where its `<slot name="item" quest="@q" index="@i"/>` is, the
  slot's other attributes its context, following them, and in place of the
  slot's own content, which is the default; a context value that is one of
  the component's typed `@param`s, alone, is typed as it is. A control
  written in Sable takes one through `TemplateHost` and makes an instance
  per item (`MarkupSlotTemplate.make`), and a pooled one gives an instance
  its next item by writing its context (`MarkupTemplateInstance.set`),
  never building it again: `VirtualizingPanel`'s rows, `ComboBox`'s
  options for its `items`, and `DataGrid`'s cells, by column heading or
  `DataGridColumn.template`. Each instance is a build of its own, ending
  with what made it, its components' code with it. A template nothing
  takes is M338, a `let:` its context does not give M340; at the top of a
  document, a template is the build's, by name, for a program to give a
  control.
- `.acss` — stylesheets. Tokenized and parsed by hand, with a selector
  parser on top; values are parsed per property. The target is the current
  level of each CSS module (the CSS Snapshot 2026):

  | Module | Level | Maturity | What it brings |
  |---|---|---|---|
  | css-syntax | 3 | CRD | tokenizing and parsing. **There is no Level 4.** |
  | selectors | 4 | WD | `:is()`, `:where()`, `:has()`, `nth-child(… of …)`; Level 5 (FPWD) tracked |
  | css-cascade | 5 | CR | `@layer`; Level 6 (WD) for the scoped cascade |
  | css-nesting | 1 | WD | nested rules and `&` |
  | css-scoping | 1 | FPWD | `@scope` |
  | css-contain | 3 | WD | container queries, `@container` |
  | css-conditional | 4 | CR | `@supports`; Level 5 (WD) tracked |
  | mediaqueries | 4 | CRD | range syntax; Level 5 (WD) tracked |
  | css-values | 4 | WD | `calc()`, `min()`, `max()`, `clamp()`; Level 5 (WD) tracked |
  | css-color | 4 | CRD | `oklch()`, `lab()`; Level 5 (WD) for `color-mix()` and relative colours |
  | css-properties-values-api | 1 | WD | `@property` |

Both are data, which is why hot reload of them needs no hot reload of code.
