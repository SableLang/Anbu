#!/usr/bin/env python3
"""Fails when a type declared in another type's file is used from elsewhere.

    python3 -I tools/check-type-files.py [ROOT]

AGENTS.md: one public type per file, named after it. A private type that
serves only the type of its file may stay in that file; the moment it is
used elsewhere it gets its own file. This checks the second half: for every
top-level type in src/ that is not the one its file is named after, it looks
for the type's name in every other .sb file of the repository (src, tests,
benches, examples, fuzz), comments left out, and lists each file that names
it. Exit status 1 when there is any, 0 when there is none.

What it cannot see is a use that never names the type: another file passing
`.Class` where a function of the type's file takes the enum, or matching on
a property whose type it is. Those are found by reading, as #332 found
`StyleChangeKind`'s; the check keeps the named ones from coming back.
"""

import pathlib
import re
import sys

DECLARATION = re.compile(
    r"^(?:[a-z]+ )*(?:struct|class|enum|protocol|typealias|union|actor) ([A-Z][A-Za-z0-9_]*)"
)

SEARCHED = ["src", "tests", "benches", "examples", "fuzz"]


def code_of(path):
    """The file's text with its line comments blanked out, line by line."""
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        at = line.find("//")
        lines.append(line if at < 0 else line[:at])
    return lines


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    files = sorted(
        path
        for folder in SEARCHED
        if (root / folder).is_dir()
        for path in (root / folder).rglob("*.sb")
        if "target" not in path.relative_to(root).parts
    )
    code = {path: code_of(path) for path in files}

    secondary = []
    for path in files:
        if path.relative_to(root).parts[0] != "src":
            continue
        for number, line in enumerate(code[path], start=1):
            found = DECLARATION.match(line)
            if found and found.group(1) != path.stem:
                secondary.append((found.group(1), path, number))

    failures = 0
    for name, home, number in secondary:
        word = re.compile(r"\b" + re.escape(name) + r"\b")
        users = [
            path.relative_to(root).as_posix()
            for path in files
            if path != home and any(word.search(line) for line in code[path])
        ]
        if users:
            failures += 1
            print(
                f"{home.relative_to(root).as_posix()}:{number}: '{name}' is used from "
                f"{', '.join(users)}; give it a file of its own, {name}.sb"
            )

    if failures:
        print(f"{failures} type(s) declared in another type's file are used elsewhere")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
