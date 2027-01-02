#!/usr/bin/env python3
"""Measure the lines of a block's own text beside floats in Chrome, as references for FloatLinesTests.

`float-lines.html` beside this script lays out each fixture — floats, and a
block with text after them — in the test fonts, and prints the block's
border box and the rectangle of each line of its text. This serves the
repository's root on a loopback port, has headless Chrome print the page's
DOM, and writes the rows to tests/FloatLinesCases.tsv (or `--out`).

Nothing is downloaded: the page and its fonts are ours, and Chrome is the
one on the machine (see ../chrome.py for where it is looked for).
The output is small and committed, as no CI runner has the browser to make it.

    python3 -I tools/conformance/floats/measure.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chrome as browser  # noqa: E402

PAGE = "tools/conformance/floats/float-lines.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    browser.add_argument(parser)
    parser.add_argument("--out", default=os.path.join(browser.ROOT, "tests", "FloatLinesCases.tsv"), help="the file to write (default: %(default)s)")
    args = parser.parse_args()

    chrome = browser.find_chrome(args.chrome)
    with browser.Server() as server:
        dom = browser.run_chrome([chrome, "--headless", "--disable-gpu", "--virtual-time-budget=8000", "--dump-dom", server.url(PAGE)])
        server.check()
    printed = browser.printed(dom, "#")

    agent, base, *rows = printed.split("\n")
    with open(args.out, "w", encoding="utf-8") as out:
        out.write("# The lines of a block's text beside floats in Chrome, by tools/conformance/floats/measure.py; do not edit.\n")
        out.write("# Measured by: %s\n" % agent[2:])
        out.write("# name	sheet	before the block	text	its border box	its lines (x,y,w,h)\n")
        out.write("base	%s\n" % base)
        out.write("\n".join(rows) + "\n")

    print("wrote %d fixtures to %s" % (len(rows), os.path.relpath(args.out, browser.ROOT)))


if __name__ == "__main__":
    main()
