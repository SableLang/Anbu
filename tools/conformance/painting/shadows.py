#!/usr/bin/env python3
"""Screenshot the box-shadow scenes in Chrome, as references for BoxShadowTests (#346).

`shadows.html` beside this script draws each scene of `shadowScene` in
tests/Draw/BoxShadowTests.sb with CSS's `box-shadow` (and, for the shadows CSS
has none of, the ones not cut out under their box, a blurred box). This script serves the
repository's root on a loopback port, opens each scene in headless Chrome at
200 by 80 and one device pixel to a CSS pixel, in sRGB, and writes the
screenshot to tests/golden/chrome/<scene>.png (or `--out`), which the tests
compare the software back end with.

Nothing is downloaded: the page and its scenes are ours, and Chrome is the
one on the machine (`--chrome`, `CHROME`, the usual install paths, or a
headless shell Playwright installed). The images are small and committed,
because no CI runner has the browser to make them.

    python3 -I tools/conformance/painting/shadows.py [--chrome PATH] [--out DIR]

Python 3's standard library alone.
"""

import argparse
import glob
import http.server
import os
import shutil
import subprocess
import sys
import threading

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PAGE = "tools/conformance/painting/shadows.html"
SCENES = ["shadow-blur", "shadow-spread", "shadow-radii", "shadow-inset", "shadow-list", "shadow-uncut"]
CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
] + sorted(glob.glob(os.path.expanduser("~/Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")), reverse=True) \
  + sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")), reverse=True)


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


def run_chrome(command):
    """What Chrome printed; where it fails, the script ends with its words."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        sys.exit("%s did not end in 120 seconds" % command[0])
    if done.returncode != 0:
        sys.exit("%s ended with %d:\n%s" % (command[0], done.returncode, (done.stderr or done.stdout).strip()))
    return done.stdout


def shoot(chrome, url, path, width, height):
    run_chrome(
        [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         "--hide-scrollbars", "--force-device-scale-factor=1", "--force-color-profile=srgb",
         "--default-background-color=ffffffff", "--window-size=%d,%d" % (width, height),
         "--virtual-time-budget=2000", "--screenshot=" + path, url]
    )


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
        for scene in SCENES:
            url = "http://127.0.0.1:%d/%s?scene=%s" % (server.server_address[1], PAGE, scene)
            shoot(chrome, url, os.path.join(args.out, scene + ".png"), 200, 80)
    finally:
        server.shutdown()

    print("wrote %d scenes to %s with %s" % (len(SCENES), os.path.relpath(args.out, ROOT), chrome))


if __name__ == "__main__":
    main()
