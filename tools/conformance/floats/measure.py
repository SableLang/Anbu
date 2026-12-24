#!/usr/bin/env python3
"""Measure the lines of a block's own text beside floats in Chrome, as references for FloatLinesTests.

`float-lines.html` beside this script lays out each fixture — floats, and a
block with text after them — in the test fonts, and prints the block's
border box and the rectangle of each line of its text. This serves the
repository's root on a loopback port, has headless Chrome print the page's
DOM, and writes the rows to tests/FloatLinesCases.tsv (or `--out`).

Nothing is downloaded: the page and its fonts are ours, and Chrome is the
one on the machine (see ../painting/shadows.py for where it is looked for).
The output is small and committed, as no CI runner has the browser to make it.

    python3 -I tools/conformance/floats/measure.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import html
import http.server
import os
import re
import subprocess
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "painting"))
from shadows import Quiet, ROOT, find_chrome  # noqa: E402

PAGE = "tools/conformance/floats/float-lines.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="the Chrome or Chromium executable")
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "FloatLinesCases.tsv"))
    args = parser.parse_args()

    chrome = find_chrome(args.chrome)
    if chrome is None:
        sys.exit("no Chrome found: pass --chrome PATH or set CHROME")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = "http://127.0.0.1:%d/%s" % (server.server_address[1], PAGE)
        printed = subprocess.run([chrome, "--headless", "--disable-gpu", "--virtual-time-budget=8000", "--dump-dom", url], capture_output=True, text=True, timeout=120).stdout
    finally:
        server.shutdown()

    found = re.search(r'<pre id="out">(.*?)</pre>', printed, re.S)
    if not found or not found[1]:
        sys.exit("the page printed nothing")

    agent, base, *rows = html.unescape(found[1]).split("\n")
    with open(args.out, "w", encoding="utf-8") as out:
        out.write("# The lines of a block's text beside floats in Chrome, by tools/conformance/floats/measure.py; do not edit.\n")
        out.write("# Measured by: %s\n" % agent[2:])
        out.write("# name	sheet	before the block	text	its border box	its lines (x,y,w,h)\n")
        out.write("base	%s\n" % base)
        out.write("\n".join(rows) + "\n")

    print("wrote %d fixtures to %s" % (len(rows), os.path.relpath(args.out, ROOT)))


if __name__ == "__main__":
    main()
