# Guidelines for applications

How to build an application with Anbu so that it stays small, fast and easy to
test. It is for who uses the toolkit; [AGENTS.md](../AGENTS.md) is for who
changes it. The [README](../README.md) has a first program.

## In short

- Keep state in signals and let the view follow it. Do not copy state into
  elements by hand.
- Write a small view in code and a large one in markup.
- Put the look in a stylesheet and the meaning in a class.
- Use the control there is before an element of your own.
- Keep what the view shows in an object that knows no element, and test that
  object through the view.

## Which way to write a view

| The view | Write it with |
|---|---|
| a dialog, a panel, a small application | [`Anbu.Views`](09-views.md) |
| several screens, parts used again, slots, hot reload, previews | [markup](04-markup.md) |
| something that draws itself or has behavior no control has | a subclass of `Element` or `Control` |

They mix. `place(…)` puts any element in a view written in code, a component
among them. Creating elements and calling `append` is what the other ways do
for you; do it yourself inside an element of your own, not for a screen.

**Markup holds its code too.** A document's `@code` has the state and the
handlers of its view, in Sable, compiled with the program. A `var` there that a
handler writes is shown again, with no `Signal` to declare:

```xml
<counter>
    <Button label="Add" on:click="@add"/>
    <label>@count pressed</label>
</counter>

@code {
    var count = 0

    fn add() {
        count += 1
    }
}
```

Use it for what belongs to that one view: what is open, what is typed, what a
button does. What other views need, or what is worth a test without a view,
goes in a type of its own that the document is given as a `@param`. The package
has to list the document for its code to be compiled
([Compiling it](04-markup.md#compiling-it)).

## State

**One object for a view's state, of signals.** What can be worked out from
others is a computed property, not one more signal to keep right:

```sable ignore
final class SignIn {
    let name: Signal<String> = Signal("")
    let password: Signal<String> = Signal("")
    let isWaiting: Signal<Bool> = Signal(false)

    var canConfirm: Bool => !isWaiting.value && !name.value.isEmpty && !password.value.isEmpty
}
```

Where working it out is slow or much reads it, make it a `Computed`, which
keeps its value until what it read changes.

**Change signals, not elements.** A handler sets `isWaiting`, and the button is
disabled because the view says `.disabled(!canConfirm)`. One that reaches for
the button has to be right in every handler there is.

**Read a signal where it is to be followed.** In code that is in the argument:
`text(name.value)`. Read into a `let` first, it is read once.

**An effect is for what is outside the graph:** a file, a title, a log. To
derive a value from another use a computed property or `Computed`, which cannot
be a step behind.

**Signals belong to the document's thread.** Work elsewhere hands its answer
back through `AsyncComputed` and its `AsyncLoad`. Never write a signal from
another thread.

## Lists

- Give each row a key that is the item's own, an id. An index is no key: after
  a row is removed, the others would show what was typed in their neighbors.
- Use `each` or `@for` for what fits a few screens, and a `VirtualizingPanel`
  or `@rows` for what may be thousands.

## Looks

- **Start from the theme:** `ControlTheme.install(in: document)`, or
  `document.theme = ControlTheme.dark`. Without one the controls have no colors
  of their own.
- **Keep a sheet in an `.acss` file** beside the view and embed it, rather than
  write it in a string: `static let sheet: String = #embed("sign-in.acss")`,
  then `document.load(SignIn.sheet)`. Editors, `anbu check` and `anbu fmt` read
  the file, and the program still carries it.
- **Give the document fonts.** With none every text measures as empty. See
  [Fonts](../README.md#fonts).
- **Remember that an element is a flex row** unless a sheet says otherwise:
  write `flex-direction: column` on what stacks.
- **Use the theme's tokens** (`var(--accent)`, `var(--text)`) rather than
  colors, so that the dark theme and a forced palette work.
- **Name plain elements for what they are** (`approval-title`), and select
  those. A class says what state one is in or which kind it is.
- **Use `.styled`, or `setStyle`, only for a value worked out as the program
  runs.** All else is a rule or a class.
- **Ask for the mistakes of a sheet** while developing: set
  `Document.checksStyleSheets` and read `Document.styles.diagnostics`. Anbu
  leaves out what it does not understand, as a browser does.

[Stylesheets](03-styles.md) has what is read and what differs from a browser.

### Utility classes and `@apply`

Anbu has Tailwind's utility classes. They are off until a program asks for
them: for markup with a `HotReloadHost` made with `utilities: true`, and for
views in code with `ViewUtilities(in: document)`
([Turning them on](08-utilities.md#turning-them-on)). In markup they go in
`class`:

```xml
<card class="flex-col gap-2 p-4">
    <note>Saved</note>
</card>
```

In code they go in `classes:` or `.classed`:

```sable ignore
group("card", classes: ["flex-col", "gap-2", "p-4"]) {
    text("Saved", tag: "note").classed("text-sm")
}
```

In a sheet, `@apply` makes a rule of them, beside declarations of your own:

```css
@theme {
    --color-brand: #3366cc;
}

note {
    @apply px-3 rounded-md hover:bg-brand/20;
    font-weight: bold;
}
```

- **Use classes for what one element needs**, and `@apply` where the same list
  would be written again on each element of a kind.
- **Do not put a class together from a value that keeps changing**, as
  `"w-[\(width)px]"`. Each makes a rule that stays. Use `.styled`.
- **Put the project's colors, sizes and radii in `@theme`**, rather than
  `bg-[#3366cc]` in many places.
- **Have a color that changes as the program runs name a variable:**
  `--color-brand: var(--brand)`. A utility holds the value of a token, not the
  token.

## Input

- Hear what a control means (`ClickEvent`, `SubmitEvent`, a bound value) and
  not the keys and presses it is made of. A click comes from the keyboard and
  a screen reader as well.
- For Enter in a field hear `SubmitEvent`. Put a group of fields that are
  checked together in a `Form`.
- Put a handler on the nearest element around what it is for. One at the root
  hears everything, and has to know what not to take.
- Set `handled` on an event you acted on.

## Everyone can use it

- Give a button that shows only an icon a label: `IconButton(icon, label:)`
  keeps it as the name a screen reader says.
- Give each field a label: put it in a `LabeledContent`, or give it a name that
  is only heard with `.named(…)` or `use:name`. A placeholder is neither; it
  goes as one types, and a screen reader is not told it as a name.
- Say where the focus begins (`.focused()`, `use:autofocus`). A `Dialog` does
  that, holds the focus and gives it back.
- Do not say something by color alone.
- Put what is shown in a `StringId` where the program may be translated. A view
  in code asks for the words as it is built, so build it again after
  `Strings.use`.

## When things end

- Keep the `Owner` that `mount` gives and dispose it when the view goes before
  its document does.
- An object whose members a view's closures name is held by the view. Do not
  let it hold the document or an element, or neither is ever let go of.
- In a handler that is put on by hand, capture what holds the element weakly:
  `[weak self]`.
- Never keep a password longer than it is needed: clear its signal as it is
  sent and as the view goes.

## Tests

Test the view as a person uses it, with `Anbu.Testing`:

```sable ignore
@test
fn aWrongPasswordIsSaid() {
    let ui = TestDocument(width: 400, height: 300)
    ControlTheme.install(in: ui.document)
    let signIn = SignIn()
    let view = mount(in: ui.document.root) { signIn.body() }
    defer { view.dispose() }

    signIn.name.value = "Ada"
    EffectScheduler.shared.flush()
    ui.run(.Layout)
    ui.query("secure-textbox").fill("guess")
    ui.pressKey(.Enter)
    EffectScheduler.shared.flush()
    expect(ui.query("hint").count == 1)
}
```

- **Flush, then run the pass you look at.** Nothing waits by itself: signals
  reach the elements at `flush()`, and boxes are right after `run(.Layout)`.
- **Find things as a person does**, by role, label or placeholder, and by tag
  where there is none of them.
- **Move time with the `TestClock`.** Never sleep.
- **Ask for what a screen reader could not name:**
  `expect(AccessibilitySnapshot.unnamed(ui.document.root).isEmpty)`.
- Compare pictures only where the look is the point. They change with each
  change of the look.

## Before you ship

- `anbu check` on the markup and the sheets, and `sable check --deny-warnings`.
- Look at it in the light and the dark theme, at a narrow width, and with only
  the keyboard.
