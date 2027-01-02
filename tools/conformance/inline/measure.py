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
one on the machine (see ../chrome.py for where it is looked for). The
output is small and committed, unlike the other suites' data, because no CI
runner has the browser to make it.

    python3 -I tools/conformance/inline/measure.py [--page vertical] [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chrome as browser  # noqa: E402

# Each page's file, and the device pixel ratio it is measured at: what the
# file says in its header, and what its tests lay the fixtures out on.
PAGES = {"measure": ("InlineChromeCases.tsv", 2), "vertical": ("VerticalChromeCases.tsv", 1)}

def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    browser.add_argument(parser)
    parser.add_argument("--page", choices=sorted(PAGES), default="measure", help="the page of fixtures beside this script")
    parser.add_argument("--out", help="the file to write, by default the page's own under tests/")
    args = parser.parse_args()
    args.out = args.out or os.path.join(browser.ROOT, "tests", "Layout", PAGES[args.page][0])

    chrome = browser.find_chrome(args.chrome)
    with browser.Server() as server:
        # The page measures once its fonts have loaded; the budget is for
        # that, and --dump-dom prints the document once it is spent.
        dom = browser.run_chrome(
            [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
             "--force-device-scale-factor=%d" % PAGES[args.page][1], "--virtual-time-budget=10000", "--dump-dom",
             server.url("tools/conformance/inline/%s.html" % args.page)]
        )
        server.check()

    text = browser.printed(dom, "#")
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    cases = sum(1 for line in text.splitlines() if line.startswith("case\t"))
    print("wrote %d fixtures to %s with %s" % (cases, os.path.relpath(args.out, browser.ROOT), chrome))


if __name__ == "__main__":
    main()
