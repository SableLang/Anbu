# Views in code

`Anbu.Views` is for a dialog, a panel or a small application that needs no
`.axml` document. Each of its functions makes an element and puts it in the
one whose closure it is called in.

```sable ignore
import Anbu.Controls
import Anbu.Reactive
import Anbu.Views

final class SignIn {
    let name: Signal<String> = Signal("")
    let password: Signal<String> = Signal("")
    let isWrong: Signal<Bool> = Signal(false)

    fn body() {
        group("panel") {
            text("Sign in", tag: "heading")
            textBox(name, placeholder: "Name").named("Name").focused()
            secureTextBox(password, placeholder: "Password").named("Password")
            when(isWrong.value) {
                text("That is not right.", tag: "hint")
            }
            button("Sign in", .Primary) { confirm() }
                .disabled(password.value.isEmpty)
        }
        .toggled("wrong", isWrong.value)
        .on(SubmitEvent.self) { _ in confirm() }
    }

    fn confirm() { … }
}

let signIn = SignIn()
let view = mount(in: document.root) { signIn.body() }
```

The look is [a stylesheet's](#the-look), as anywhere else. [`examples/views`](../examples/views)
is this as a whole program.

## How it follows a signal

`body` runs once. An argument such as the words of `text` or the condition of
`disabled` is kept, and worked out again when a signal it read changes. That
sets one property of one element; nothing is built again and compared.

So a value is followed where it is read **in the argument**:

```sable ignore
text("Hello, \(name.value)")    // follows the name

let words = "Hello, \(name.value)"
text(words)                     // says what the name was
```

A computed property that reads a signal is followed too: `text(title)`.

Effects run as the `EffectScheduler` is flushed, which a window host does
before each frame.

## The functions

| | |
|---|---|
| `mount(in:)` | builds a view in an element, and gives its `Owner` |
| `place(element) { … }` | puts in any element or control, with content |
| `group("tag") { … }` | a plain element |
| `text`, `icon`, `button` | words, a picture of an icon set, a button and what it does |
| `textBox`, `secureTextBox`, `checkBox` | a control bound to a signal both ways |
| `when(condition) { … } otherwise: { … }` | one or the other |
| `each(items, key:) { row in … }` | a row for each item |

What is said of an element comes after it, and gives it back:

| | |
|---|---|
| `.disabled(condition)` | of a control |
| `.classed("note", "px-3")` | has classes |
| `.styled("width", "\(done.value)%")` | a property of a sheet, on it alone |
| `.toggled("class", condition)` | has a class while it holds |
| `.named("Name")` | what a screen reader calls it, where no label is shown |
| `.focused()`, `.focused(condition)` | takes the focus; written after `.disabled` |
| `.bind(property, to: signal)` | both ways, for any property: `place(Slider()).bind(RangeBase.valueProperty, to: volume)` |
| `.set(property, done.value)` | one way, for any property |
| `.on(ClickEvent.self) { event in … }` | an event, raised at it or inside it |
| `.onKey(.Escape) { … }` | a key without modifiers |

## The look

Keep the sheet in an `.acss` file and embed it. [Utility
classes](08-utilities.md) are turned on once for a document, before its sheets
are loaded:

```sable ignore
static let sheet: String = #embed("sign-in.acss")

let utilities = ViewUtilities(in: document)
utilities.load(SignIn.sheet)
```

A view can then name them, and the sheet use them with `@apply` and have a
`@theme`:

```sable ignore
group("card", classes: ["flex-col", "gap-2", "p-4"]) {
    text("Saved").classed("text-sm")
    button("Close") { close() }.classed("mt-2")
}
```

Each class is a string of its own. `utilities.diagnostics` says which is no
utility and named by no rule, with what was probably meant.

`.styled` is for a value worked out as the program runs. It counts over every
rule, and follows its signals:

```sable ignore
group("bar").styled("width", "\(done.value)%")
```

## `when` and `if`, `each` and `for`

A plain `if` or `for` is Sable's. It runs once, as the view is built, which is
right for what never changes. What changes is a `when` or an `each`. They put
no element of their own around what they show, so `panel > hint` matches.

A row of `each` is kept while its key is in the list, and so are its focus and
what was typed in it. Its item may be another by then, so it is read from the
row: `text(row.item.title)`. For thousands of rows use a `VirtualizingPanel`.

## When it ends

Disposing the owner `mount` gave takes the view out and ends its effects.

The closures of a view hold the object whose members they name. Let that
object hold signals, and not the document or an element, or each keeps the
other.

## Or markup

[Markup](04-markup.md) is for larger views. Its state and handlers can be in the
document as well, in [`@code`](04-markup.md#code), where a plain `var` is
followed as a signal is here. It has components with slots and
styles of their own, hot reload and previews, which this has not.
