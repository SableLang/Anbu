#!/usr/bin/env python3
"""Measure the inline-layout fixtures in Chrome and write their geometry (#230).

`measure.html` beside this script builds each fixture — a paragraph of text
leaves, mixed directions, `unicode-bidi` values and blocks inside spans, in
the test fonts under `tests/fonts` — and prints every box's rectangles. This
script serves the repository's root on a loopback port, opens the page in
headless Chrome, and writes what it printed to `tests/InlineChromeCases.tsv`
(or `--out`), which `InlineConformanceTests` reads and lays out again.

Nothing is downloaded: the page and its fixtures are ours, and Chrome is the
one on the machine (`--chrome`, `CHROME`, or the usual install paths). The
output is small and committed, unlike the other suites' data, because no CI
runner has the browser to make it.

    python3 -I tools/conformance/inline/measure.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import html
import http.server
import os
import re
import shutil
import subprocess
import sys
import threading

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PAGE = "tools/conformance/inline/measure.html"
CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
]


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


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="the Chrome or Chromium executable")
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "InlineChromeCases.tsv"))
    args = parser.parse_args()

    chrome = find_chrome(args.chrome)
    if chrome is None:
        sys.exit("no Chrome found: pass --chrome PATH or set CHROME")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/%s" % (server.server_address[1], PAGE)
    try:
        # The page measures once its fonts have loaded; the budget is for
        # that, and --dump-dom prints the document once it is spent.
        dom = subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
             "--virtual-time-budget=10000", "--dump-dom", url],
            check=True, capture_output=True, text=True, timeout=120,
        ).stdout
    finally:
        server.shutdown()

    match = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    if match is None or not match.group(1).startswith("#"):
        sys.exit("the page printed no measurements: " + (match.group(1)[:200] if match else dom[:200]))

    text = html.unescape(match.group(1))
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    cases = sum(1 for line in text.splitlines() if line.startswith("case\t"))
    print("wrote %d fixtures to %s with %s" % (cases, os.path.relpath(args.out, ROOT), chrome))


if __name__ == "__main__":
    main()
