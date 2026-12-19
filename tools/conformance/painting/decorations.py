#!/usr/bin/env python3
"""Measure where Chrome draws text decorations, as references for TextDecorationTests (#344).

`decorations.html` beside this script draws each fixture — a run of text in
one of the test fonts, its glyphs transparent and its decoration black — on
a band of its own, and prints each band's baseline. This script serves the
repository's root on a loopback port, has headless Chrome print the page's
DOM (for the baselines) and screenshot it at ten device pixels to a CSS
pixel (for the lines, so that Chrome's snapping to device pixels hides
little of where it means them to be), finds the black rows of each band,
and writes, for each fixture, the line's top and bottom from the baseline
in CSS pixels to a tenth, down positive, to tests/Text/DecorationChromeCases.tsv
(or `--out`).

Nothing is downloaded: the page and its fixtures are ours, and Chrome is the
one on the machine (see shadows.py for where it is looked for). The output
is small and committed, because no CI runner has the browser to make it.

    python3 -I tools/conformance/painting/decorations.py [--chrome PATH] [--out PATH]

Python 3's standard library alone.
"""

import argparse
import html
import http.server
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shadows import Quiet, ROOT, find_chrome  # noqa: E402

PAGE = "tools/conformance/painting/decorations.html"
BAND = 80
WIDTH = 300
SCALE = 10


def run(chrome, args, scale=1):
    return subprocess.run(
        [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         "--hide-scrollbars", "--force-device-scale-factor=%d" % scale, "--force-color-profile=srgb",
         "--default-background-color=ffffffff", "--virtual-time-budget=10000"] + args,
        check=True, capture_output=True, text=True, timeout=120,
    ).stdout


def read_png(path):
    """The rows of an 8-bit RGB or RGBA PNG, each a list of grey levels."""
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    at, idat, width, height, kind = 8, b"", 0, 0, 0
    while at < len(data):
        length, tag = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + length]
        if tag == b"IHDR":
            width, height, depth, kind, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert depth == 8 and kind in (2, 6) and interlace == 0, "an 8-bit RGB(A) PNG, not interlaced"
        elif tag == b"IDAT":
            idat += body
        at += 12 + length
    raw = zlib.decompress(idat)
    step = 3 if kind == 2 else 4
    stride = width * step
    rows, previous, k = [], bytearray(stride), 0
    for _ in range(height):
        kind_of_filter = raw[k]
        line = bytearray(raw[k + 1:k + 1 + stride])
        k += 1 + stride
        for i in range(stride):
            left = line[i - step] if i >= step else 0
            up = previous[i]
            corner = previous[i - step] if i >= step else 0
            if kind_of_filter == 1:
                line[i] = (line[i] + left) & 255
            elif kind_of_filter == 2:
                line[i] = (line[i] + up) & 255
            elif kind_of_filter == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif kind_of_filter == 4:
                p = left + up - corner
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - corner)
                line[i] = (line[i] + (left if pa <= pb and pa <= pc else up if pb <= pc else corner)) & 255
        rows.append([line[x * step] for x in range(width)])
        previous = line
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="the Chrome or Chromium executable")
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "Text", "DecorationChromeCases.tsv"))
    args = parser.parse_args()

    chrome = find_chrome(args.chrome)
    if chrome is None:
        sys.exit("no Chrome found: pass --chrome PATH or set CHROME")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/%s" % (server.server_address[1], PAGE)
    try:
        dom = run(chrome, ["--dump-dom", url], SCALE)
        match = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
        if match is None or not match.group(1).startswith("#"):
            sys.exit("the page printed no baselines")
        fixtures = [line.split("\t") for line in html.unescape(match.group(1)).splitlines()[1:]]
        with tempfile.TemporaryDirectory() as scratch:
            shot = os.path.join(scratch, "decorations.png")
            run(chrome, ["--window-size=%d,%d" % (WIDTH, BAND * len(fixtures)), "--screenshot=" + shot, url], SCALE)
            rows = read_png(shot)
    finally:
        server.shutdown()

    out = [
        "# Where Chrome draws the decorations of tools/conformance/painting/decorations.html (#344).",
        "# Measured by decorations.py with %s; do not edit." % os.path.basename(chrome),
        "# top and bottom: the first and last device rows more than half black at the run's middle, at %d device pixels to a CSS pixel, in CSS pixels from the baseline, down positive." % SCALE,
        "# font\tsize\tline\tstyle\tthickness\toffset\ttop\tbottom",
    ]
    middle = (10 + 20) * SCALE
    for k, fixture in enumerate(fixtures):
        font, size, line, style, thickness, offset, baseline = fixture
        inked = [y for y in range(BAND * SCALE) if rows[k * BAND * SCALE + y][middle] < 128]
        if not inked:
            sys.exit("no line drawn for %s" % "\t".join(fixture))
        base = float(baseline)
        top = round(inked[0] / SCALE - base, 1)
        bottom = round((inked[-1] + 1) / SCALE - base, 1)
        out.append("\t".join([font, size, line, style, thickness, offset, "%g" % top, "%g" % bottom]))

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print("wrote %d fixtures to %s with %s" % (len(fixtures), os.path.relpath(args.out, ROOT), chrome))


if __name__ == "__main__":
    main()
