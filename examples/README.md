# Examples

Programs built on the toolkit.

- [`hello`](hello): the smallest program that shows something, the first
  program of [README.md](../README.md): a line of text and a button, written
  to `hello.png`. CI runs it.

- [`startup`](startup): a program that links every module and checks what
  must hold before its `main` — the controls' themes made, every property
  key listed — with its own statics reaching Anbu's in the orders that
  broke a program before (#241, #242). CI runs it (`sable run` in its
  folder).

- [`markup-code`](markup-code): a program whose documents' `@code` is
  compiled with it by Anbu's generator (`@markupCode`, #239), the only way
  `@code` runs (#436), and names what the program declares; a component's
  code assigns its parameter, which its tag binds both ways (#438); a
  clock's code follows a timer from `appeared` and stops it when an `@if`
  takes the clock out (#440). The tile, the step counter and the clock are
  components (`@component`), registered from what the generator found,
  with no document parsed or named by hand (#444); a page's code names
  types of `Anbu.Controls` and `Sable.Time`, as the file with
  `@markupCode` imports them (#493). CI runs it.

- [`previews`](previews): a component that declares previews
  (`@preview`, #639) — sample parameters, a size, a color scheme — whose
  values Anbu's generator compiles with the program. Run as itself it draws
  each to a PNG under `target/previews` and checks them; run by `anbu
  preview` (or with `ANBU_PREVIEW="--out previews"` set) it draws what it is
  asked, and with `--watch` draws again on each save. CI runs it.

- [`views`](views): a view written in code with `Anbu.Views`, a panel that
  asks for a name and a password, drawn to a PNG under `target/views` as it
  refuses one and takes another. CI runs it.

- [`terminal`](terminal): a `TerminalView` fed from recordings of zsh, vim,
  less, htop and tmux (#550), those the terminal's tests are held to, and
  drawn to a PNG under `target/terminal` at each place marked in them. CI
  runs it.

The example that opens a window is in the repository of the window host:
[`examples/ui-window`](https://github.com/SableLang/Platform/tree/master/examples/ui-window)
of SableLang/Platform.
