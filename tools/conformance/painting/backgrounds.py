#!/usr/bin/env python3
"""Screenshot the background scenes in Chrome, as the references for BackgroundGradientTests and BackgroundLayerTests (#380).

`backgrounds.html` beside this script draws the scene of
tests/BackgroundGradientTests.sb: fifteen boxes of linear, radial and conic
gradients and their repeating forms, a transition hint, oklab, a rounded
padding-box clip, a three-value position and a fixed attachment;
`backgrounds-inline.html` the inline scene of tests/BackgroundLayerTests.sb,
a span's gradient across the lines it is broken into, sliced and cloned,
in tests/fonts/TestMono.ttf; and `background-clip-border-area.html` its
scene of backgrounds drawn where the border is. This script serves the repository's root on
a loopback port, opens each page in headless Chrome at one device pixel to
a CSS pixel, in sRGB, and writes the screenshots to
tests/golden/chrome/backgrounds.png, backgrounds-inline.png and
background-clip-border-area.png (or `--out`), which the tests compare the software back end with.

Nothing is downloaded: the pages and the font are ours, and Chrome is the
one on the machine (see shadows.py for where it is looked for). The images
are small and committed, because no CI runner has the browser to make them.

    python3 -I tools/conformance/painting/backgrounds.py [--chrome PATH] [--out DIR]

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
    ("tools/conformance/painting/backgrounds.html", "backgrounds", 230, 140),
    ("tools/conformance/painting/backgrounds-inline.html", "backgrounds-inline", 260, 60),
    ("tools/conformance/painting/background-clip-border-area.html", "background-clip-border-area", 290, 116),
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

    print("wrote %s to %s with %s" % (", ".join(page[1] for page in PAGES), os.path.relpath(args.out, ROOT), chrome))


if __name__ == "__main__":
    main()
