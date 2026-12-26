#!/usr/bin/env python3
"""Measure the inline-layout fixtures in Chrome and write their geometry (#230).

`measure.html` beside this script builds each fixture — a paragraph of text
leaves, mixed directions, `unicode-bidi` values and blocks inside spans, in
the test fonts under `tests/fonts` — and prints every box's rectangles. This
script serves the repository's root on a loopback port, opens the page in
headless Chrome, and writes what it printed to `tests/Layout/InlineChromeCases.tsv`
(or `--out`), which `InlineConformanceTests` reads and lays out again.
`--page vertical` measures `vertical.html` instead, the fixtures of vertical
text (#369), into `tests/Layout/VerticalChromeCases.tsv`, for `VerticalTextConformanceTests`.

Nothing is downloaded: the page and its fixtures are ours, and Chrome is the
one on the machine (`--chrome`, `CHROME`, or the usual install paths). The
output is small and committed, unlike the other suites' data, because no CI
runner has the browser to make it.

    python3 -I tools/conformance/inline/measure.py [--page vertical] [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import html
import http.server
import os
import re
import shutil
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "painting"))
from shadows import run_chrome  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
# Each page's file, and the device pixel ratio it is measured at: what the
# file says in its header, and what its tests lay the fixtures out on.
PAGES = {"measure": ("InlineChromeCases.tsv", 2), "vertical": ("VerticalChromeCases.tsv", 1)}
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
    parser.add_argument("--page", choices=sorted(PAGES), default="measure", help="the page of fixtures beside this script")
    parser.add_argument("--out", help="the file to write, by default the page's own under tests/")
    args = parser.parse_args()
    args.out = args.out or os.path.join(ROOT, "tests", "Layout", PAGES[args.page][0])

    chrome = find_chrome(args.chrome)
    if chrome is None:
        sys.exit("no Chrome found: pass --chrome PATH or set CHROME")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/tools/conformance/inline/%s.html" % (server.server_address[1], args.page)
    try:
        # The page measures once its fonts have loaded; the budget is for
        # that, and --dump-dom prints the document once it is spent.
        dom = run_chrome(
            [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
             "--force-device-scale-factor=%d" % PAGES[args.page][1], "--virtual-time-budget=10000", "--dump-dom", url]
        )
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
