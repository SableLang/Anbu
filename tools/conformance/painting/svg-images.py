#!/usr/bin/env python3
"""Screenshot the SVG image scene in Chrome, as the reference for SvgImageTests (#375).

`svg-images.html` beside this script draws the document scene of
tests/SvgImageTests.sb: SVGs as <img>s at their natural size, in a box and
by a ratio alone, and as backgrounds sized, placed and repeated. This script
serves the repository's root on a loopback port, opens the page in headless
Chrome at 200 by 80 and one device pixel to a CSS pixel, in sRGB, and writes
the screenshot to tests/golden/chrome/svg-document.png (or `--out`), which
the test compares the software back end with.

Nothing is downloaded: the page and its images are ours, and Chrome is the
one on the machine (see shadows.py for where it is looked for). The image is
small and committed, because no CI runner has the browser to make it.

    python3 -I tools/conformance/painting/svg-images.py [--chrome PATH] [--out DIR]

Python 3's standard library alone.
"""

import argparse
import http.server
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shadows import Quiet, ROOT, find_chrome, shoot  # noqa: E402

PAGE = "tools/conformance/painting/svg-images.html"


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
        url = "http://127.0.0.1:%d/%s" % (server.server_address[1], PAGE)
        shoot(chrome, url, os.path.join(args.out, "svg-document.png"), 200, 80)
    finally:
        server.shutdown()

    print("wrote svg-document to %s with %s" % (os.path.relpath(args.out, ROOT), chrome))


if __name__ == "__main__":
    main()
