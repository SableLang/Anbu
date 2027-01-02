#!/usr/bin/env python3
"""Fetch Tailwind v4's own utility and variant tests and digest them into
cases for TailwindConformanceTests to ask of Anbu.Styling.Utilities.

    python3 -I tools/conformance/tailwind/fetch.py
    python3 -I tools/conformance/tailwind/fetch.py --out /some/dir

It downloads two test files of tailwindlabs/tailwindcss at the tag v4.3.3
(the release DefaultTheme.sb's theme is), each pinned by its SHA-256:
packages/tailwindcss/src/utilities.test.ts and variants.test.ts (MIT
license). They are TypeScript, and none of it is run, evaluated or
type-checked: the files are read as text by a small lexer that knows
TypeScript's strings, template literals and comments, and nothing else.
The other test files beside them (index.test.ts, prefix.test.ts,
important.test.ts, css-functions.test.ts, ...) test the compiler's
features -- '@utility', '@plugin', prefixes, '--theme()' -- rather than a
family or a variant, and are not read.

What is recognized is the one shape both files are written in:

    expect(await run([<string literals>], css`<input sheet>`?))
      .toMatchInlineSnapshot(`<the CSS it makes>`)
    expect(await run([<string literals>], css`<input sheet>`?)).toEqual('')

run() compiles the input sheet (by default '@tailwind utilities;' alone,
so no theme at all) and builds the candidates; the snapshot is what came
out, optimized by Lightning CSS. Each candidate of a snapshot's call is a
case: its expected CSS is every rule whose selector names its class (a
selector list cut down to the selectors that name it), with the at-rules
around it and the rules nested in it; a candidate no rule names is refused,
as is every candidate of a toEqual('') call. What is not a case, and why,
is a row of skipped.tsv: candidates that are not string literals (a
variable, a spread, a loop's template literal), an input sheet that
declares more than a theme ('@utility', '@custom-variant', '@plugin', ...:
Anbu's utilities have no reading of those), run()'s options, any
other matcher, and an expect() of anything but one run() alone.

What it writes, under <out> (default tools/conformance/data/tailwind):

    REVISION      the tag, its commit, and each file's SHA-256
    source/       the two files as downloaded (data: never run)
    themes.tsv    id, input sheet: each distinct input sheet once; id 0
                  is the default, '@tailwind utilities;'
    cases.tsv     one case a line, tab-separated:
                    where     file:line of the expect()
                    test      the name of the test() it is in
                    candidate the class
                    theme     the id of its input sheet in themes.tsv
                    kind      rule or refused
                    vars      the theme's variables the snapshot declares
                              in ':root, :host', as 'name: value;' ...
                    css       the expected CSS (empty when refused)
    skipped.tsv   where, reason: each call or candidate left out

A field is escaped as the Vixen utility census escapes one: '\\\\', '\\t',
'\\n', '\\r'.

Everything downloaded is untrusted data, read as text. Python 3's standard
library only.
"""

import argparse
import pathlib
import re
import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent))
import download  # noqa: E402 (tools/conformance/download.py)

TAG = "v4.3.3"
COMMIT = "c2b24dd15fed1c59dd521bd86082f520c9f5ad0d"
FILES = [
    ("packages/tailwindcss/src/utilities.test.ts", "365794eb75876e33c43c1ee28ce4683c522ddf895ef9972760b7a5fa779a3f16"),
    ("packages/tailwindcss/src/variants.test.ts", "a7a771edcdf4b07a69c6bcf4041882667195f17fd8623a9f81d4a32f5ddebbd1"),
]

# At-rules an input sheet may hold and still be a theme over the defaults.
THEME_AT_RULES = {"@theme", "@tailwind", "@layer"}


def escape(text):
    return text.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def fetch(path, digest, cache):
    url = f"https://raw.githubusercontent.com/tailwindlabs/tailwindcss/{COMMIT}/{path}"
    data, _ = download.cached(url, cache, download.sha256(digest))
    return data.decode("utf-8")


# ---- TypeScript, as far as strings and brackets go ------------------------


def skip_string(text, at):
    """The index after the string or template literal starting at `at`."""
    quote = text[at]
    i = at + 1
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == quote:
            return i + 1
        if quote == "`" and c == "$" and text.startswith("${", i):
            i = match_bracket(text, i + 1) + 1
            continue
        if quote != "`" and c == "\n":
            raise ValueError(f"unterminated string at {at}")
        i += 1
    raise ValueError(f"unterminated string at {at}")


def skip_comment(text, at):
    if text.startswith("//", at):
        end = text.find("\n", at)
        return len(text) if end < 0 else end
    end = text.find("*/", at + 2)
    if end < 0:
        raise ValueError(f"unterminated comment at {at}")
    return end + 2


def skip_space(text, at):
    """The index of the next code at or after `at`: past white space and
    comments."""
    while at < len(text):
        if text[at].isspace():
            at += 1
        elif text.startswith("//", at) or text.startswith("/*", at):
            at = skip_comment(text, at)
        else:
            break
    return at


def match_bracket(text, at):
    """The index of the bracket closing the one at `at`."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack = [pairs[text[at]]]
    i = at + 1
    while i < len(text):
        c = text[i]
        if c in "'\"`":
            i = skip_string(text, i)
            continue
        if text.startswith("//", i) or text.startswith("/*", i):
            i = skip_comment(text, i)
            continue
        if c in pairs:
            stack.append(pairs[c])
        elif c in ")]}":
            if c != stack[-1]:
                raise ValueError(f"'{c}' at {i} closes '{stack[-1]}'")
            stack.pop()
            if not stack:
                return i
        i += 1
    raise ValueError(f"unclosed bracket at {at}")


def code_positions(text, word):
    """Where `word` starts in code (not in a string or a comment)."""
    found = []
    i = 0
    while i < len(text):
        c = text[i]
        if c in "'\"`":
            # A template's holes are code, but nothing searched for is in one.
            i = skip_string(text, i)
            continue
        if text.startswith("//", i) or text.startswith("/*", i):
            i = skip_comment(text, i)
            continue
        if text.startswith(word, i) and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] in "_.$")):
            found.append(i)
            i += len(word)
            continue
        i += 1
    return found


def split_top(text):
    """`text` split at its top-level commas, its comments left out."""
    parts = []
    depth = 0
    start = 0
    i = 0
    while i < len(text):
        c = text[i]
        if c in "'\"`":
            i = skip_string(text, i)
            continue
        if text.startswith("//", i) or text.startswith("/*", i):
            parts_text = text[start:i]
            i = skip_comment(text, i)
            text = text[:start] + parts_text + " " * (i - start - len(parts_text)) + text[i:]
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
        i += 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def string_literal(text):
    """A string literal's value, or None if `text` is not one."""
    text = text.strip()
    if len(text) < 2 or text[0] not in "'\"`" or text[-1] != text[0]:
        return None
    try:
        if skip_string(text, 0) != len(text):
            return None
    except ValueError:
        return None
    body = text[1:-1]
    if text[0] == "`" and "${" in body.replace("\\$", ""):
        return None
    out = []
    i = 0
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            n = body[i + 1]
            if n == "u" and body[i + 2:i + 3] == "{":
                end = body.index("}", i)
                out.append(chr(int(body[i + 3:end], 16)))
                i = end + 1
                continue
            if n == "u":
                out.append(chr(int(body[i + 2:i + 6], 16)))
                i += 6
                continue
            if n == "x":
                out.append(chr(int(body[i + 2:i + 4], 16)))
                i += 4
                continue
            if n == "\n":
                i += 2
                continue
            out.append(ESCAPES.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def raw_template(text):
    """css`...`'s value: String.raw, so a backslash is itself."""
    text = text.strip()
    if not text.startswith("css`") or not text.endswith("`"):
        return None
    body = text[4:-1]
    if "${" in body:
        return None
    return body


def inline_snapshot(text):
    """A toMatchInlineSnapshot template's string, as vitest wrote it."""
    text = text.strip()
    if not (text.startswith("`") and text.endswith("`")):
        return None
    body = text[1:-1]
    # vitest escapes backslashes, backticks and '${' and nothing else.
    body = re.sub(r"\\([\\`$])", r"\1", body)
    lines = body.split("\n")
    if lines and not lines[0].strip():
        lines = lines[1:]
    if lines and not lines[-1].strip():
        lines = lines[:-1]
    indents = [len(line) - len(line.lstrip(" ")) for line in lines if line.strip()]
    indent = min(indents) if indents else 0
    value = "\n".join(line[indent:] for line in lines)
    if not (value.startswith('"') and value.endswith('"')):
        return None
    return value[1:-1].strip("\n")


# ---- CSS, as far as rules go ----------------------------------------------


def parse_css(text):
    """A list of nodes: ('rule', prelude, children) or ('decl', text)."""
    nodes, at = parse_block(text, 0)
    if at != len(text):
        raise ValueError(f"unbalanced CSS at {at}")
    return nodes


def parse_block(text, at):
    nodes = []
    start = at
    i = at
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c in "'\"":
            i = skip_css_string(text, i)
            continue
        if text.startswith("/*", i):
            end = text.index("*/", i + 2) + 2
            text_before = text[start:i]
            i = end
            start = i
            if text_before.strip():
                nodes.append(("decl", text_before.strip()))
            continue
        if c == "(":
            i = skip_parens(text, i)
            continue
        if c == "{":
            prelude = " ".join(text[start:i].split())
            children, i = parse_block(text, i + 1)
            nodes.append(("rule", prelude, children))
            i += 1
            start = i
            continue
        if c == "}":
            rest = text[start:i].strip()
            if rest:
                nodes.append(("decl", rest))
            return nodes, i
        if c == ";":
            item = text[start:i].strip()
            if item:
                nodes.append(("decl", item))
            i += 1
            start = i
            continue
        i += 1
    rest = text[start:].strip()
    if rest:
        nodes.append(("decl", rest))
    return nodes, i


def skip_css_string(text, at):
    quote = text[at]
    i = at + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == quote:
            return i + 1
        i += 1
    raise ValueError(f"unterminated CSS string at {at}")


def skip_parens(text, at):
    depth = 0
    i = at
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c in "'\"":
            i = skip_css_string(text, i)
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError(f"unclosed parenthesis at {at}")


def selector_list(prelude):
    """A selector list split at its top-level commas."""
    parts = []
    depth = 0
    start = 0
    i = 0
    while i < len(prelude):
        c = prelude[i]
        if c == "\\":
            i += 2
            continue
        if c in "'\"":
            i = skip_css_string(prelude, i)
            continue
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif c == "," and depth == 0:
            parts.append(prelude[start:i].strip())
            start = i + 1
        i += 1
    parts.append(prelude[start:].strip())
    return parts


def classes_of(selector):
    """The class names a selector names, unescaped."""
    names = set()
    i = 0
    while i < len(selector):
        c = selector[i]
        if c in "'\"":
            i = skip_css_string(selector, i)
            continue
        if c == "\\":
            i += 2
            continue
        if c != ".":
            i += 1
            continue
        i += 1
        name = []
        while i < len(selector):
            c = selector[i]
            if c == "\\" and i + 1 < len(selector):
                hexes = re.match(r"[0-9a-fA-F]{1,6} ?", selector[i + 1:])
                if hexes:
                    name.append(chr(int(hexes.group(0).strip(), 16)))
                    i += 1 + len(hexes.group(0))
                else:
                    name.append(selector[i + 1])
                    i += 2
                continue
            if c.isalnum() or c in "-_" or ord(c) > 0x7F:
                name.append(c)
                i += 1
                continue
            break
        if name:
            names.add("".join(name))
    return names


def keep(nodes, candidate):
    """The nodes that are `candidate`'s: rules naming its class, with the
    at-rules around them. Returns the kept nodes."""
    kept = []
    for node in nodes:
        if node[0] != "rule":
            continue
        _, prelude, children = node
        if prelude.startswith("@"):
            if prelude.startswith(("@property", "@keyframes", "@font-face")):
                continue
            inner = keep(children, candidate)
            if inner:
                kept.append(("rule", prelude, inner))
            continue
        selectors = [s for s in selector_list(prelude) if candidate in classes_of(s)]
        if selectors:
            kept.append(("rule", ", ".join(selectors), children))
    return kept


def write_css(nodes, indent=""):
    out = []
    for node in nodes:
        if node[0] == "decl":
            out.append(f"{indent}{node[1]};")
            continue
        _, prelude, children = node
        out.append(f"{indent}{prelude} {{")
        out.extend(write_css(children, indent + "  "))
        out.append(f"{indent}}}")
    return out


def root_variables(nodes):
    variables = []
    for node in nodes:
        if node[0] != "rule":
            continue
        _, prelude, children = node
        if prelude.startswith("@layer"):
            variables.extend(root_variables(children))
        elif prelude in (":root, :host", ":root", ":host"):
            variables.extend(child[1] for child in children if child[0] == "decl" and child[1].startswith("--"))
    return variables


# ---- The tests ------------------------------------------------------------


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


# The start of a line that begins a test or a group of them, in every form:
# test(...), it.skip(...), test.each(...)(...), describe(...).
TEST = re.compile(r"^[ \t]*(?:test|it|describe)((?:\s*\.\s*\w+)*)\s*(?=[(`])", re.M)


def test_names(text):
    """(offset, name) of each test or group of them, in order."""
    names = []
    for match in TEST.finditer(text):
        at = match.end()
        try:
            if re.search(r"\.\s*(?:each|for|skipIf|runIf)$", match.group(1)):
                # Its first arguments are what it runs with, not its name.
                at = skip_string(text, at) if text[at] == "`" else match_bracket(text, at) + 1
                at = skip_space(text, at)
        except ValueError:
            pass
        title = re.compile(r"\(\s*(['\"`])(.*?)\1").match(text, at)
        names.append((match.start(), title.group(2) if title else ""))
    return names


def test_at(names, offset):
    name = ""
    for start, title in names:
        if start > offset:
            break
        name = title
    return name


def input_sheet(text):
    """Why an input sheet is more than a theme, or None."""
    for match in re.finditer(r"@[a-z-]+", text):
        if match.group(0) not in THEME_AT_RULES and not re.search(r"--[A-Za-z0-9-]*$", text[:match.start()]):
            # Keyframes inside @theme are a theme's (an animation's).
            if match.group(0) == "@keyframes":
                continue
            return f"the input sheet declares {match.group(0)}, which is more than a theme"
    return None


def named_sheet(text, name, names, before):
    """The css`...` the variable `name` was last given before `before`, in
    the same test; None where it was given something else, or nothing."""
    first = max((start for start, _ in names if start <= before), default=0)
    here = text[first:before]
    sheet = None
    for at in code_positions(here, name):
        given = re.compile(re.escape(name) + r"\s*(?::[^=;]*)?([-+*/%&|^?<>]*)=(?![=>])\s*").match(here, at)
        if given is None:
            continue
        end = given.end()
        sheet = None
        if not given.group(1) and here.startswith("css`", end):
            end = skip_string(here, end + 3)
            if re.match(r"\s*(?:[;,)}]|\n|$)", here[end:]):
                sheet = raw_template(here[given.end():end])
    return sheet


def matcher_after(text, at):
    """The name of the matcher called at `at`, and where its arguments
    open; (None, 0) for one after `not`, or none."""
    at = skip_space(text, at)
    if text[at:at + 1] != ".":
        return None, 0
    at = skip_space(text, at + 1)
    name = re.compile(r"[A-Za-z]+").match(text, at)
    if name is None:
        return None, 0
    open_at = skip_space(text, name.end())
    return (name.group(0), open_at) if text[open_at:open_at + 1] == "(" else (None, 0)


def digest(name, text, themes, cases, skipped):
    short = name.split("/")[-1]
    names = test_names(text)
    for start in code_positions(text, "expect("):
        where = f"{short}:{line_of(text, start)}"
        close = match_bracket(text, start + len("expect"))
        run = re.compile(r"await(?=[\s/])").match(text, skip_space(text, start + len("expect(")))
        at = skip_space(text, run.end()) if run else 0
        run_open = skip_space(text, at + len("run")) if run and text.startswith("run", at) else 0
        if not run_open or text[run_open] != "(":
            skipped.append((where, "an expect() of something else than `await run(...)`"))
            continue
        run_close = match_bracket(text, run_open)
        end = skip_space(text, run_close + 1)
        if text[end] == ",":
            end = skip_space(text, end + 1)
        if end != close:
            skipped.append((where, "the expect() does something with what run() gives"))
            continue
        matcher, open_at = matcher_after(text, close + 1)
        if matcher is None:
            skipped.append((where, "a matcher this does not read"))
            continue
        matched = text[open_at + 1:match_bracket(text, open_at)].strip().rstrip(",").strip()
        args = split_top(text[run_open + 1:run_close])
        if not args or not args[0].startswith("[") or match_bracket(args[0], 0) != len(args[0]) - 1:
            skipped.append((where, "the candidates are not an array literal"))
            continue
        candidates = [string_literal(item) for item in split_top(args[0][1:-1])]
        if any(candidate is None for candidate in candidates):
            skipped.append((where, "a candidate is not a string literal"))
            continue
        if len(args) > 2:
            skipped.append((where, "run() is given options"))
            continue
        sheet = "@tailwind utilities;"
        if len(args) == 2:
            sheet = raw_template(args[1])
            if sheet is None and re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", args[1]):
                sheet = named_sheet(text, args[1], names, start)
            if sheet is None:
                skipped.append((where, "the input sheet is not a css`...` literal without holes"))
                continue
            why = input_sheet(sheet)
            if why:
                for candidate in candidates:
                    skipped.append((f"{where} {candidate}", why))
                continue
            sheet = "\n".join(line.strip() for line in sheet.strip().split("\n"))
        theme = themes.setdefault(sheet, len(themes))
        test = test_at(names, start)
        if matcher == "toEqual" and string_literal(matched) == "":
            for candidate in candidates:
                cases.append((where, test, candidate, theme, "refused", "", ""))
            continue
        if matcher != "toMatchInlineSnapshot":
            skipped.append((where, f"{matcher}(...) is not a result this reads"))
            continue
        css = inline_snapshot(matched)
        if css is None:
            skipped.append((where, "the snapshot is not a string"))
            continue
        try:
            nodes = parse_css(css)
        except ValueError as error:
            skipped.append((where, f"the snapshot is not CSS this reads: {error}"))
            continue
        variables = " ".join(f"{v};" for v in root_variables(nodes))
        for candidate in dict.fromkeys(candidates):
            kept = keep(nodes, candidate)
            if kept:
                cases.append((where, test, candidate, theme, "rule", variables, "\n".join(write_css(kept))))
            else:
                cases.append((where, test, candidate, theme, "refused", "", ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    root = pathlib.Path(__file__).resolve().parents[3]
    parser.add_argument("--out", default=str(root / "tools/conformance/data/tailwind"), help="the folder to write (default: %(default)s)")
    out = pathlib.Path(parser.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    themes = {"@tailwind utilities;": 0}
    cases = []
    skipped = []
    revision = [f"tailwindlabs/tailwindcss {TAG} {COMMIT}"]
    for path, sha in FILES:
        text = fetch(path, sha, out / "source" / path.split("/")[-1])
        revision.append(f"{path} {sha}")
        digest(path, text, themes, cases, skipped)
    with open(out / "themes.tsv", "w", encoding="utf-8") as file:
        for sheet, number in sorted(themes.items(), key=lambda item: item[1]):
            file.write(f"{number}\t{escape(sheet)}\n")
    with open(out / "cases.tsv", "w", encoding="utf-8") as file:
        for where, test, candidate, theme, kind, variables, css in cases:
            fields = [where, test, candidate, str(theme), kind, variables, css]
            file.write("\t".join(escape(field) for field in fields) + "\n")
    with open(out / "skipped.tsv", "w", encoding="utf-8") as file:
        for where, reason in skipped:
            file.write(f"{escape(where)}\t{escape(reason)}\n")
    (out / "REVISION").write_text("\n".join(revision) + "\n", encoding="utf-8")
    # The row of a candidate has it after its place.
    calls = sum(1 for where, _ in skipped if " " not in where)
    rules = sum(1 for case in cases if case[4] == "rule")
    print(f"tailwindcss {TAG} ({COMMIT}): {len(cases)} cases, {rules} of them a rule and {len(cases) - rules} refused; "
          f"skipped: {calls} calls and {len(skipped) - calls} candidates of others; in {out}")


if __name__ == "__main__":
    main()
