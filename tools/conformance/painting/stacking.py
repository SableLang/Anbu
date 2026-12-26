#!/usr/bin/env python3
"""Make the pages of tests/PaintOrderCases.tsv, and have Chrome say which box is seen where (#4036, #4038).

Each page is up to nine boxes over one another, made from a seed: positioned
or not, with a `z-index`, an `opacity`, a transform, a clip or a margin below
zero, and, for each other seed, flex containers with an `order` and boxes that
are `display: contents`. A row of the file is the seed, the sheet, the tree
(`a(bc)d`, a letter a box), and the letters seen every eight pixels, a line
of them after each '/', '.' being none.

The pages are drawn side by side on one page, each in a stacking context of
its own that cuts it, in headless Chrome at one device pixel to a CSS pixel.
Nothing is downloaded (see shadows.py for where Chrome is looked for).

    python3 -I tools/conformance/painting/stacking.py [--chrome PATH] [--out FILE] [--count N]

Python 3's standard library alone.
"""

import argparse
import http.server
import os
import random
import struct
import sys
import tempfile
import threading
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shadows import ROOT, find_chrome, shoot  # noqa: E402

NAMES = "abcdefghi"
COLOURS = dict(zip(NAMES, ["e00000", "00c000", "0000e0", "e0c000", "00c0c0", "c000c0", "808080", "ff8040", "204020"]))
WIDTH, HEIGHT, ACROSS = 96, 80, 10


def tree(r, count):
    parents = [None] + [r.choice([None, None] + list(range(max(0, i - 3), i))) for i in range(1, count)]
    kids = {i: [] for i in list(range(count)) + [None]}
    for i, parent in enumerate(parents):
        kids[parent].append(i)
    return parents, kids


def spec(kids, of=None):
    return "".join(NAMES[i] + ("(" + spec(kids, i) + ")" if kids[i] else "") for i in kids[of])


def html(kids, of=None):
    return "".join('<div class="%s">%s</div>' % (NAMES[i], html(kids, i)) for i in kids[of])


def page(seed):
    """The rules of one page, and what is in each box.

    No absolute box is put in a transformed one, which is its containing
    block in CSS: that is another question than what is over what.
    """
    flex = seed % 2 == 1
    r = random.Random(seed)
    count = r.randint(5, 8)
    parents, kids = tree(r, count)
    rules = ["root { display: flex; flex-direction: column }"] if flex else []
    moved = set()
    # The boxes whose children are flex items; a `display: contents` one
    # passes on what is round it. The root of such a page is one too: what is
    # over what among flex items and blocks is another question.
    rows = {None: flex}
    for i in range(count):
        said = ["width: %dpx" % (r.randint(3, 9) * 8), "height: %dpx" % (r.randint(2, 5) * 8)]
        inside = parents[i] in moved
        if flex and kids[i] and r.random() < .35:
            rules.append(".%s { display: contents }" % NAMES[i])
            rows[i] = rows[parents[i]]
            if inside:
                moved.add(i)
            continue
        rows[i] = flex and bool(kids[i])
        if rows[i]:
            said.append("display: flex")
        if r.random() < .6:
            said.append("margin-top: %dpx" % (-8 * r.randint(0, 2)))
        if r.random() < .5:
            said.append("margin-left: %dpx" % (8 * r.randint(-2, 2)))
        kind = r.random()
        if kind < .3:
            said += ["position: relative", "left: %dpx" % (8 * r.randint(-1, 2)), "top: %dpx" % (8 * r.randint(-1, 2))]
        elif kind < .45 and not inside:
            said += ["position: absolute", "left: %dpx" % (8 * r.randint(0, 4)), "top: %dpx" % (8 * r.randint(0, 4))]
        elif kind < .55:
            said.append("opacity: 0.99")
        elif kind < .65:
            said.append("transform: translate(%dpx, %dpx)" % (8 * r.randint(-1, 2), 8 * r.randint(-1, 2)))
            moved.add(i)
        if inside and kind >= .45:
            moved.add(i)
        if kind < .45 and r.random() < .3:
            said.append("z-index: %d" % r.choice([0, 1, -1]))
        if r.random() < .2:
            said.append("overflow: hidden")
        if flex and r.random() < .6:
            # Read of a flex item alone. Chrome keeps it apart from what is
            # stacked in an item that is no layer itself, where CSS Flexbox 1
            # § 4.3 has the item's hold for all in it: none has such a one.
            # Of 160 pages Anbu differs in one, 159, where Chrome leaves an
            # item by its place in the tree for a layer in another item.
            order = r.randint(-2, 2)
            if rows[parents[i]] and (not kids[i] or kind < .65):
                said.append("order: %d" % order)
        if flex:
            said.append("flex-shrink: 0")
        rules.append(".%s { %s }" % (NAMES[i], "; ".join(said)))
    return rules, kids


def pixels(path):
    """The rows of a PNG of eight bits a channel, and the bytes of a pixel."""
    data = open(path, "rb").read()
    at, packed = 8, b""
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + length]
        if kind == b"IHDR":
            width, height, depth, colour = struct.unpack(">IIBB", body[:10])
            assert depth == 8 and colour in (2, 6), "an RGB or RGBA image"
            each = 3 if colour == 2 else 4
        elif kind == b"IDAT":
            packed += body
        at += 12 + length
    raw, stride, rows = zlib.decompress(packed), width * each, []
    above = bytearray(stride)
    for y in range(height):
        kind = raw[y * (stride + 1)]
        row = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            left = row[x - each] if x >= each else 0
            up = above[x]
            corner = above[x - each] if x >= each else 0
            if kind == 1:
                row[x] = (row[x] + left) & 255
            elif kind == 2:
                row[x] = (row[x] + up) & 255
            elif kind == 3:
                row[x] = (row[x] + (left + up) // 2) & 255
            elif kind == 4:
                guess = left + up - corner
                near = min((abs(guess - left), 0, left), (abs(guess - up), 1, up), (abs(guess - corner), 2, corner))
                row[x] = (row[x] + near[2]) & 255
        rows.append(row)
        above = row
    return rows, each


def letters(rows, each, left, top):
    known = {name: tuple(bytes.fromhex(value)) for name, value in COLOURS.items()}
    lines = []
    for y in range(top + 4, top + HEIGHT, 8):
        line = ""
        for x in range(left + 4, left + WIDTH, 8):
            seen = rows[y][x * each:x * each + 3]
            line += "." if sum(seen) > 740 else min(NAMES, key=lambda name: sum(abs(a - b) for a, b in zip(known[name], seen)))
        lines.append(line)
    return "/".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="the Chrome or Chromium executable")
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "PaintOrderCases.tsv"))
    parser.add_argument("--count", type=int, default=60)
    args = parser.parse_args()

    chrome = find_chrome(args.chrome)
    if chrome is None:
        sys.exit("no Chrome found: pass --chrome PATH or set CHROME")

    pages = [page(seed) for seed in range(args.count)]
    text = "<!DOCTYPE html><style>body { margin: 0 } div { display: block }"
    text += "".join(" .%s { background-color: #%s }" % each for each in COLOURS.items())
    text += " section { position: absolute; display: flow-root; width: %dpx; height: %dpx; isolation: isolate; overflow: clip; background: white }" % (WIDTH, HEIGHT)
    for seed, (rules, _) in enumerate(pages):
        text += "".join("\n" + (rule.replace("root", "#p%d" % seed) if rule.startswith("root") else "#p%d %s" % (seed, rule)) for rule in rules)
    text += "</style>"
    for seed, (_, kids) in enumerate(pages):
        text += '\n<section id="p%d" style="left: %dpx; top: %dpx">%s</section>' % (seed, seed % ACROSS * WIDTH, seed // ACROSS * HEIGHT, html(kids))

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as folder:
        try:
            path = os.path.join(folder, "pages.png")
            down = (args.count + ACROSS - 1) // ACROSS
            shoot(chrome, "http://127.0.0.1:%d/" % server.server_address[1], path, ACROSS * WIDTH, down * HEIGHT)
            rows, each = pixels(path)
        finally:
            server.shutdown()

    with open(args.out, "w") as out:
        for seed, (rules, kids) in enumerate(pages):
            seen = letters(rows, each, seed % ACROSS * WIDTH, seed // ACROSS * HEIGHT)
            out.write("\t".join((str(seed), " ".join(rules), spec(kids), seen)) + "\n")
    print("wrote %d pages to %s with %s" % (args.count, args.out, chrome))


if __name__ == "__main__":
    main()
