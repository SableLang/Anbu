# Anbu

A UI toolkit written in [Sable](https://github.com/Rikarin/Sable): text,
layout, styling, markup, reactive state and controls, needing neither a game
engine nor a GPU. It depends on nothing but the Sable toolchain.

ANBU wear a mask apiece and are faceless themselves. The toolkit is the
wearer; an application is the mask it puts on.

It is being ported from the C# UI framework of
[Vixen](https://github.com/Rikarin/Vixen) — about 244,000 lines across
thirteen projects — whose `Ui.Desktop` pulled Vulkan and the whole renderer
in through `Ui.Renderer`. Here the GPU back end lives in vixen-engine and the
window host in vixen-platform, and neither appears in this repository.
Tracked upstream as Sable
[#359](https://github.com/Rikarin/Sable/issues/359), part of the port plan in
[#328](https://github.com/Rikarin/Sable/issues/328).

## Status

Every module below is ported or written, compiles, is tested and is
formatted; none is published yet (`publish: false` in `package.sb`).
`Anbu.Layout` passes Yoga's and Taffy's own fixtures
([#4](https://github.com/SableLang/Anbu/issues/4)), and the conformance
suites under `tools/conformance/` hold the CSS parser, the text and the
chart scales to theirs. What each module still lacks is an open issue,
labelled by module.

[#1](https://github.com/SableLang/Anbu/issues/1) tracks the work module by
module, in the order it has to happen, and lists what is waiting on Sable.

## The modules

The core is the toolkit; an extension is built on it and no core module
imports one (the compiler reports S3239 if one does).

| Module | Tier | What it is | Ported from |
|---|---|---|---|
| `Anbu` | core | the element tree, properties, the passes, focus, event routing | `Vixen.Ui` (53.8k lines) |
| `Anbu.Reactive` | core | signals, computed values, effects | `Vixen.Ui.Reactive` (2.7k) |
| `Anbu.Input` | core | the input event types, as data; no devices | out of `Vixen.Input` |
| `Anbu.Layout` | core | the flexbox, block, inline, grid and float passes, as Yoga and Taffy compute them | `Vixen.Ui.Layout` (24.5k) |
| `Anbu.Text` | core | itemisation, shaping, line breaking, measured lines | `Vixen.Ui.Text` (15.0k) |
| `Anbu.Styling` | core | ACSS stylesheets, selectors, the cascade | `Vixen.Ui.Styling` (18.4k) |
| `Anbu.Styling.Utilities` | core | the generated utility families | `Vixen.Ui.Styling.Utilities` (11.1k) |
| `Anbu.Markup.Core` | core | AXML documents, bindings, events and `@code` compiled with the program, built into any target (`MarkupTarget`): what a web page's markup needs without Anbu's element tree | `Vixen.Ui.Markup` (+ generators, 26.1k) |
| `Anbu.Markup` | core | Anbu's element tree as a target of markup: the element-type registry, components, and the source generator that compiles a document's `@code` with the program | |
| `Anbu.Draw` | core | the draw list, and a software back end over `Sable.Drawing` | new in this port |
| `Anbu.Controls` | core | buttons, text boxes, lists, menus, scroll views | `Vixen.Ui.Controls` (49.9k) |
| `Anbu.Controls.Advanced` | extension | data grid, property grid, docking, tree, code editor, terminal | `Vixen.Ui.Controls.Advanced` (35.1k) |
| `Anbu.Symbols` | extension | a library of about 7,200 icons by name, with search: Material Design Icons, by Pictogrammers ([licence](src/Symbols/MaterialDesignIcons.LICENSE)) | new in this port, after SF Symbols |
| `Anbu.Terminal` | extension | a terminal's screen with no element: the VT/xterm parser, the cells, the scrollback, the bytes keys and the mouse make | new in this port |
| `Anbu.Testing` | extension | mounting, querying by selector, role, label or placeholder, raising input, image comparison, a trace of a failed test | `Vixen.Ui.Testing` (4.9k) |
| `Anbu.HotReload` | extension | watching and reapplying markup, stylesheets and code | `Vixen.Ui.HotReload` (1.2k) |
| `Anbu.Previews` | extension | a component's `@preview`s drawn headless to PNGs, and drawn again on each save (`anbu preview`), or shown live in an editor (`PreviewLink`, `PreviewView`), and a running program's window inspected (`WindowInspector`) | new in this port, after SwiftUI's `#Preview` |
| `Anbu.Charts` | extension | charts built for live data: the typed option tree, live series handles, layout, markup | new in this port, after ECharts and Highcharts |
| `Anbu.Charts.Geo` | extension | maps: GeoJSON and TopoJSON, projections, a geographic coordinate system with roam and drill-down, choropleth, map points, bubbles, lines and flows | new in this port, after ECharts and Highcharts Maps |
| `Anbu.CommandLine` | extension | the `anbu` command's subcommands: `check` and `fmt` of `.axml` and `.acss` files | new in this port |

Two things replace a dependency Vixen had rather than being ported:

- **The ACSS parser** replaces ExCSS 4.3.2, by hand, over `Sable.Syntax`'s
  trees. It targets the **current level of each CSS module** (the CSS
  Snapshot 2026) rather than what ExCSS supported — so nesting, `@scope`,
  container queries, `@property` and modern colour are in scope, and
  Selectors 4 in full. It is to be right where Vixen worked around ExCSS:
  `@layer`, system colour keywords kept as written, and relative selectors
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
sable test
```

```bash
sable test --doc
```

```bash
sable fmt --check
```

A library module is run in three modes, which CI does: the default,
`SABLE_GENERICS=unspecialised`, and `SABLE_CHECK_SHARED=1` for anything that
stores a reference.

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
anbu -- <command>` runs it without installing.

```bash
anbu check [--json] [paths...]
```

checks `.axml` and `.acss` files, those named and those under the folders
named (`ui/` for none), as a running program does: each document bound
against the toolkit's controls and the components among the files, each sheet
loaded by a document that checks its sheets. The files are checked together,
so a component in one folder is known in another, and a file named alone is
checked with the components of those given and no others. It says each
mistake as `file:line:column: M301: message` (a sheet's own refusals as
`file:line:column: error: message`, a warning with `warning:`; columns count
UTF-16 units from 1) and ends with 1 when there is an error. With `--json`
each is a line of JSON instead, with `path`, `line`, `column`, `end`, `code`,
`severity` and `message`, for an editor or a CI's annotations.
What only the program knows is taken on trust: the types its `@param`s
name, and the `@code` and expressions it compiles, which `sable check`
checks (`CheckCommand` says exactly what).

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

is the language service for `.axml` and `.acss` (`LanguageServer`): a
Language Server Protocol server over the standard input and output, which
any editor's LSP client can run. Its diagnostics are `anbu check`'s, made as
you type, of the documents as the editor has them; it completes element
names, attributes (properties and `@param`s), `@` names (`@param`s,
`@inject`s, the `@code`'s members), classes in `class="…"`, and in sheets
selectors, pseudo-classes, at-rules, property names, the keywords a property
or a shorthand takes and the custom properties of `var(...)`; it goes from
a component's tag to its document, from an attribute to its `@param`, from
`@name` to its declaration, from a class to the rules that select it, and in
a sheet from a component, a class or an id to the documents; it finds the
references to a component, a class, an id or a `@param`, and renames all but
an id, or says why it does not (what Sable code names is not edited, and the
program's `.sb` files are not read); it lists a file's symbols for an
outline; its hover says an attribute's type and an element's computed style;
and it formats a whole document as `anbu fmt` does. Components, classes, ids
and sheets are found under the workspace folder's `ui/`, read again when a
file is saved or changes, which it asks the editor to watch for.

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
`Card-wide@dark-400x300-text1.3.png`.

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
file's text as it is typed, and `PreviewSession.show(in:)` another size,
scheme or text scale. The same session tells of the elements with their boxes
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
| Open | show a preview, by `Component/Preview`, at a size, a scheme, a text scale and a scale |
| Show | another setting for an open view, which keeps its state |
| Attach | look at a window of the program's, by name |
| Close | let a view go, and leave its document as it was |
| Pointer, Scroll, Key, Typed, Composed, Blurred | the input given a view; a window takes none |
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
| Drawn | a view's draw list, its size and the cursor to show |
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
