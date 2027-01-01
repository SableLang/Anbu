#!/usr/bin/env python3
"""Fails when a test compares a golden whose folder's reach does not name it.

    python3 -I tools/check-golden-reaches.py [ROOT]

`sable test --affected` runs, for a change to a golden, the tests that
package.sb's reaches name for its folder. One left out there is not run when
its golden changes, and nothing says so, as the file is mapped by the others.
This looks in each file of tests/ that compares images (`GoldenImage`,
`expectImage`) for the strings that begin the name of a golden there is, as
"draw/paths" and "charts/\\(name)" do, and lists the folders of tests/golden/
no reach of the file has. Exit status 1 when there is any, 0 when there is
none, 2 for a ROOT with no package.sb.

What it cannot see is a golden whose folder is not in the string that names
it.
"""

import fnmatch
import pathlib
import re
import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parent))

from sable_source import code_of, without_comments

REACH = re.compile(r"TestReach\s*\{(.*?)\}", re.S)
FIELD = re.compile(r"\b(code|tests):\s*\[(.*?)\]", re.S)
STRING = re.compile(r'"([^"\n]*)"')
COMPARES = re.compile(r"\b(?:GoldenImage|expectImage)\b")
# The start of a string, to where it interpolates or ends.
NAMED = re.compile(r'"(?:tests/golden/)?([\w-]+/)([^"\\\n]*)')


def reaches(manifest):
    """Each reach: the files it is of, and the tests it selects, none for
    one that selects every test."""
    # Where things are is told by the code alone, and the names are read from
    # the same places of the text that has its strings.
    code = code_of(manifest)
    text = without_comments(manifest)
    found = []
    for reach in REACH.finditer(code):
        fields = {field[1]: STRING.findall(text[field.start(2) : field.end(2)]) for field in FIELD.finditer(code, *reach.span(1))}
        found.append((fields.get("code", []), fields.get("tests")))
    return found


def covers(pattern, folder):
    return folder.startswith(pattern) if pattern.endswith("/") else fnmatch.fnmatch(folder + "x.png", pattern)


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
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
        for found in NAMED.finditer(text):
            folder = f"tests/golden/{found[1]}"
            if folder in missing or not any(name.startswith(found[1] + found[2]) for name in goldens):
                continue
            if not any(
                (tests is None or test in tests) and any(covers(pattern, folder) for pattern in code)
                for code, tests in listed
            ):
                missing[folder] = text.count("\n", 0, found.start()) + 1
        for folder, line in missing.items():
            failures += 1
            print(f"{test}:{line}: compares a golden of {folder}, and no reach of that folder in package.sb names the file")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
