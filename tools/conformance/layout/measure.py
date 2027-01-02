#!/usr/bin/env python3
"""Measure our own layout fixtures in Chrome and write them as layout cases (#402).

`chrome.html` beside this script holds each fixture, and says what each group
of them is: subgrids in every writing mode and direction, with the edges,
gutters, names, baselines and automatic repetitions no check-layout test of
web-platform-tests covers, and ordinary grids, flex containers, floats and
orthogonal flows, most of them found by comparing random trees with Chrome.
This script opens the page in headless Chrome, reads each fixture's markup
the way `fetch.py` reads web-platform-tests' (the same converter, so the
same shape), takes the boxes Chrome gave it as what is expected, and writes
both to `tests/Layout/LayoutChromeCases.json` (or `--out`), which
`LayoutConformanceTests` lays out.

Nothing is downloaded: the page is ours, and Chrome is the one on the
machine (`--chrome`, `CHROME`, or where `../chrome.py` looks). The output is
committed, unlike the other suites' data, because no CI runner has the
browser to make it.

    python3 -I tools/conformance/layout/measure.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import importlib.util
import json
import os
import pathlib
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chrome as browser  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "chrome.html")
CASE_WIDTH = 600.0


def load_converter():
    # `python3 -I` leaves the script's directory off the path.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("fetch", os.path.join(HERE, "fetch.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    browser.add_argument(parser)
    parser.add_argument("--out", default=os.path.join(browser.ROOT, "tests", "Layout", "LayoutChromeCases.json"), help="the file to write (default: %(default)s)")
    args = parser.parse_args()

    chrome = browser.find_chrome(args.chrome)
    dom = browser.run_chrome(
        [chrome, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         "--window-size=800,600", "--dump-dom", pathlib.Path(PAGE).as_uri()]
    )
    measured = json.loads(browser.printed(dom, "{"))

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
        f.write('{"suite":"chrome","source":"tools/conformance/layout/chrome.html","agent":%s,\n"defaults":%s,\n"cases":[\n'
                % (json.dumps(measured["agent"]), json.dumps(fetch.WPT_DEFAULTS, separators=(",", ":"))))
        f.write(",\n".join(lines))
        f.write("\n]}\n")
    print("wrote %d fixtures to %s with %s" % (len(lines), os.path.relpath(args.out, browser.ROOT), chrome))


if __name__ == "__main__":
    main()
