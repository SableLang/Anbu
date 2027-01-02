# Architecture

## The seams

Anbu is the part of a UI framework that needs no device. Three seams keep it
that way, and each is a module here with the other side elsewhere:

| Seam | Here | The other side |
|---|---|---|
| drawing | `Anbu.Draw`: the draw list, and a software back end over `Sable.Drawing` | the GPU back end, `platform-ui` in [SableLang/Platform](https://github.com/SableLang/Platform) |
| input | `Anbu.Input`: the event types, as data | the devices that raise them, in SableLang/Platform |
| windowing | `Surface`, a document's place on a window; `WindowRequest`, and `PopupRequest` for one that is a popup (a menu, a list, a calendar past its window's edge: #4117); and the `Window` and `WindowHost` protocols a host conforms to (#199). Nothing here opens a window | the window host, `platform-ui` in SableLang/Platform, and `platform-ui-desktop` for the desktop |

A dependency may point from SableLang/Platform, or from an engine such as
[SableLang/Engine](https://github.com/SableLang/Engine), at Anbu. None
points the other way, and no file here names Vixen outside a comment saying
what it was ported from.

## The passes

An element tree is taken through three passes, in order. A test runs them one
at a time (`Anbu.Testing`'s `TestPass`) rather than waiting for a frame.

1. **Style** — `Anbu.Styling` matches selectors against the tree and settles
   the cascade, so every element has its properties. `Anbu.Styling.Utilities`
   supplies the generated families a stylesheet may use undeclared.
2. **Layout** — `Anbu.Layout` measures and arranges, as Yoga and Taffy do.
   Text asks `Anbu.Text` for the size of a paragraph at a width, which is
   where shaping and line breaking happen.
3. **Draw** — the tree records into `Anbu.Draw`'s list: paths, glyph runs,
   images, clips, layers and transforms, and nothing device-specific.
Input is no pass: `Anbu.Input`'s events are hit-tested against what was
arranged and routed to elements as they come, which may change state and so
start the passes again. A pointer event, once routed, is told to the
document's `GestureRecognizer` (`Document.gestures`), which raises
`TapEvent`, `LongPressEvent`, `DragEvent` and `TransformEvent` at the element
the press landed on. Time is the events' `timestamp` and what
`Document.advance(to:)` is told, which a host keeps on one clock; the
thresholds are the application's (`GestureSettings`). A control that raises a
`ClickEvent` is tapped as well, and markup's `click` hears the one and not the
other (`ControlTypes`). Text dragged from one element to another
(`Document.startDrag`) has the pointer until it is let go: what it is over
hears `DragOverEvent` and then `DropEvent`, as for a drag from outside the
window. As it leaves the window, the window host is asked to go on with it
(`WindowHost.startDrag`), so that another program can take its text and files. A trackpad's pinch, which its platform says as a whole, is a host's
`TransformEvent` to dispatch; two fingers on a screen are the recognizer's.

`Anbu.Reactive` sits under all of it: an element reads state through it, and a
change marks what read it as needing the passes again.

## The dependency graph

```
Anbu.Reactive   Anbu.Input   Anbu.Layout        (nothing of their own)
      |             |            |
      |        Anbu.Styling --> Anbu.Styling.Utilities
      |             |            |
      |        Anbu.Text    Anbu.Draw            (both on Sable.Drawing)
      |             |            |
      +------- Anbu (the element tree) <-- Anbu.Markup <-- Anbu.Markup.Core
                    |                                      (on Anbu.Reactive and Sable.Syntax)
              Anbu.Controls <-- Anbu.Views
                    |
              Anbu.Controls.Advanced   Anbu.Testing   Anbu.HotReload
                    ^                            \          /    Anbu.Charts <-- Anbu.Charts.Geo
              Anbu.Terminal                      Anbu.Previews
                                          (Anbu.Terminal on Anbu.Input alone)
              Anbu.Symbols                      (on Anbu.Controls)
              Anbu.CommandLine                  (on Anbu.Controls.Advanced, Anbu.Charts, Anbu.Previews and Anbu.Symbols)
```

`Anbu.Markup.Core` reads markup and names no element: the `.axml` parser and
its tree, and building one into whatever target it is given
(`MarkupTarget`), on `Anbu.Reactive` alone of Anbu. `Anbu.Markup` gives it the
element tree, and a program for the web a page's nodes with none of the rest.
`Anbu.Views` is the other way to write a view, in code: functions over the
controls and `Anbu.Reactive`, which share nothing with markup
([Views in code](09-views.md)).
All that is below `Anbu.Controls` here, and `Anbu.Symbols`, are extensions:
nothing in the core imports them.
`Anbu.Controls.Advanced` is an extension because its property grid needs
reflection and its docking layout needs YAML.
`Anbu.Terminal` is a terminal's screen with no element, on `Anbu.Input`
alone, so that a terminal user interface's tests can hold one; the
`TerminalView` of `Anbu.Controls.Advanced` shows it.
`Anbu.Symbols` is a library of icons on `Anbu.Controls`, embedded whole in a
program that names it, which is why only `Anbu.CommandLine` imports it here:
`anbu lsp` and `anbu check` know the icons a program includes, so a program that
runs those subcommands carries them.
`Anbu.Previews` draws a component's previews, on `Anbu.Testing`'s drawing
and `Anbu.HotReload`'s reloads.
`Anbu.Charts` is built on the controls, and `Anbu.Charts.Geo` on
`Anbu.Charts`; nothing in the core imports either, and only applications
import `Anbu.Charts.Geo`.
`Anbu.CommandLine` is the subcommands of the `anbu` command.

## The formats

- `.axml` — markup. Parsed into `Sable.Syntax`'s lossless trees, so a
  reparse is incremental and the editor can see the trivia. Read while the
  program runs, not generated into code: a `MarkupTemplate` binds a
  document's names against an `ElementTypes` registry once and builds it
  into elements as often as wanted, which is also what hot reload needs.
  Its `@code` and every `@…` expression of it are the exception:
  compiled with the program by Anbu's generators and never interpreted —
  a document listed in the package's `generatorInputs` by `@markupCode`, one
  written in the program by `@markup` on an empty enum — so a document
  with code or an expression that nothing was compiled for is an error
  (M323) that names it and says how, and a change to either needs the
  program built again (#436). The generated file is in the module of the
  declaration and has its imports, beside the ones it writes itself
  (`Anbu.Markup.Core`, `Anbu.Reactive`, and `Anbu.Markup` where a document
  is a component): a document's code names the types of `Anbu`,
  `Anbu.Controls` or `Sable.Time` once that file imports them, and needs
  no import of its own (#493).
  Either macro gives its enum the same functions, each empty where no
  document has anything for it: `markupCode()`,
  `markupComponents()`, `markupFiles()` and `markupPreviews()`, so a program
  that calls them builds whatever its documents hold. The two of
  `Anbu.Markup`'s types, `markupComponents()` and `markupPreviews()`, are
  there where the enum's file imports that module or a document is a
  component. On a `public enum` they are public too, as is `markupText`
  of an `@markup`, so a library's components are registered by the program
  that uses it; the classes of the code stay internal. An argument a macro
  does not take fails the build, and so does one that is no list of string
  literals, of which a build knows nothing.
  An expression of the markup (`@…` in content and attributes, the headers
  of `@if`, `@for` and `@switch`) — a name and a literal as much as any
  other — is Sable (#436): the same generator writes each one as a method
  of the document's class, a class for every document that has code or
  an expression, which names the code's members, the document's `@param`s
  (a page's are what the program put in the scope it builds the page in,
  typed), the items of the `@for`s around it, typed as their lists are,
  the `let:`s of a template, and the elements its `ref`s name (a `ref`
  also sets a `var` of the `@code` of its name, before `appeared` runs)
  (`MarkupCompiledExpression`). Each method gives a `MarkupOutcome`, text,
  a number and a truth as themselves, so that what markup shows is not
  boxed each time it is worked out. An `@for`'s list is kept as the
  program's own type (`MarkupItems`), and compared with the one before it
  in place: a keyed row whose new item is the same — `==` where its type is
  `Equatable`, the same object where it is a class — reads nothing again,
  and a run of them at either end of the list is not touched at all, their
  keys not worked out again unless the keys read a signal (#624). An
  `@switch` is one method that chooses the section by Sable's patterns,
  `when` guards included (Sable's own `where` is refused), and is found by its subject and its patterns, so
  that each over one subject chooses its own and a pattern changed since
  the build is M346. The build works each out as a value that follows the signals it reads, and works again
  one that reads the code's members after the code refreshes. What
  `on:`, `bind:` and `change:` name, a handler or a signal, is compiled
  the same way where it is a member of a typed value (#643):
  `on:click="@debug.stepOver"` calls the method and `bind:value=
  "@debug.entry"` binds the `Signal` of a `@param debug: Debugger`, of a
  member of the code, or of an `@for`'s item, so a page is given one store
  and reads, calls and binds it by one name. A closure the code holds is
  called by its name alone as well, `on:click="@act"`, one that takes a
  value with the event's. Any other name is a path into
  the scope, as a `ref`'s is. An expression written since the program was built, in a
  document whose code was, is M346, which says to build again: hot reload
  shows it, and reloads the rest.
  A compiled document is checked as it is compiled, where its file imports
  Anbu or a module of Anbu's elements (#637), or a module of another
  package's that may hand Anbu on (#4102): `sable check` and `sable
  build` fail at the `.axml` line with the code binding would give, rather
  than the program when it binds. A capitalized tag that is no component
  of the package, no element class and none `@markupCode(elements:
  ["Gauge"])` names is M301; a capitalized attribute that is no parameter
  or property of a known tag is M302, as is a `change:` of what is
  neither, and a `bind:` of what is none is M324; a child placed in a slot
  its parent has not is M403; an element that what it is in knows by its
  `id` (`IdentifiedElement`: a `DockingHost`'s `DockPanel`) is M348 with
  none, and M349 with that of another beside it. A component's tag without a
  parameter it needs is M334. A `ref` that is no name is M309, and one of a
  name that another beside it has M351, a warning; a `slot` that is an
  expression is M316, and one on what is not directly in an element M350; a
  `bind:` to a literal is M325, and what a `<template>` does not take M337.
  An attribute with a small letter that names no property is one a selector
  matches, and no mistake; but on an element that is not shown and only tells
  what it is in of itself (`DescribingElement`: a chart's `Series`) it is
  M303, a warning, which the program says as it binds and the build does not.
  Nor does the build say that an `on:` names no event (M335 on a component's
  tag), as the program may register events of its own.
  An `@…` an attribute is given whole is checked by the compiler against what it sets
  (`MarkupCheck`, in an `if false` that costs nothing): a property (M402)
  and a component's parameter (M415) take a value of their type, a
  subclass or an optional of it, and text or `any Any`, which binding
  converts and checks as the program runs (`MarkupUnchecked`); an `@for`
  over what is no sequence fails where its list is written. What an element
  is, is read from its class (#646): `@markupElement("Gauge", slots:
  ["header"])` names the tags that make one and the slots its `namedHost`
  has, `needsId: true` that it needs an `id`, `tag: "dial"` what a sheet
  names it by where that is not its name in small letters with a `-` between
  the words, and its properties are its
  statics named for them, `levelProperty`, an `ElementProperty<F32>`, and
  those of what it derives from. Anbu's classes say so, and a program's own may, which has them
  checked as Anbu's are; `elements:` is for a type registered under a name
  no class says, of which only the name is known, and for a name of
  Anbu's the program registers a type of its own under. A document that is not
  compiled — one hot reload reads — is bound as before, and binding says
  the same, in the same words.
  A document that says `@component Card` is compiled in by the same
  generator, its text and its code, and the program registers every one at
  once (`types.register(components: Views.markupComponents())`), each the
  element type its `@component` names: a component is found because it
  exists, and no program parses a component or names it to register it
  (#444). A document without `@component` is a page or a view, which the
  program builds or mounts. The generator compiles each in too, and each
  `.acss` among the inputs, by its path (`Views.markupFiles()`,
  `MarkupCompiledFiles`, #628), and `HotReloadHost.mount` and
  `loadStyleSheet` take one as they take a path and a text: a release build
  reads no file of its own, and the same program run with a
  `HotReloadWatcher` over its `ui/` takes a save of each. `@component` is the first of a document's
  headers, and one anywhere else is an error (M203). A component's name is
  capitalized, as a type's is (M327), is declared by one document of a package, and is not one a
  control has (M332); components use one another, and themselves, in any
  order. `HotReloadHost.register(components:)` registers the same list,
  and reloads a component's file when it changes.
  A component's parameters are of any Sable type (`@param model: Quest`,
  `Quest[]`, an enum, `(Int) -> Void`), optional with a `?`, with a
  default after `=` (#446). As in Sable, the `?` of `(Int) -> String?` is of
  what the function gives, and `((Int) -> String)?` is an optional function.
  A parameter a class is written for is not named by a keyword of Sable's. The generator writes each as a typed member of
  the component's code and lists the types the component names with it
  (`MarkupParameterType`), so the markup, read while the program runs,
  finds the program's types by the names it writes, and a reload does too.
  A parameter the tag does not give holds its default, else none if it is
  optional, else its type's zero (`""`, `0`, `false`, an empty list), and
  is required where its type has none (M334: the element is not made).
  Text converts only to a type the registry converts it to, or to an enum
  that derives `CaseIterable`, by a case's name in small letters with a
  hyphen between its words, as ACSS writes a keyword (M333 otherwise), and a
  value of another type is reported where it is given (M415).
  A component's previews are declared beside its parameters too (#639),
  SwiftUI's `#Preview`: `@preview "Wide" (width: 240, scheme: .Dark) {
  quest: Quest("The old map"), mode: .Wide }`, a name, what it is drawn in
  where it says, and a value for the parameters it gives, one `name:
  value` a line or apart by commas. Binding and hot reload pass over one;
  the generator compiles each value as a `let` of its parameter's type into
  `markupPreviews()` (`MarkupPreview`), so a value of the wrong type fails
  `sable check` at its `.axml` line, and so does a name that is no
  parameter of the component, or a preview in a document that is no
  component. `markupPreviews()` is `#if DEBUG … #else return [] #endif`: a
  release build compiles no value, closure or name of a preview, and the
  component's text compiled in has each preview blanked out to its line
  breaks.
  `Anbu.Previews` draws them: `PreviewBoard` makes each a document of its
  size and color scheme, set up as the program sets up its own (its fonts,
  its theme, its sheets), registers the program's components in it and
  mounts the component's tag with the preview's values, draws it as a test
  does (`TestDocument.capture`), and, watching, draws again what a save of
  the component or a sheet reaches, through each preview's
  `HotReloadHost`, in place. A change only a build gives (the package's
  code, a `@code`, an expression, a preview's own values) is said, and
  `anbu preview --watch` (#641, `PreviewCommand`) builds and runs the program again: a preview's values are the program's Sable, so the
  program draws its previews itself, handed the request
  (`PreviewRequest`, `ANBU_PREVIEW`) before it does anything else. A
  preview checked as a golden image (`PreviewDrawing.verify`) is a visual
  test.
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
  never building it again: `VirtualizingPanel`'s rows and
  `VirtualizingGrid`'s tiles, the options of `ComboBox`, `Select` and
  `MultiSelect` for their `items` and `MultiSelect`'s chips, `TreeView`'s
  rows, and `DataGrid`'s cells: by the `item` of the `<DataGridColumn>` it
  is written in, which stays as the heading is translated, by column
  heading, for a column added in code, or by
  `DataGridColumn.template` (#465). One spelling across them, recorded in
  `TemplateHost`: the slot of what a control makes per item is `item`
  (another part has its own name: `chip`; a grid's column, its heading);
  in the context, `item` is the item itself and `index` its index in the
  control's items, a control holding only a count giving `index` alone;
  a fact about the item is named as the item's property is (`text`,
  `depth`, `isExpanded`, `isSelected`, `label`). A `let:` name is of any
  type, so a field of the item is read after a cast
  (`@((item as! TreeNode).text)`), and what most templates need is given
  beside the item to spare them it. A control written in Sable keeps its code
  way (`makeRow`/`bindRow`, `TreeView.rowBound`) for a program with no
  markup. The controls that take their items as children (`Tabs`,
  `Menu`, `MenuBar`, `Breadcrumb`, `KeyValueList`, `RadioGroup`,
  `Toolbar`, `DockingHost`) take no template: markup writes their items with a keyed
  `@for`, which is a template per item already. Each instance is a build of its own, ending
  with what made it, its components' code with it. A template nothing
  takes is M338, a second one for a slot M355, a `let:` its context does
  not give M340, and one whose
  name no expression can read M352; at the top of a
  document, a template is the build's, by name, for a program to give a
  control.
  A component reads a value provided above it with `@inject theme: Theme`
  (SwiftUI's `@Environment`, Angular's `inject()`), written as a `@param`
  is and typed the same way: the markup reads `@theme`, and the generator
  writes a read-only member of its type for its code (#442). The key is
  the **type**, not a key object: markup names types and nothing else, so
  a document can say what it reads without the program declaring an object
  for it to import, and the reader and the provider match by what both
  already say. Underneath it is `Resource` — the one ambient mechanism,
  Vixen's `Ambient`, which the undo manager was already found by — whose
  type's own resource (`Resource<Theme>(of: Theme.self)`) markup reads; a
  program that wants two values of one type side by side declares named
  resources, which markup does not see. A value is provided by the program
  on an element (`provide(_:on:)`, the document's root for everything), by
  markup on an element (`provide:Theme="@theme"`, a binding when it reads
  a signal), or by a component's code on the component
  (`link.provide(theme)`); the document itself provides its `theme` and
  its `undoManager` past its root, so `findUndoManager()` is one lookup of
  `UndoManager`'s resource. The nearest provider up the tree wins, the
  element itself first. **A missing value is a declared default, none**,
  not an error: a component is built — its markup bound to values, its
  code's computed values read — before the program or its parent places it
  under anything, so every injected value is missing for a moment, and an
  error or a trap would fire on every component built off the tree. So an
  injected value is always optional (`T?` in the code, written without the
  `?`, M343), shows as nothing in the markup, and is followed until a
  provider appears.
  An injected value follows its provider (`Resource.follow`): the reader is
  told when a value is provided or withdrawn above it, or it moves, and
  its signal changes, so its bindings run again; a value that changes
  inside is a model of signals. **Where a node reads from is where it is**:
  content put in a component's slot reads from the slot, inside the
  component; a node moved reads from its new place; an instance of a
  `<template>` (#448) reads from where it is made — inside the component
  or control that made it, not where the template was written — as slotted
  content does. The one exception is an overlay
  shown over everything from the document's root: it reads from what it is
  shown at, or the element it was written in (`Element.ambientParent`), so
  a popup's menu reads what its button's panel provides, not the root's;
  a control's own popup, in no tree until it opens (a combo box's list, a
  select's, a date picker's), has the control as its ambient parent from
  the start, so the options a template makes for it read what is provided
  above the control, open or not.
  A behavior any element can be given is a **directive**, `use:name` or
  `use:name="@expr"` (#449): Svelte's actions, Angular's attribute
  directives. A target holds them by name (`MarkupTarget.directive(named:)`;
  `ElementTypes.register(directive:)`, `MarkupTree`'s the same), and a
  directive (`MarkupDirective`) is the shape of a Svelte action, not of an
  Angular class: set up with its element and its argument, it returns what
  to do when the argument changes and when it ends (`MarkupAction`'s
  `update` and `destroy`). Its argument is of one type: literal text is
  converted to it when the document is bound, as a property's is (an
  attribute with no value is `"true"`), and an expression is evaluated when
  it is set up and again when what it reads changes, a `ref` of the
  document being the element it names. It is set up once the document is
  built — with `@code`'s `onAppear`, so an argument can be a `ref` written
  after it — or at once on an element built after that, and ends with the
  build, or with the `@if`, `@switch` or `@for` piece its element is in,
  held by the build's lifetime as a component's build is (#440), so an
  element with no directive costs nothing. Several on one element are set
  up in the order written, and an element's after those inside it. A row
  of an `@rows` sets its directives up once, when it is first given an
  item, and updates them as it is given others. A directive is code, so it
  is registered from Sable, not declared in markup. Anbu's elements start
  with `autofocus` (`Element.whenAttached`), and the controls add `help`
  (a `Tooltip`) and `context-menu` (a `ContextMenu`), which were
  attributes of their own the binder knew; an unknown directive is M344,
  literal text that is not of its type M345, and a value that is not M418
  when built.
  Work a view starts is a **resource** of its `@code` (#441): Angular's
  `resource()`, SwiftUI's `.task(id:)`. A function of the code that takes
  an `AsyncLoad` last is one, not a handler: `fn total(_ load:
  AsyncLoad<Int>)` runs once, and `fn users(_ query: String, _ load:
  AsyncLoad<String[]>)` is asked for the member its first parameter is
  named after (`self.query`; a `var`, a `@param` or an `@inject`), and runs
  again when that changes — read after each refresh and as the signals it
  reads change, and compared with the last, so a refresh that left it as
  it was starts nothing: by `BoxedValue.same`, and a struct that is
  neither `Equatable` nor `Debug` field by field; one that holds a closure,
  or a union that is not `Equatable`, is never the same, and wants a `==`.
  `reloadUsers()`, a function the class gets for each resource and a
  handler too, runs it again for the same request
  (`AsyncComputed.reload()`): a "Try again". It hands its work off (a `Task`) and
  answers through the load, from any thread; one that throws fails the
  run. Underneath it is `AsyncComputed`, Anbu.Reactive's asynchronous
  derivation, on the build's scheduler (`MarkupCodeLink.resource`): a new
  request cancels the run in flight and reads only the run it holds, so a
  stale answer is dropped whether or not its work stopped; an answer
  crosses as Sendable data and is applied on the owning thread as a flush
  begins (`PostBox`, `EffectScheduler.onPosted`), so the bindings that
  read it run in that flush; and when the view goes (`onDisappear`) the
  run in flight is canceled and nothing it answers is applied. A reload
  into the same scope keeps the code's instance, and with it the run.
  The markup reads a resource's state, an `AsyncValue`, by the members
  Sable reads it by — `@if (users.isLoading)`, `@for (var user in
  users.value)`, `@if (users.isFailure) { @users.failure }`, `hasValue`,
  and `status` as a case's name for an `@switch` — one spelling for the
  code and the markup (`MarkupMembers`); a value not there yet is no text
  and no rows. The program gives a scope one the same way, as a signal
  (`scope.set("users", signal: users)`). A task with nothing to show is a
  resource whose value nothing reads: there is no second spelling. Code
  with no resource pays nothing for them. A deferred block (Angular's
  `@defer`) is not here, by decision: an `@if` of a resource's state
  builds its content when the value comes, and building on idle needs an
  idle the core, which has no clock, does not have.
  **Entering and leaving** (#443) are the stylesheet's, not the markup's,
  as Anbu is CSS-driven: what an `@if`, `@switch` or `@for` builds — a
  component appearing included — enters from what its `@starting-style`
  rules say (CSS Transitions 2, CSS's own spelling, cascaded only for an
  element styled for the first time), and what it takes out is let leave
  (`MarkupTarget.leave`): an element is kept where it is with the state
  `:leaving` (`Element.leave()`), so its `:leaving` rules start ordinary
  transitions and animations, and goes once nothing of it or in it is
  moving (`Animator.isMoving`) — in the same style pass where nothing
  started, so no frame shows it; one playing for ever is not waited for.
  CSS has no leave at all, removal being no change of style, so the
  state is Anbu's, as `:open` is; a markup syntax (Angular's
  `animate.enter`/`animate.leave`, SwiftUI's `.transition`) or an enter
  class added for a frame would have been a second spelling of what
  `@starting-style` says. A sheet with no `:leaving` rule costs nothing:
  the element goes at once, as before. While it leaves it is inert: the
  focus moves off it as on a removal, and no hit test, tab order, event
  or accessible tree finds it. Its bindings end and its components' code
  goes (`disappeared`, a `use:` directive's end, a resource's cancel) as
  the leave starts, not as it goes. A choice that flips back while a node
  leaves builds anew, the new node entering beside the one leaving,
  rather than bringing it back: its bindings are gone. Less motion
  (`MediaContext.motion`, which sets `Animator.reduceMotion`) enters and
  leaves at once. An element shown again after `display: none` is styled
  for the first time too, as CSS Transitions 2 says, and enters from its
  `@starting-style` or from nothing; `transition-behavior:
  allow-discrete` on `display` keeps one going to `none` shown until its
  transition ends, and one turned back mid-way comes back from where it
  got. A kept row of a keyed `@for` that moved — or that what came or went
  before it pushed along — glides from where it was (FLIP, #439's rows):
  the `@for` notes where each row it keeps is shown before it changes
  anything (`MarkupTarget.glide`, `Element.glide()`), the arrange pass
  says where each went, and one that moved is given the state `:moving`,
  whose `transition` of `translate` takes it from there to its place
  (`Animator.glide`) — a `translate` layout never reads, so nothing else
  moves with it, while hit tests follow it. One moved again mid-way starts
  from where it has got. The opt-in is a state, as `:leaving` is, rather
  than Svelte's `animate:flip` in the markup or Vue's `-move` class added
  for a frame: the sheet says which rows glide and for how long, and a
  sheet with no `:moving` rule pays nothing, not even the noting. A row
  still in the flow while it leaves pushes nothing until it goes, so the
  rest glide as it leaves only where its `:leaving` rule takes it out of
  the flow (`position: absolute`); what moves when it goes at last does
  not glide.
  **A component's `<style>`** (#447) is its type's styles
  (`ElementType.styles`, a `TypeStyles` as a control's look is), loaded by
  a document with the first element of the type it shows, once for the
  type and with or without hot reload, at the `Author` origin after the
  controls' looks and before the document's own sheets. Its rules style
  what the component's own document built and nothing else: not the page,
  not another component, not what the page wrote into its slots. The
  mechanism is a number per component type with a `<style>` or a part
  (`TypeStyles.newComponentScope()`): its builds mark what they make with
  it (`MarkupTarget.mark`, `Element.componentScope`), a `<template>` the
  page passes in marked as the page's, and its sheet is compiled with a
  test of that mark added to each selector's subject
  (`SimpleSelectorKind.Component`, `SelectorCompiler.componentScope`).
  That is Angular's emulated encapsulation, with two differences: the test
  is written nowhere, so it counts nothing and a rule's specificity is
  what was written, where Angular's attribute adds one; and it is on the
  subject alone, as Vue's is, so `.dark .title` in a component still sees
  the page's `.dark` above it. A cascade scope at the component element
  (`@scope`, which `Anbu.Styling` has) was the other way, and was not
  taken: `@scope`'s proximity outranks order, so a scoped rule would beat
  a page's rule it ties with on specificity, and every rule would pay a
  climb to its root; the mark is one compare on the rules that have it,
  and a document with no component's `<style>` marks nothing and loads
  nothing. Crossing the boundary is CSS's: `:host` and `:host(.wide)`
  style the component's element (`:scope`, which in the page's sheets is
  the root where no `@scope` is around it, matches nothing there, so that
  it does not reach the page's root by accident), `::slotted(label)` what
  its slots hold of the page, and `::part(title)` an element its document wrote with
  `part="title"`, from the page's sheets or another component's
  (`Combinator.Part`): the element is reached from the nearest element
  above it that hosts the component that built it. Parts are elements, as
  a control's parts are (`Dialog.titlePart`, a `dialog-title` the theme
  selects by tag); what is new is the way across a boundary only a
  component's own rules have, since a page's sheet reaches into a
  component as it always did. `<style global>` opts out: its rules are
  loaded unscoped, as an application's sheet. A reload of the component's
  file swaps the type's styles in the document
  (`Document.replace(_:with:)`), its number kept, so the elements it keeps
  stay its own; a component given its first `<style>` or part by a reload
  marks what it builds from then on. `:host(x)` and `::slotted(x)` are
  indexed by what `x` names, as the element's own compound would be; a
  `::part()` is reached by an attribute, which names nothing the
  invalidator narrows by, so a class that changes before it restyles the
  whole subtree, as `.dense [data-x]` does.
- `.acss` — stylesheets. Tokenized and parsed by hand, with a selector
  parser on top; values are parsed per property. The target is the current
  level of each CSS module (the CSS Snapshot 2026):

  | Module | Level | Maturity | What it brings |
  |---|---|---|---|
  | css-syntax | 3 | CRD | tokenizing and parsing. **There is no Level 4.** |
  | selectors | 4 | WD | `:is()`, `:where()`, `:has()`, `nth-child(… of …)`; Level 5 (FPWD) tracked |
  | css-cascade | 5 | CR | `@layer`; Level 6 (WD) for `@scope` and the scoped cascade |
  | css-nesting | 1 | WD | nested rules and `&` |
  | css-scoping | 1 | FPWD | `:host`, `:host()` and `::slotted()` in a component's `<style>` |
  | css-shadow-parts | 1 | WD | `::part()` into a component |
  | css-contain | 3 | WD | container queries, `@container` |
  | css-conditional | 4 | CRD | `@supports`; Level 5 (WD) tracked |
  | mediaqueries | 4 | CRD | range syntax; Level 5 (WD) tracked |
  | css-values | 4 | WD | `calc()`, `min()`, `max()`, `clamp()`, `abs()`, `round()`, `mod()`, `rem()` (of a percentage and a length too, in sizes, positions and translations), `sign()`, `sin()`, `cos()`, `tan()`, `asin()`, `acos()`, `atan()`, `atan2()`, `pow()`, `sqrt()`, `hypot()` (not of a percentage and a length together), `log()`, `exp()`; Level 5 (WD) tracked |
  | css-color | 4 | CRD | `rgb()`, `hsl()`, `hwb()`, `lab()`, `lch()`, `oklab()`, `oklch()`, `color()`; Level 5 (WD) for `color-mix()` and `light-dark()`; relative colors are not read yet |
  | css-color-adjust | 1 | CR | `color-scheme` |
  | css-properties-values-api | 1 | WD | `@property` |
  | css-transitions | 2 | WD | `@starting-style`, after `display: none` too; `allow-discrete` on `display` |
  | css-animations | 1 | WD | `@keyframes`, `animation-*` |
  | css-easing | 1 | CRD | `cubic-bezier()`, `steps()` and the keywords; Level 2 (FPWD) for `linear()`; `spring()` is Anbu's own |
  | css-transforms | 1 | CR | `transform`; Level 2 (WD) for the 3D functions, drawn flat, without `matrix3d()`, `perspective()` and a turn about a slanted axis |
  | css-lists | 3 | WD | `list-style-*`, `::marker` and the counters; the image of a marker is a `url()`, not a gradient |
  | css-counter-styles | 3 | CR | `@counter-style`, without an image for a symbol |

  A declaration of a value its property surely does not take
  (`PropertySupport.refuses`) is left out of the cascade, so a valid one
  before it stands. A sheet's mistakes are reported where that is asked for
  (#638), such a value, and a property nothing in Anbu reads, as a misspelled
  one is (`PropertySupport.knows`): by a build, by `anbu check`, and in a
  program whose document has `checksStyleSheets` set, which it has not by
  default. A sheet a program loads without it is said nothing of.
  `@markupCode` fails the build at the file and line of each `.acss` among
  the inputs, and each `<style>` of a document bound against Anbu's
  elements, that has one (`@markup` too, for its own), from a table of what a `Document` reads
  (`generators/AcssPropertyTable.sb`, kept equal to it by a test), and
  warns of a selector naming a component no document declares, or a class
  or an id none gives where the program says which classes its code sets
  (`@markupCode(classes: […])`, `SelectorVocabulary`). A property that a
  control of the program's own reads is listed beside them
  (`@markupCode(properties: ["needle-width", "gauge-*"])`, an entry ending
  in `*` a prefix): it is known, and its value is not judged; a document is
  told of it by `document.support.declare`. The build reads a sheet's
  selectors, at-rules and keyframe places too, and leaves what is in an
  at-rule's prelude, a value with a function, and what utilities are written
  with to the loader (`generators/MarkupSheets.sb` lists it). At run time a
  document with `checksStyleSheets` — a hot reload host's — reports the
  same in `styles.diagnostics`, and the values only a reader can judge, and a hot reload keeps the last version of
  a sheet a save gave a mistake.

Both are data, which is why hot reload of them needs no hot reload of code.
