# Declaring an element property

How a type declares a property, and why it is written this way rather than
generated, as Vixen's `[UiProperty]` was (#111).

## What a type writes

```sable
final class Gauge: Element {
    static let levelProperty = ElementProperty<F32>("level", on: Gauge.self, defaultValue: 0, invalidates: .Draw)

    init() {
        super.init("gauge")
    }

    var level: F32 {
        get => Gauge.levelProperty.value(of: self)
        set => Gauge.levelProperty.set(newValue, on: self)
    }
}
```

Two things, per property:

1. **The key**, a `static let`: the property's identity and its metadata —
   name, owner, default, inheritance, the passes a change makes stale,
   coercion, a change callback. Vixen wrote this as the attribute's
   arguments; it is the same information in the same place.
2. **The accessor**, four lines: what makes `gauge.level` read as a field.
   Markup, bindings and an inspector do not need it (they go through the
   key); code that uses the type does.

What a type no longer writes is the list of its properties. Until #111 it
overrode `properties()` and appended each key, a line per property and one
more place to forget one. Now a key adds itself to the keys there are as it
is made, and `Element.properties()` is every key whose `owner` the element is
an instance of, its bases' first.

### Why a list built at start-up is sound here and was not in Vixen

Vixen's generator registered each key from a static initialiser, and .NET
runs a type's static initialiser when the type is first touched. So whether
a property existed depended on what the program had touched first, and
Vixen spent years on those cases; that is why the first port here had each
type list its keys by hand.

Sable gives the guarantee .NET does not: a type's static stored properties
are all made "once, on one thread, before `main` begins (and before a
library's first function runs)" (Sable's spec/SYNTAX.md §3). Every key
declared as a `static let` is there before any element can ask. A key made
elsewhere — in a local, as tests and examples do — is held weakly and listed
only while it lives.

The list itself is the exception, and only until Rikarin/Sable#522 is fixed.
Sable orders a static before `main` by what its initial value names, and no
key's initial value names the list each key adds itself to: as a `static
var` with an initial value it was made after some of the keys and emptied
them out, and markup's attributes found no property (#242). So
`ElementPropertyKey` keeps the list in a static with no initial value, made
by the first key or the first look (SableLang/Anbu#330 lists that site and
the others like it).

What it costs: no bytes per element. Per key, a weak reference in the list
of keys. Per type of element, the places of its keys in that list, worked
out the first time an element of that type is asked and kept until another
key is made. `ElementPropertyKey.find(_:on:)` is called when markup is bound
(`ElementType`, once per type) and by `setBoxed` callers, not per frame.

## What else was weighed

| Spelling | Why not |
|---|---|
| A source generator, as Vixen's `UiPropertyGenerator` (`@elementProperty var level: F32 = 0`) | Possible since Sable 0.7.0, and not written yet: what a library's source generator writes is in its compiled interface (Rikarin/Sable#471, Sable docs/05 §5.4), where on 0.6.0 it made every program that uses Anbu compile it from source on every warm build. Markup is interpreted for its own reasons (#115). |
| An attribute of Anbu's own that something reads at run time | In docs/05 §5.4's list: "an attribute of its own" still makes the library fall back to source. |
| `willSet`/`didSet` on a stored property | An observed property is in the same list, still. It would also put a field on every element for every property its type declares, which the sparse values exist to avoid (#117: an element is already ~4× Vixen's bytes). |
| A stored property with `field` accessors | Same per-element cost, and no inheritance through the tree, no lookup by name. |
| A generic `Element.value(of:)`/`set(_:_:)` | Sable 0.6.0 could not call a generic method of a class with subclasses; 0.7.0 can (Rikarin/Sable#446). The accessor would be the same four lines with the receiver moved, so it is a choice of spelling, not a gap, and #106 weighs it. |
| A subscript on the key, `Gauge.levelProperty[self]` | Saves a few characters, adds a second spelling of `value(of:)`/`set(_:on:)`. |
| Deriving the list by reflection | `Sable.Core`'s reflection (`TypeInfo`, `Mirror`) sees stored fields and methods, not static members, and needs `@reflectable` on the type. |

So of the three things Vixen's generator wrote — the key's registration, the
list and the accessor — two need no writing now, and the accessor is what is
left. Since Sable 0.7.0 a library keeps its interface while it has a source
generator (Rikarin/Sable#471): the generated files are ordinary source
compiled with the library, and their declarations are in its symbols like
any other file's. So a `@elementProperty` generator here could write the key
and the accessor from one line; none has been written or tried yet.
