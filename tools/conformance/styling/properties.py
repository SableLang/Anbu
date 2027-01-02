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

The download goes through `download.fetch`, which sends the generic client
name and tries again when the server is busy or the connection breaks. The
answer is checked before anything is written: one that is not JSON, is not a
list of properties or names 500 or fewer of them ends the run with one line,
and the old file stays. A good answer replaces the file through
`download.replace`, whole or not at all.
"""

import argparse
import json
import pathlib
import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent))
import download  # noqa: E402 (tools/conformance/download.py)

SOURCE = "https://www.w3.org/Style/CSS/all-properties.en.json"

# PropertySupportTests requires more than this many names.
LEAST = 500


def names_of(index):
    """The property names of a W3C index, sorted and each once, without the
    ones that are not a plain name; `ValueError` where the answer is no index."""
    if not isinstance(index, list) or not all(isinstance(entry, dict) for entry in index):
        raise ValueError("the answer is not a list of properties")
    names = sorted({entry["property"] for entry in index if isinstance(entry.get("property"), str)})
    return [name for name in names if name and all(c.isalnum() or c == "-" for c in name)]


def main(argv=None):
    arguments = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    root = pathlib.Path(__file__).resolve().parents[3]
    arguments.add_argument("--out", default=str(root / "tests/Styling/CssProperties.txt"), help="the file to write (default: %(default)s)")
    options = arguments.parse_args(argv)
    data = download.fetch(SOURCE)
    try:
        names = names_of(json.loads(data.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError) as why:
        sys.exit(f"{SOURCE}: the answer is not JSON: {why}")
    except ValueError as why:
        sys.exit(f"{SOURCE}: {why}")
    if len(names) <= LEAST:
        sys.exit(f"{SOURCE}: the answer names {len(names)} properties, more than {LEAST} were expected")

    lines = [
        f"# Every CSS property, from {SOURCE}\n",
        f"# ({len(names)} of them), by tools/conformance/styling/properties.py.\n",
        *(name + "\n" for name in names),
    ]
    download.replace(options.out, "".join(lines).encode("utf-8"))
    print(f"wrote {len(names)} property names from {SOURCE} to {options.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
