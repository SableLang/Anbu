# Markup

A document is an `.axml` file: tags, text and `@` expressions. The structure
is read while the program runs. The `@code` and the expressions are Sable, and
are compiled with the program. [The architecture page](01-architecture.md)
says why each construct is as it is.

Every example here is a whole document, and a test checks each of them.

## Tags

A tag with a capital letter is a type: a control, or a component. A tag with a
small letter is a plain element, and needs no declaration.

```xml
<toolbox id="tools" class="card wide" title="Tools">
    <Button label="Save" variant="primary"/>
    <hint>Saves the file.</hint>
</toolbox>
```

`class` lists classes. An attribute that names a property of the type sets it;
the text is converted to the property's type, and the value of an enum is its
case in small letters with a hyphen between its words, as ACSS writes a keyword
(`cursorStyle="line-thin"`). Any other attribute with a small
letter is one that a selector can match. An attribute with no value is `true`.

## Expressions

`@name` shows a value, and `@( … )` any expression of Sable. One that reads a
`Signal` is shown again when the signal changes.

```xml
@param name: String
@param count: Int
<label title="@name">@name has @(count * 2) wheels</label>
```

Without parentheses an expression is a name and the members, calls and indexes
right after it. Anything else ends it and is text: an operator, a space, a
mark at the end of a sentence. With `1`, `2` and `Ada` this shows
`1 + 2 is 3, Ada!`:

```xml
@param a: Int
@param b: Int
@param name: String
<sum>@a + @b is @(a + b), @name!</sum>
```

`@@` is an at sign, in text and in an attribute.

```xml
@param owner: String
<footer>@owner, me@@example.com</footer>
```

## Comments

`<!-- … -->` is a comment between tags and in text. After a header, on its
line, Sable's `// …` and `/* … */` are comments too.

```xml
<!-- The title of a page. -->
@param title: String // what it is called
@param size: Int /* in pages */ = 1
<heading>
    <!-- Its number of pages is not shown. -->
    @title
</heading>
```

## White space

White space alone is no text where it has a line break in it, so a document can
be indented. On one line it is text: here there is a space between the two
names, and nothing before the year.

```xml
<person>
    <b>Ada</b> <b>Lovelace</b>
    <i>1815</i>
</person>
```

White space beside other text is part of that text, and is shown as the
`white-space` of a sheet says.

## Parameters

`@param` declares what a document is given: a name, a type, and a default after
`=`. A `?` makes it optional.

```xml
@component Tile
@param title: String
@param size: Int = 2
@param note: String?
<label>@title, @size, @(note ?? "no note")</label>
```

## Components

`@component` is the first header of a document and gives its tag. The program
registers every component at once
(`types.register(components: Views.markupComponents())`), which is an empty
list where there are none.

```xml
@component Greeting
@param name: String
<label>Hello, @name</label>
```

The element of a component has the component's name as its tag, which is what a
sheet selects. `@tag` gives it another. A plain element in a document that is
spelled like a component gives warning `M326`.

```xml
@component CommandMenu
@tag command-menu
<commands>…</commands>
```

`@using`, `@namespace` and `@inherits` are read as headers and do nothing yet.

## Code

`@code` holds members and functions. A `var` that a handler writes is shown
again. `appeared` and `disappeared` run as the view comes and goes.

```xml
<counter>
    <Button label="Add" on:click="@add"/>
    <label>@count</label>
</counter>

@code {
    var count = 0

    fn add() {
        count += 1
    }
}
```

## Choices

```xml
@param signedIn: Bool
@param name: String
<status>
    @if (signedIn) {
        <label>@name</label>
    } else {
        <Button label="Sign in"/>
    }
</status>
```

`else if` asks again. The first that holds is shown.

```xml
@param count: Int
<status>
    @if (count == 0) {
        <label>empty</label>
    } else if (count == 1) {
        <label>one file</label>
    } else {
        <label>@count files</label>
    }
</status>
```

`@switch` takes Sable's patterns, `when` guards too. What a pattern binds can be
read in its section, and follows the value.

```xml
@param laps: Int
<status>
    @switch (laps) {
        case 0:
            <label>ready</label>
        case let lap when lap > 10:
            <label>late by @(lap - 10)</label>
        default:
            <label>running</label>
    }
</status>
```

## Lists

`@for` builds its body for each item. The index after the comma may be left
out. With a `key` on the first element, a row is kept for as long as its key is
in the list, and moved with what it holds. A key is best a number, a text or
another `Hashable` value: one with only an `==` is compared with every other,
which is slow for a long list and a warning. `@empty` shows for an empty list.

```xml
@param names: String[]
<list>
    @for (var name, i in names) {
        <row key="@name">@(i + 1). @name</row>
    } @empty {
        <row>Nobody</row>
    }
</list>
```

`@rows` is for a list too long to build, inside a control that makes rows as
they are needed. It takes a count, and its body is one element.

```xml
@param names: String[]
<VirtualizingPanel>
    @rows (var i in names.count) {
        <row>@(names[i])</row>
    }
</VirtualizingPanel>
```

## Events

`on:name` calls a function of the code, with the event if it takes one. After
the name may come `.once`, `.stop`, `.self`, `.capture` and `.handled`.

```xml
<tile on:click.once="@open"><label>Open</label></tile>

@code {
    var isOpen = false

    fn open() {
        isOpen = true
    }
}
```

A component declares its own events with `@event`, and raises one by calling
it. The tag that uses the component hears it with `on:picked`.

```xml
@component Choice
@param title: String
@event picked: String
<Button label="@title" on:click="@pick"/>

@code {
    fn pick() {
        picked(title)
    }
}
```

In the component's own markup an event's name is a handler that raises it. So a
component hands on an event of one inside it, with no function between:

```xml
@component Answer
@event picked: String
<Choice title="First" on:picked="@picked"/>
```

## Binding both ways

`bind:property` sets the property from a value and writes the value back when
the control changes it. `change:property` calls a function with the new value.
On a component's tag both take its parameters as well: a `change:` is called with
what the component itself writes to the parameter, not with what the tag gives it.

```xml
<search>
    <TextBox bind:value="@query" change:value="@changed"/>
    <label>@query, @changes</label>
</search>

@code {
    var query = ""
    var changes = 0

    fn changed(_ value: String) {
        changes += 1
    }
}
```

## References

`ref` gives an element a name for the code and the other attributes.

```xml
<files use:context-menu="@actions">
    <ContextMenu ref="@actions"><MenuItem label="Rename"/></ContextMenu>
</files>
```

## Directives

`use:` gives an element a behavior. There are `autofocus`, `help`, which is a
tooltip, `name`, which is what a screen reader calls the element, and
`context-menu`. A program registers its own
(`ElementTypes.register(directive:)`).

```xml
<TextBox use:autofocus use:help="The name of the file"/>
```

`on:`, `bind:`, `change:`, `use:` and `provide:` are the prefixes an attribute
can have, and `let:` that of a `<template>`. Any other (`style:width`) is an
error.

## Slots and templates

A component shows what its tag holds where its `<slot/>` is. An element with a
`slot` goes to the slot of that name.

```xml
@component Frame
<article>
    <header><slot name="header"/></header>
    <slot/>
</article>
```

A `<template>` is made once for each item, by the control or the component it
is written in. `let:` names what it reads of the item.

```xml
@param cities: String[]
<ComboBox items="@cities">
    <template slot="item" let:item><city>@item</city></template>
</ComboBox>
```

## Values from above

`provide:` makes a value available to everything inside an element, and
`@inject` reads the nearest one, by its type. It is always optional, since a
component is made before it is placed.

```xml
@component Undoing
@inject undo: UndoManager
<label>@(undo == none ? "nothing to undo" : "undo")</label>
```

## Styles

The `<style>` of a component is for what its own document makes. `:host` is the
component's element. `<style global>` is for the whole document.

```xml
@component Ribbon
<words part="words">New</words>

<style>
    :host { padding: 2px 6px; }
    words { font-size: 11px; }
</style>
```

## Previews

`@preview` gives a component sample parameters and a size. `anbu preview` draws
each one to a PNG.

```xml
@component Price
@param amount: Int
<label>@amount kr</label>

@preview "Large" (width: 120, height: 40) { amount: 12000 }
```

## Compiling it

The package lists its documents, and an empty enum has them compiled:

```sable ignore
// In package.sb: generatorInputs: ["ui/"]
@markupCode
enum Views { }

var types = ControlTypes.registry()
types.register(components: Views.markupComponents())
```

The documents are checked against Anbu's elements where the enum's file
imports Anbu, or a module of a kit that hands it on (`public import Anbu`).
One whose markup makes something else imports `Anbu.Markup.Core` itself, and
is given nothing of Anbu's elements.

[`examples/markup-code`](../examples/markup-code) is such a program, and
`anbu check ui` says what is wrong in the documents without building it.
