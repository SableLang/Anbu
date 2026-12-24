#!/usr/bin/env python3
"""Screenshot the filter, text-shadow, background-clip, stroke-width, outline, inline box and paint order scenes in Chrome, as the references for FilterEffectsTests, TextShadowTests, BackgroundClipTextTests, StrokeWidthTests, OutlineTests, InlineBoxTests and PaintOrderTests (#394, #387, #390, #389, #409).

Each page beside this script draws the scene of its test: `filters.html`
FilterEffectsTests' boxes, one for each filter function and three
backdrops; `text-shadows.html` TextShadowTests' shadowed labels;
`background-clip-text.html` BackgroundClipTextTests' backgrounds drawn
through their text; `stroke-widths.html` StrokeWidthTests' icons, their
paths' widths overridden by CSS; `outlines.html` OutlineTests' outlined
boxes; `inline-boxes.html` InlineBoxTests' spans on several lines;
`paint-order.html` PaintOrderTests' boxes over blocks. This script serves
the repository's root on a loopback port, opens each page in headless
Chrome at one device pixel to a CSS pixel, in sRGB, and writes the screenshots to tests/golden/chrome/<name>.png (or
`--out`), which the tests compare the software back end with.

Nothing is downloaded: the pages and their fonts are ours, and Chrome is
the one on the machine (see shadows.py for where it is looked for). The
images are small and committed, because no CI runner has the browser to
make them.

    python3 -I tools/conformance/painting/filters.py [--chrome PATH] [--out DIR]

Python 3's standard library alone.
"""

import argparse
import http.server
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shadows import Quiet, ROOT, find_chrome, shoot  # noqa: E402

PAGES = [
    ("tools/conformance/painting/filters.html", "filters", 230, 140),
    ("tools/conformance/painting/text-shadows.html", "text-shadows", 240, 120),
    ("tools/conformance/painting/background-clip-text.html", "background-clip-text", 240, 100),
    ("tools/conformance/painting/stroke-widths.html", "stroke-widths", 240, 60),
    ("tools/conformance/painting/outlines.html", "outlines", 240, 100),
    ("tools/conformance/painting/inline-boxes.html", "inline-boxes", 480, 220),
    ("tools/conformance/painting/paint-order.html", "paint-order", 320, 240),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="the Chrome or Chromium executable")
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "golden", "chrome"))
    args = parser.parse_args()

    chrome = find_chrome(args.chrome)
    if chrome is None:
        sys.exit("no Chrome found: pass --chrome PATH or set CHROME")

    os.makedirs(args.out, exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for page, name, width, height in PAGES:
            url = "http://127.0.0.1:%d/%s" % (server.server_address[1], page)
            shoot(chrome, url, os.path.join(args.out, name + ".png"), width, height)
    finally:
        server.shutdown()

    print("wrote %s to %s with %s" % (", ".join(name for _, name, _, _ in PAGES), os.path.relpath(args.out, ROOT), chrome))


if __name__ == "__main__":
    main()
