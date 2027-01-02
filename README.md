# Anbu

A UI toolkit written in [Sable](https://github.com/Rikarin/Sable): text,
layout, styling, markup, reactive state and controls, needing neither a game
engine nor a GPU. It depends on nothing but the Sable toolchain.

ANBU wear a mask apiece and are faceless themselves. The toolkit is the
wearer; an application is the mask it puts on.

It comes from the C# UI framework of
[Vixen](https://github.com/Rikarin/Vixen), whose `Ui.Desktop` pulled Vulkan
and the whole renderer in. Here neither a window nor a GPU is needed. The
window host and the GPU back end are packages of
[SableLang/Platform](https://github.com/SableLang/Platform):
`platform-ui` draws a document with Metal, Vulkan or the CPU, and
`platform-ui-desktop` opens its window.

## Status

Every module below is ported or written, compiles, is tested and is
formatted; none is published yet (`publish: false` in `package.sb`).
`Anbu.Layout` passes Yoga's and Taffy's own fixtures
([#4](https://github.com/SableLang/Anbu/issues/4)), and the conformance
suites under `tools/conformance/` hold the CSS parser, the text and the
chart scales to theirs. What a module still lacks is an
[open issue](https://github.com/SableLang/Anbu/issues), whose title begins
with the type or the module it is about.

## A first program

This writes a line of text and a button to `hello.png`. It is
[`examples/hello`](examples/hello), which CI runs.

`package.sb`, with the commit of Anbu to build against in place of `<commit>`:

```sable ignore
import Sable.Build

let manifest = Package {
    name: "hello",
    version: "0.1.0",
    edition: 2027,
    targets: [
        .executable("hello", path: "src/main.sb"),
    ],
    dependencies: [
        .git("anbu", "https://github.com/SableLang/Anbu", rev: "<commit>"),
    ],
}
```

A checkout beside the program is `.path("anbu", "../Anbu")` instead.

`src/main.sb`:

```sable ignore
module Hello

import Anbu
import Anbu.Controls
import Anbu.Draw
import Anbu.Text
import Sable.Drawing
import Sable.IO

let sheet = """
root { padding: 24px; row-gap: 12px; flex-direction: column; align-items: flex-start;
    font-family: Helvetica, Arial, "Segoe UI", "Liberation Sans", "DejaVu Sans"; }
"""

// What the window shows, or here the picture.
fn build(_ document: Document) {
    let fonts = FontCollection()
    fonts.searchSystemFonts()
    document.fontCollection = fonts
    ControlTheme.install(in: document)
    document.load(sheet)
    document.root.append(TextBlock("Hello from Anbu"))
    document.root.append(Button(label: "Press me"))
}

fn main() throws -> Int {
    let document = Document(width: 320, height: 120)
    build(document)
    document.update()
    if document.root.child(at: 0).bounds.width == 0 {
        print("none of the sheet's font families is installed, so no text shows")
        return 1
    }

    var back = SoftwareBackEnd()
    back.fonts = document.drawnFonts
    back.images = document.images
    let image = back.render(document.drawing, width: 320, height: 120, background: .white)
    try File.writeBytes("hello.png", Png.encode(image))
    print("hello.png")
    return 0
}
```

`sable run` builds it and runs it.

### Fonts

A document has no fonts of its own. With none, every text is measured as
empty: the button is there, and its label is not. Give it one of these:

- `Document.fontCollection`, a `FontCollection`, finds the families that the
  stylesheets name. `searchSystemFonts()` adds the system's. A sheet has to
  name an installed family in `font-family`.
- `Document.fonts`, a `FontChain`, is the program's own fonts, loaded from
  files or bytes. They are used where no family is named.

### In a window

The same document is shown in a window by `platform-ui-desktop`:

```sable ignore
fn main() -> Int {
    var options = UiApplicationOptions()
    options.title = "Hello"
    options.size = Int2(320, 120)
    options.content = { document in build(document) }
    return DesktopUiApplication.run(options)
}
```

Its example is
[`examples/ui-window`](https://github.com/SableLang/Platform/tree/master/examples/ui-window),
whose `package.sb` has the dependencies to list and whose `main.sb` the
imports.

### In markup

A view can be written in an `.axml` file instead of in code. The package lists
the files, an enum with `@markupCode` has them compiled, and
`ControlTypes.registry()` knows the controls. [Markup](docs/04-markup.md)
has the syntax and the three lines, and
[`examples/markup-code`](examples/markup-code) is a whole program.

### In code

A small view needs no file of its own. The functions of `Anbu.Views` make an
element each, in the closure they are called in, and follow the signals they
are given:

```sable ignore
let count = Signal(0)
let view = mount(in: document.root) {
    text("\(count.value) pressed")
    button("Add", .Primary) { count.value += 1 }
}
```

[Views in code](docs/09-views.md) has the rest, and
[`examples/views`](examples/views) is a whole program.

## The pages

- [Guidelines for applications](docs/10-guidelines.md): how to use the toolkit
  well: which way to write a view, state, looks, tests
- [Stylesheets](docs/03-styles.md): what is read, and what differs from a
  browser
- [Markup](docs/04-markup.md): each construct with an example
- [Views in code](docs/09-views.md): the functions, and when to use markup
- [The controls](docs/05-controls.md): their tags and properties
- [Charts](docs/06-charts.md): the kinds of series
- [Utility classes](docs/08-utilities.md): `p-4`, `hover:bg-blue-500`, `@theme`
  and `@apply`, and what differs from Tailwind
- [Reading files](docs/07-reading.md): how a reader tells of damage, and what limits it has
- [Architecture](docs/01-architecture.md), and
  [how a type declares a property](docs/02-properties.md)

What has no page yet is told in the comment of its module's index file, such
as [`Anbu.Testing`](src/Testing/Testing.sb) and
[`Anbu.HotReload`](src/HotReload/HotReload.sb).

## The modules

The core is the toolkit; an extension is built on it and no core module
imports one (the compiler reports S3239 if one does).

| Module | Tier | What it is | Ported from |
|---|---|---|---|
| `Anbu` | core | the element tree, properties, the passes, focus, event routing | `Vixen.Ui` (53.8k lines) |
| `Anbu.Reactive` | core | signals, computed values, effects | `Vixen.Ui.Reactive` (2.7k) |
| `Anbu.Input` | core | the input event types, as data; no devices | out of `Vixen.Input` |
| `Anbu.Layout` | core | the flexbox, block, inline, grid, float and table passes, as Yoga and Taffy compute them | `Vixen.Ui.Layout` (24.5k) |
| `Anbu.Text` | core | itemization, shaping, line breaking, measured lines | `Vixen.Ui.Text` (15.0k) |
| `Anbu.Styling` | core | ACSS stylesheets, selectors, the cascade | `Vixen.Ui.Styling` (18.4k) |
| `Anbu.Styling.Utilities` | core | the generated utility families | `Vixen.Ui.Styling.Utilities` (11.1k) |
| `Anbu.Markup.Core` | core | AXML documents, bindings, events and `@code` compiled with the program, built into any target (`MarkupTarget`): what a web page's markup needs without Anbu's element tree | `Vixen.Ui.Markup` (+ generators, 26.1k) |
| `Anbu.Markup` | core | Anbu's element tree as a target of markup: the element-type registry, components, and the source generator that compiles a document's `@code` with the program | |
| `Anbu.Draw` | core | the draw list, and a software back end over `Sable.Drawing` | new in this port |
| `Anbu.Controls` | core | buttons, text boxes, selects, menus, dialogs, scroll views, virtualized rows and tiles | `Vixen.Ui.Controls` (49.9k) |
| `Anbu.Views` | core | views written in code: a function for each element, conditions and lists that follow signals, binding both ways, utility classes | new in this port, after SwiftUI's way of writing a view |
| `Anbu.Controls.Advanced` | extension | data grid, property grid, docking, tree, code editor, diff and merge editors, rich text editor, Markdown view, key bindings' view, problems view, command palette, terminal | `Vixen.Ui.Controls.Advanced` (35.1k) |
| `Anbu.Symbols` | extension | a library of about 7,200 icons by name, with search: Material Design Icons, by Pictogrammers ([license](src/Symbols/MaterialDesignIcons.LICENSE), the [Apache License 2.0](src/Symbols/Apache-2.0.LICENSE) but for icons under licenses of their own, which it does not name; `SymbolLibrary.license` is both, for an application to show) | new in this port, after SF Symbols |
| `Anbu.Terminal` | extension | a terminal's screen with no element: the VT/xterm parser, the cells, the scrollback, the bytes keys and the mouse make | new in this port |
| `Anbu.Testing` | extension | mounting, querying by selector, role, label or placeholder, raising input, image comparison, a trace of a failed test | `Vixen.Ui.Testing` (4.9k) |
| `Anbu.HotReload` | extension | watching and reapplying markup, stylesheets and code | `Vixen.Ui.HotReload` (1.2k) |
| `Anbu.Previews` | extension | a component's `@preview`s drawn headless to PNGs, and drawn again on each save (`anbu preview`), or shown live in an editor (`PreviewLink`, `PreviewView`), and a running program's window inspected (`WindowInspector`) | new in this port, after SwiftUI's `#Preview` |
| `Anbu.Charts` | extension | charts built for live data: the typed option tree, live series handles, layout, markup | new in this port, after ECharts and Highcharts |
| `Anbu.Charts.Geo` | extension | maps: GeoJSON and TopoJSON, projections, a geographic coordinate system with roam and drill-down, choropleth, map points, bubbles, lines and flows | new in this port, after ECharts and Highcharts Maps |
| `Anbu.CommandLine` | extension | the `anbu` command's subcommands: `check` and `fmt` of `.axml` and `.acss` files, and `lsp`, their language service | new in this port |

Two things replace a dependency Vixen had rather than being ported:

- **The ACSS parser** replaces ExCSS 4.3.2, by hand, over `Sable.Syntax`'s
  trees. It targets the **current level of each CSS module** (the CSS
  Snapshot 2026) rather than what ExCSS supported — so nesting, `@scope`,
  container queries, `@property` and modern color are in scope, and of
  Selectors 4 what [Stylesheets](docs/03-styles.md) lists. It is to be right where Vixen worked around ExCSS:
  `@layer`, system color keywords kept as written, and relative selectors
  in `:has()`. There is no CSS Syntax Level 4; Level 3 is the current level
  for tokenizing and parsing.
- **Text shaping** uses `Sable.Drawing`'s OpenType shaper, written in Sable,
  in place of HarfBuzzSharp.

The file extensions are `.axml` for markup and `.acss` for stylesheets.

## Building

The toolchain version is pinned in `sable-toolchain`.

```bash
sable check --deny-warnings
```

```bash
sable test --affected origin/master
```

```bash
sable test --doc --affected origin/master
```

```bash
sable fmt --check
```

`--affected origin/master` runs what a change since master can reach.
[CONTRIBUTING.md](CONTRIBUTING.md) has the rest.

## The `anbu` command

Anbu's package has a binary beside the library, `anbu`: the tooling for
markup and sheets, kept out of `sable`, which does not know Anbu. Each
subcommand is a thin wrapper over the library (`Anbu.CommandLine`): the
checks and the layout are the ones the library, the generator and hot reload
use.

To install it from a checkout, in `~/.sable/bin` beside `sable`:

```bash
sable install --path .
```

It is built with the release profile. Run it again to update it, and
`sable uninstall anbu` takes it out. Once Anbu is published it is
`sable install anbu`, from the registry. From a checkout, `sable run --bin
anbu -- <command>` runs it without installing. `anbu --version` says which
version it is, and `anbu help <command>` what a command takes.

```bash
anbu check [--json] [paths...]
```

checks `.axml` and `.acss` files, those named and those under the folders named
(`ui/` for none), as a running program does: each document bound against the
toolkit's controls and the components among the files, each sheet and each
`<style>` loaded by a document that checks its sheets. The files are checked
together, so a component in one folder is known in another, and a file named
alone is checked with the components of those given and no others. It says each
mistake as `file:line:column: M301: message` (a sheet's own refusals as
`file:line:column: error: message`, a warning with `warning:`; columns count
UTF-16 units from 1) and ends with 1 when there is an error. With `--json` each
is a line of JSON instead, with `path`, `line`, `column`, `end`, `code`,
`severity` and `message`, for an editor or a CI's annotations. What only the
program knows is taken on trust: the types its `@param`s name, and the `@code`
and expressions it compiles, which `sable check` checks (`CheckCommand` says
exactly what). The events, directives, element types and icons it registers are
read from its Sable, where they are registered by a name written there, and
`@theme` and `@apply` as the utilities read them. Where all of the program's
Sable was read, and it imports no package's modules but Sable's, Anbu's and
Platform's, a `var()` with no fallback of a custom property that no sheet, no
theme and no string of the program names is a warning, as is a custom property
given for the dark or the light look alone. There too it says a handler
(`on:click="@save"`) that neither the document nor the program has, as an error;
and as warnings an attribute that is no property of a control, a class that no
sheet has a rule for and that is no utility, and a rule for a class, an id or a
tag that nothing gives. Classes the program's code makes in a way that cannot be
read are listed in `@markupCode(classes: ["kind-*"])`, and `["*"]` turns the
last two off.

```bash
anbu fmt [--check] [paths...]
anbu fmt --stdin-path card.acss - < card.acss
```

lays out `.axml` and `.acss` files as `sable fmt` lays out `.sb`, under the
current folder unless paths are given (hidden folders and `target/` are
skipped). With `--check` it changes nothing, lists the files it would change
and ends with 1 when there is one. With `-` it lays out the standard input to
the standard output, `--stdin-path` naming what it holds; where that has a
mistake in it, nothing is written there and the status is 1. A file with an error in it is left as it
is and its errors said. The layout is conservative — only white space
changes, and a file it would read back differently is refused — and its
rules are written in `AcssFormatter` (a declaration a line, blocks indented
four spaces, `name: value;`) and `AxmlFormatter` (markup indented by its
nesting, tags' spacing; text, expressions, `@code` and `<style>` bodies left
as written).

```bash
anbu lsp
```

is the language service for `.axml` and `.acss` (`LanguageServer`): a Language
Server Protocol server over the standard input and output, which any editor's
LSP client can run. Its diagnostics are `anbu check`'s, made as you type, of
the documents as the editor has them; it completes element names, attributes
(properties, `@param`s, `class`, `id`, events and what `bind:` ties) and the
values that are words, `@` names (`@param`s, `@inject`s, the `@code`'s members,
what a loop binds), classes in `class="…"`, and in sheets and `<style>` blocks
selectors, pseudo-classes, at-rules, property names, the keywords a property or
a shorthand takes and the custom properties of `var(...)`; it goes from a
component's tag to its document, from an attribute to its `@param`, from
`@name` to its declaration, from a class to the rules that select it, and in a
sheet from a component, a class or an id to the documents; it finds the
references to a component, a class, an id, a custom property or a `@param`, and
renames all but an id, or says why it does not (the name of a custom property
is changed in the strings of the program's Sable that write it whole too, and
nothing else in Sable is edited); of a custom property, in a sheet or a utility such as `bg-(--accent)`,
it finds where it is given a value and says each on hover, and it shows the
colors a sheet writes or names; it lists a file's symbols for an outline;
its hover says an attribute's type and an element's computed style; and it
formats a whole document as `anbu fmt` does. Components, classes, ids and
sheets are found under the workspace folder's `ui/`, read again when a file is
saved or changes, which it asks the editor to watch for.

To wire it into VS Code, until Anbu has an extension of its own, give the
two languages names and point a generic LSP client at it. With
[Generic LSP Client](https://github.com/llllvvuu/vscode-glspc)
(`llllvvuu.llllvvuu-glspc`), in the workspace's `.vscode/settings.json`:

```json
{
    "files.associations": { "*.axml": "axml", "*.acss": "acss" },
    "glspc.serverCommand": "anbu",
    "glspc.serverCommandArguments": ["lsp"],
    "glspc.languageId": "axml"
}
```

That client serves one language: `axml` above, which is where most of the
service is; set `glspc.languageId` to `acss` to have it for sheets instead.
(From a checkout, without installing, the command is `sable` with the
arguments `["run", "--bin", "anbu", "--", "lsp"]`.) In Neovim it is
`vim.lsp.start({ name = "anbu", cmd = { "anbu", "lsp" }, root_dir =
vim.fs.root(0, { "package.sb" }) })` from a `FileType axml,acss` autocommand,
with `vim.filetype.add({ extension = { axml = "axml", acss = "acss" } })`.

`anbu preview [--watch] [--out <dir>] [<Component>[/<Preview>]…]` draws
each component's `@preview`s to PNGs, and with `--watch` again on each save
(#639). The program's `PreviewBoard` gives each the fonts, sheets and
components the program has, and with `utilities: true` its utility classes
over the sheets' `@theme`, one added in a saved file as well. `--scheme dark`,
`--size 400x300` and `--text-scale 1.3`, each as often as wanted, draw every
preview in each setting they make together, to files such as
`Card-wide@dark-400x300-text1.3.png`. So do `--motion`, `--contrast`,
`--direction` and `--forced-colors`; `anbu preview --help` has their values.

An editor that shows the PNGs adds `--json`: each line of standard output that
starts with `{` is one drawing, with its file, its message, its problems
(file, line and column) and its elements, each with its box and the place in
the `.axml` that made it, so a press on the picture finds the markup and the
caret finds the element. Text it has not saved it gives over the channel
below, with everything else here.

An editor shows previews live instead (#656): it listens with
`PreviewLink.listen(name:)`, runs the program with the link's `request` in
`ANBU_PREVIEW` (`anbu preview --connect <name>` says the same), and places a
`PreviewView`, which draws what the program's component draws and sends it
the pointer, the wheel, the keys and the text. `PreviewClient.edited` gives a
file's text as it is typed, and `PreviewSession.show(in:)` another
setting: a size, a scheme, a text scale, a direction and the user's
preferences. The same session tells of the elements with their boxes
and markup (`followsTree`, `pick`, `outline`), of one element's styles with
the rules that won and lost (`styled`, `hold`, `attempt`), and of the layers
(`followsLayers`).

A running program's window is inspected the same way, in any build, and only
where its environment asks: with `ANBU_INSPECT` set to the name an editor
listens by, a program that calls

```sable
types.keepsOrigins = WindowInspector.isAsked
let inspector = WindowInspector.fromEnvironment(document, wake: { host.wake() })
// … and once a frame, after the document's passes:
inspector?.poll()
```

connects to it, and the editor opens its window with
`PreviewClient.inspect("main")`. Nothing listens in the program and no network
port is used.

Each message is a frame: the length of what follows in four bytes, the kind
in one, and its values. Both ends are of one version of Anbu, which the
program says first and the editor checks. A view is one preview or window an
editor has open, by the number the editor gave it. An editor says:

| Message | What it says |
|---|---|
| Open | show a preview, by `Component/Preview`, in a setting (its size, scheme, text scale, scale, motion, contrast, forced colors and direction) |
| Show | another setting for an open view, which keeps its state |
| Attach | look at a window of the program's, by name |
| Close | let a view go, and leave its document as it was |
| Pointer, Scroll, Key, Typed, Composed, Blurred | the input given a view; a window takes none |
| Entered | Tab came into the view from what is before it in the editor, or with Shift from what is after it |
| Hold, HoldOn | hold states such as `:hover` on the element at a point, or on one by its number |
| Text | a file's text as it is being edited, or none: it is as saved |
| Inspect | whether to tell a view's tree, and its layers |
| Pick | which element is at a point? |
| Outline | draw an outline round an element |
| Styles | tell an element's styles, and again as they change |
| Attempt | try a property on an element, or take it back |

and a program:

| Message | What it says |
|---|---|
| Hello | its version, its previews, its windows and the directory it runs in |
| FontFile, Font, Image | what a draw list names, once each, before it |
| FontGone, FontFileGone | a font, or a font's file, that is named no more |
| Drawn | a view's draw list, its size and the cursor to show |
| Scrolled | whether the view used a turn of the wheel |
| Tabbed | whether a Tab pressed in the view went past its last element, for the editor to go on |
| Windows | the windows there are now, by name |
| Ended | the window of a view is gone |
| Problems | what is wrong in the files: path, line, column, code and message |
| NeedsBuild | only a build shows the change, and why |
| Tree | the elements that changed, each with its boxes and markup, and those gone |
| Picked | the element at the point asked about |
| Styled | an element's properties, each with the rules that won and lost |
| Layers | the place and transform of each layer the draw list marks |

CI runs `anbu fmt --check src examples`, and `anbu check` on the `ui/` of
each example.

## What is waiting on Sable

Some of the port cannot be finished until the standard library catches up.
Each is an issue here, noting the workaround and where it is used, so it can
be taken out when the gap closes. See the `blocked: sable` label.

## License

Anbu is under the [Apache License 2.0](LICENSE). [NOTICE](NOTICE) names what
is in it from elsewhere, and under what terms: an application that ships Anbu
passes both on.
