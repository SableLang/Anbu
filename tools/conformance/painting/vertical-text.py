#!/usr/bin/env python3
"""Measure where Chrome draws vertical text, as references for VerticalTextTests (#369).

`vertical-text.html` beside this script draws each fixture — a run of one
vertical line, its glyphs or its decoration black — on a band of its own,
and prints each run's content area. As decorations.py does, this serves the
repository's root on a loopback port, has headless Chrome print the page's
DOM and screenshot it at ten device pixels to a CSS pixel, finds the black
pixels of each band, and writes their left, top, right and bottom from the
content area's top left corner, in CSS pixels to a tenth, to
tests/Text/VerticalInkChromeCases.tsv (or `--out`).

Nothing is downloaded: the page and its fixtures are ours, and Chrome is the
one on the machine (see ../chrome.py for where it is looked for).

    python3 -I tools/conformance/painting/vertical-text.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path += [HERE, os.path.dirname(HERE)]
import chrome as browser  # noqa: E402
from decorations import SCALE, read_png  # noqa: E402

PAGE = "tools/conformance/painting/vertical-text.html"
BAND = 80
WIDTH = 120


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    browser.add_argument(parser)
    parser.add_argument("--out", default=os.path.join(browser.ROOT, "tests", "Text", "VerticalInkChromeCases.tsv"), help="the file to write (default: %(default)s)")
    args = parser.parse_args()

    chrome = browser.find_chrome(args.chrome)
    version = browser.version(chrome)
    with browser.Server() as server, tempfile.TemporaryDirectory() as scratch:
        url = server.url(PAGE)
        printed = browser.printed(browser.draw(chrome, ["--dump-dom", url], SCALE), "#")
        fixtures = [line.split("\t") for line in printed.splitlines()[1:]]
        shot = os.path.join(scratch, "vertical.png")
        # In parts: a screenshot has a greatest height.
        rows = []
        part = 20
        for first in range(0, len(fixtures), part):
            count = min(part, len(fixtures) - first)
            browser.shoot(chrome, "%s?from=%d" % (url, first), shot, WIDTH, BAND * count, SCALE)
            server.check()
            rows += read_png(shot)[:BAND * count * SCALE]

    out = [
        "# Where Chrome draws the vertical text of tools/conformance/painting/vertical-text.html (#369).",
        "# Measured by vertical-text.py with %s at %d device pixels to a CSS pixel; do not edit." % (version, SCALE),
        "# ink: the left, top, right and bottom of the pixels more than half black, in CSS pixels from the run's content area.",
        "# mode\torientation\tfont\tsize\ttext\tline\toffset\twidth\theight\tink",
    ]
    for k, fixture in enumerate(fixtures):
        left, top, width, height = (float(v) for v in fixture[7:])
        band = rows[k * BAND * SCALE:(k + 1) * BAND * SCALE]
        inked = [y for y, row in enumerate(band) if min(row) < 128]
        if not inked:
            sys.exit("nothing drawn for %s" % "\t".join(fixture))
        across = [x for x in range(WIDTH * SCALE) if any(band[y][x] < 128 for y in inked)]
        ink = (across[0] / SCALE - left, inked[0] / SCALE - top,
               (across[-1] + 1) / SCALE - left, (inked[-1] + 1) / SCALE - top)
        out.append("\t".join(fixture[:7] + ["%g" % width, "%g" % round(height, 3), ",".join("%g" % round(v, 1) for v in ink)]))

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print("wrote %d fixtures to %s with %s (%s)" % (len(fixtures), os.path.relpath(args.out, browser.ROOT), version, chrome))


if __name__ == "__main__":
    main()
