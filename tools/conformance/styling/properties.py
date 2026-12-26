#!/usr/bin/env python3
"""Write every CSS property's name, as the W3C's index of them has it, to
tests/Styling/CssProperties.txt, which PropertySupportTests reads to tell a property
a reader names from a keyword it interns (#412).

    python3 -I tools/conformance/styling/properties.py
    python3 -I tools/conformance/styling/properties.py --out tests/Styling/CssProperties.txt

It downloads https://www.w3.org/Style/CSS/all-properties.en.json, the
index the CSS Working Group keeps of every property in every module, and
reads it as JSON: nothing in it is run. The names are written one a line,
sorted, each once, under a comment saying where they came from and how
many there are. The file is committed: it is ours to read, a few kilobytes,
and changes only when a module adds a property.
"""

import argparse
import json
import pathlib
import sys
import urllib.request

SOURCE = "https://www.w3.org/Style/CSS/all-properties.en.json"


def main():
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = pathlib.Path(__file__).resolve().parents[3]
    arguments.add_argument("--out", default=str(root / "tests/Styling/CssProperties.txt"), help="default: %(default)s")
    options = arguments.parse_args()
    with urllib.request.urlopen(SOURCE, timeout=60) as response:
        index = json.load(response)

    names = sorted({entry["property"] for entry in index if isinstance(entry.get("property"), str)})
    names = [name for name in names if name and all(c.isalnum() or c == "-" for c in name)]
    with open(options.out, "w", encoding="utf-8", newline="\n") as out:
        out.write(f"# Every CSS property, from {SOURCE}\n")
        out.write(f"# ({len(names)} of them), by tools/conformance/styling/properties.py.\n")
        for name in names:
            out.write(name + "\n")

    print(f"wrote {len(names)} property names from {SOURCE} to {options.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
