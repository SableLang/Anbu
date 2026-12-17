#!/usr/bin/env python3
"""Fails when a type's property key is not in its `declareProperties(into:)`.

    python3 -I tools/check-declared-properties.py [ROOT]

Sable makes a library's `static let` the first time something reads it
(Rikarin/Sable#1143), and an `ElementProperty` key is found by its name only
once it is made. So each element type in src/ lists its own keys in
`declareProperties(into:)`, and one left out would be missing in a program
that uses Anbu while every test in this package, whose statics are made at the
start, passes. For every `static let ... ElementProperty<` this looks for
`Type.key` in the `declareProperties` of the same file. Exit status 1 when one
is missing, 0 when none is. Goes with the workaround: SableLang/Anbu#534.
"""

import pathlib
import re
import sys

TYPE = re.compile(r"^(?:[a-z]+ )*(?:class|struct|enum|extension) ([A-Z][A-Za-z0-9_]*)")
KEY = re.compile(r"^\s+(?:[a-z]+ )*static let (\w+)\b.*\bElementProperty<")
LIST = re.compile(r"\bfn declareProperties\(into keys.*?^    \}", re.S | re.M)


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    missing = 0
    for path in sorted((root / "src").rglob("*.sb")):
        text = path.read_text(encoding="utf-8")
        listed = " ".join(LIST.findall(text))
        owner = None
        for number, line in enumerate(text.splitlines(), start=1):
            found = TYPE.match(line)
            if found:
                owner = found.group(1)
            key = KEY.match(line)
            if not key or line.lstrip().startswith("//"):
                continue
            if not re.search(rf"\b{owner}\.{key.group(1)}\b", listed):
                missing += 1
                print(
                    f"{path.relative_to(root).as_posix()}:{number}: '{owner}.{key.group(1)}' "
                    f"is not in {owner}'s declareProperties(into:)"
                )
    if missing:
        print(f"{missing} property key(s) would not be found by name in a program")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
