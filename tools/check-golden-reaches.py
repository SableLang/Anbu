#!/usr/bin/env python3
"""Fails when a test compares a golden whose folder's reach does not name it.

    python3 -I tools/check-golden-reaches.py [ROOT]

`sable test --affected` runs, for a change to a golden, the tests that
package.sb's reaches name for its folder. One left out there is not run when
its golden changes, and nothing says so, as the file is mapped by the others.
This looks in each file of tests/ that compares images (`GoldenImage`,
`expectImage`, a preview's `verify` and `failure`) for the strings that begin the name of a golden there is, as
"draw/paths" and "charts/\\(name)" do, and lists the folders of tests/golden/
no reach of the file has. Exit status 1 when there is any, 0 when there is
none, 2 for a ROOT with no package.sb.

What it cannot see is a golden whose folder is not in the string that names
it.
"""

import argparse
import functools
import pathlib
import re
import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parent))

from sable_source import code_of, without_comments

REACH = re.compile(r"TestReach\s*\{(.*?)\}", re.S)
FIELD = re.compile(r"\b(code|tests):\s*\[(.*?)\]", re.S)
STRING = re.compile(r'"([^"\n]*)"')
COMPARES = re.compile(r"\b(?:GoldenImage|expectImage|PreviewDrawing|PreviewBoard|goldens:)")
# A preview's comparison (`PreviewDrawing`): with its folder, or with none
# given, where that is previews/.
PREVIEWS = re.compile(r'\b(?:verify|failure)\(\s*(?:goldens:\s*"([^"\\\n]*)"|(?=\)|tolerance:))')
# The start of a string, to where it interpolates or ends.
NAMED = re.compile(r'"(?:tests/golden/)?([\w-]+/[^"\\\n]*)("?)')


def reaches(manifest):
    """Each reach: the patterns of the files it is of, and of the tests it
    selects, none or an empty list for one that selects every test."""
    # Where things are is told by the code alone, and the names are read from
    # the same places of the text that has its strings.
    code = code_of(manifest)
    text = without_comments(manifest)
    found = []
    for reach in REACH.finditer(code):
        fields = {field[1]: STRING.findall(text[field.start(2) : field.end(2)]) for field in FIELD.finditer(code, *reach.span(1))}
        found.append((fields.get("code", []), fields.get("tests")))
    return found


GLOB = re.compile(r"\*\*/|\*\*|\*|\?|\[[!^]?\]?[^\]]*\]|[{},]|[^*?\[{},]+|.")


@functools.lru_cache(maxsize=None)
def compiled(pattern):
    """A pattern of a manifest as a regular expression, by the rules of Sable's
    FileGlob: '*' and '?' stop at a '/' and '**' does not, one with no '/'
    but at its end is a name at any depth, and one that matches a folder
    matches all in it."""
    trimmed = pattern.rstrip("/")
    text = trimmed.lstrip("/") if "/" in trimmed else f"**/{trimmed}"
    made, depth = "", 0
    for part in GLOB.findall(text):
        if part == "**/":
            made += "(?:.*/)?"
        elif part == "**":
            made += ".*"
        elif part in "*?":
            made += {"*": "[^/]*", "?": "[^/]"}[part]
        elif part[0] == "[" and len(part) > 1:
            made += "(?!/)[" + ("^" if part[1] in "!^" else "") + part[1:-1].lstrip("!^").replace("\\", "\\\\").replace("[", "\\[") + "]"
        elif part == "{":
            made, depth = made + "(?:", depth + 1
        elif part == "}" and depth:
            made, depth = made + ")", depth - 1
        elif part == "," and depth:
            made += "|"
        else:
            made += re.escape(part)
    return re.compile(f"(?:{made})(?:/.*)?")


def matches(patterns, path):
    return any(compiled(pattern).fullmatch(path) for pattern in patterns)


def selects(reach, golden, test):
    code, tests = reach
    return matches(code, f"tests/golden/{golden}") and (not tests or matches(tests, test))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("root", metavar="ROOT", nargs="?", default=".", help="the repository's root; the current folder where there is none")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if not (root / "package.sb").is_file():
        print(f"check-golden-reaches.py: {root} has no package.sb: run it from the repository's root, or name that", file=sys.stderr)
        return 2
    listed = reaches((root / "package.sb").read_text(encoding="utf-8"))
    golden = root / "tests" / "golden"
    goldens = [path.relative_to(golden).as_posix() for path in sorted(golden.rglob("*.png"))]

    failures = 0
    for path in sorted((root / "tests").rglob("*.sb")):
        text = without_comments(path.read_text(encoding="utf-8"))
        if not COMPARES.search(text):
            continue
        test = path.relative_to(root).as_posix()
        missing = {}
        named = [(found.start(), found[1], found[2]) for found in NAMED.finditer(text)]
        # A preview's golden is in the folder itself.
        named += [(found.start(), (found[1] or "previews") + "/", None) for found in PREVIEWS.finditer(text)]
        for at, start, end in named:
            # A whole name is that golden's, and the start of one of each that
            # begins so: which of them, the string does not say, so one that
            # is covered is enough for its folder.
            begun = [name for name in goldens if name.startswith(start) and (end is not None or "/" not in name[len(start) :])]
            if end and f"{start}.png" in begun:
                begun = [f"{start}.png"]
            covered = {name.rpartition("/")[0] for name in begun if any(selects(reach, name, test) for reach in listed)}
            for folder in {name.rpartition("/")[0]: None for name in begun}:
                if folder not in covered:
                    missing.setdefault(f"tests/golden/{folder}/", text.count("\n", 0, at) + 1)
        for folder, line in missing.items():
            failures += 1
            print(f"{test}:{line}: compares a golden of {folder}, and no reach of that folder in package.sb names the file")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
