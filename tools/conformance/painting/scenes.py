#!/usr/bin/env python3
"""Screenshot the painting scenes in Chrome, as the references the tests compare the software back end with.

Each page beside this script draws the scene of a test of tests/ again, in
the browser; what is in it, and which test it belongs to, is said in the
page. `SCENES` is the table: the picture's name, its page, and its size. This
script serves the repository's root on a loopback port, opens each page in
headless Chrome at one device pixel to a CSS pixel, in sRGB, and writes the
screenshot to tests/golden/chrome/<name>.png (or `--out`), and beside them,
in MEASURED.tsv, which Chrome drew each. With names, it draws those alone.
Nothing is replaced where a page, or a font or picture it asks for, is not
found.

Nothing is downloaded: the pages and their fonts are ours, and Chrome is the
one on the machine (`--chrome`, `CHROME`, the usual install paths, or a
headless shell Playwright installed). The images are small and committed,
because no CI runner has the browser to make them.

    python3 -I tools/conformance/painting/scenes.py [--chrome PATH] [--out DIR] [NAME ...]

Python 3's standard library alone.
"""

import argparse
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(HERE))
import chrome as browser  # noqa: E402

# A new scene is a page beside this and a line here.
SCENES = [
    # picture, page, width, height
    ("background-clip-border-area", "background-clip-border-area.html", 290, 116),
    ("background-clip-text", "background-clip-text.html", 240, 100),
    ("backgrounds", "backgrounds.html", 230, 140),
    ("backgrounds-inline", "backgrounds-inline.html", 260, 60),
    ("css-transforms", "transforms.html", 240, 120),
    ("filters", "filters.html", 230, 140),
    ("inline-boxes", "inline-boxes.html", 480, 220),
    ("outlines", "outlines.html", 240, 100),
    ("paint-order", "paint-order.html", 320, 240),
    ("shadow-blur", "shadows.html?scene=shadow-blur", 200, 80),
    ("shadow-inset", "shadows.html?scene=shadow-inset", 200, 80),
    ("shadow-list", "shadows.html?scene=shadow-list", 200, 80),
    ("shadow-radii", "shadows.html?scene=shadow-radii", 200, 80),
    ("shadow-spread", "shadows.html?scene=shadow-spread", 200, 80),
    ("shadow-uncut", "shadows.html?scene=shadow-uncut", 200, 80),
    ("stacking", "stacking.html", 200, 120),
    ("stroke-widths", "stroke-widths.html", 240, 60),
    ("svg-document", "svg-images.html", 200, 80),
    ("text-shadows", "text-shadows.html", 240, 120),
]
MEASURED = "MEASURED.tsv"
HEADER = [
    "# Which Chrome drew each picture here. Written by tools/conformance/painting/scenes.py; do not edit.",
    "# picture\tpage\tChrome",
]


def record(folder, drawn):
    """Puts the rows of what was drawn in the folder's MEASURED.tsv, and
    keeps those of the other pictures."""
    path = os.path.join(folder, MEASURED)
    rows = {}
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            rows = {line.split("\t")[0]: line for line in f.read().splitlines() if line and not line.startswith("#")}
    rows.update({row[0]: "\t".join(row) for row in drawn})
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(HEADER + [rows[name] for name in sorted(rows)]) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    browser.add_argument(parser)
    parser.add_argument("--out", default=os.path.join(browser.ROOT, "tests", "golden", "chrome"), help="the folder to write (default: %(default)s)")
    parser.add_argument("names", nargs="*", metavar="NAME", help="the pictures to draw (default: all): " + ", ".join(scene[0] for scene in SCENES))
    args = parser.parse_args()
    unknown = sorted(set(args.names) - {scene[0] for scene in SCENES})
    if unknown:
        parser.error("no scene is called " + ", ".join(unknown))
    scenes = [scene for scene in SCENES if not args.names or scene[0] in args.names]

    chrome = browser.find_chrome(args.chrome)
    version = browser.version(chrome)
    with tempfile.TemporaryDirectory() as scratch, browser.Server() as server:
        for name, page, width, height in scenes:
            browser.shoot(chrome, server.url("tools/conformance/painting/" + page), os.path.join(scratch, name + ".png"), width, height)
        server.check()
        os.makedirs(args.out, exist_ok=True)
        for name, *_ in scenes:
            shutil.copyfile(os.path.join(scratch, name + ".png"), os.path.join(args.out, name + ".png"))
    record(args.out, [(name, page, version) for name, page, *_ in scenes])

    print("wrote %s to %s with %s (%s)" % (", ".join(scene[0] for scene in scenes), os.path.relpath(args.out, browser.ROOT), version, chrome))


if __name__ == "__main__":
    main()
