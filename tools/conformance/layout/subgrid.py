#!/usr/bin/env python3
"""Measure the subgrid fixtures in Chrome and write them as layout cases (#402).

`subgrid.html` beside this script holds each fixture: subgrids in every
writing mode and direction, with the edges, gutters, names, baselines and
automatic repetitions no check-layout test of web-platform-tests covers.
The `grid-` ones have no subgrid: ordinary grids that comparing random ones
with Chrome found laid out otherwise (#506 to #510).
This script opens the page in headless Chrome, reads each fixture's markup
the way `fetch.py` reads web-platform-tests' (the same converter, so the
same shape), takes the boxes Chrome gave it as what is expected, and writes
both to `tests/Layout/SubgridChromeCases.json` (or `--out`), which
`LayoutConformanceTests` lays out.

Nothing is downloaded: the page is ours, and Chrome is the one on the
machine (`--chrome`, `CHROME`, or the usual install paths). The output is
committed, unlike the other suites' data, because no CI runner has the
browser to make it.

    python3 -I tools/conformance/layout/subgrid.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PAGE = os.path.join(HERE, "subgrid.html")
CASE_WIDTH = 600.0
CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
]


def load_converter():
    # `python3 -I` leaves the script's directory off the path.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("fetch", os.path.join(HERE, "fetch.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_chrome(given):
    for candidate in [given, os.environ.get("CHROME")] + CANDIDATES:
        if not candidate:
            continue
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
        found = shutil.which(candidate)
        if found:
            return found
    return None


def brief(node, defaults):
    """A node without what every one says: the file says that once."""
    node["style"] = {key: value for key, value in node["style"].items() if defaults.get(key) != value}
    for child in node.get("children", []):
        brief(child, defaults)
    return node


def without_twins(element):
    """Drops what only the page reads: the twins' names for their boxes."""
    element.attrs.pop("data-box", None)
    for child in element.children:
        without_twins(child)


def rounded(box):
    """A box to a thousandth: Chrome's 1/64 of a pixel and no more."""
    kept = {key: round(value, 3) for key, value in box.items() if key != "children"}
    if box.get("children"):
        kept["children"] = [rounded(child) for child in box["children"]]
    return kept


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="the Chrome or Chromium executable")
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "Layout", "SubgridChromeCases.json"))
    args = parser.parse_args()

    chrome = find_chrome(args.chrome)
    if chrome is None:
        sys.exit("no Chrome found: pass --chrome PATH or set CHROME")

    dom = subprocess.run(
        [chrome, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         "--window-size=800,600", "--dump-dom", "file://" + PAGE],
        check=True, capture_output=True, text=True, timeout=120,
    ).stdout
    match = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    if match is None:
        sys.exit("the page printed no measurements: " + dom[:200])
    measured = json.loads(html.unescape(match.group(1)))

    fetch = load_converter()
    with open(PAGE, encoding="utf-8") as f:
        document = fetch.WptDocument()
        document.feed(f.read())
        document.close()

    root_style = dict(fetch.WPT_DEFAULTS)
    root_style["width"] = fetch.point(CASE_WIDTH)
    parent = (root_style, fetch.WPT_NO_BORDER, "ltr", False, None, "horizontal-tb")
    lines = []
    for element in document.body.children:
        if element.attrs.get("class") != "case":
            continue
        name = element.attrs["id"]
        without_twins(element)
        features = {"block", "no-rounding"}
        font = (16.0, "serif", "0")
        children = [
            fetch.wpt_node(child, [], parent, features, ("box", fetch.WPT_NO_BORDER), font)[0]
            for child in element.children
        ]
        case = {
            "name": name,
            "direction": "ltr",
            "features": sorted(features),
            "viewport": {"width": 800, "height": 600},
            "root": brief({"style": dict(root_style), "children": children}, fetch.WPT_DEFAULTS),
            "expected": {"children": [rounded(box) for box in measured["cases"][name]]},
        }
        lines.append(json.dumps(case, separators=(",", ":")))

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write('{"suite":"subgrid","source":"tools/conformance/layout/subgrid.html","agent":%s,\n"defaults":%s,\n"cases":[\n'
                % (json.dumps(measured["agent"]), json.dumps(fetch.WPT_DEFAULTS, separators=(",", ":"))))
        f.write(",\n".join(lines))
        f.write("\n]}\n")
    print("wrote %d fixtures to %s with %s" % (len(lines), os.path.relpath(args.out, ROOT), chrome))


if __name__ == "__main__":
    main()
