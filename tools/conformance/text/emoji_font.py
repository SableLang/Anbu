#!/usr/bin/env python3
"""Make tests/fonts/AnbuTestEmoji.ttf and AnbuTestSymbols.ttf, the test fonts of emoji.

The first is a color font of flat shapes, drawn here and nobody else's, that has
one glyph of each kind of color table Sable.Drawing reads, so that a test needs
no emoji font of the system:

    U+1F600  sbix, strikes of 16 and 32 pixels to the em: four squares of a color each
    U+1F602  CBDT, a strike of 32, a quarter wider than its em as Noto's are: four others
    U+1F601  COLR version 0: a red square, and one in it in the text's own color
    U+1F308  COLR version 1: a square of a gradient from red to blue
    U+2764, U+231A, U+1F469, U+1F4BB, U+1F44D, U+1F3FB, U+1F1E8, U+1F1ED, `1` and
             U+20E3, COLR version 0: a square of one color each
    U+1F34E  SVG: a green square, and one in it in the text's own color

and `ccmp` ligatures, which are what make a sequence one glyph: U+1F469 U+200D
U+1F4BB, U+1F44D U+1F3FB, U+1F1E8 U+1F1ED and `1` U+FE0F U+20E3, each a square of
its own color.

The second draws U+1F600, U+2764, U+231A and `1` as outlines alone, as a symbol
font does: what decides between emoji and text presentation is tested with both.
It also has U+65E5 with two ideographic variation sequences (`cmap` format 14):
with U+E0100 as it is by default, with U+E0101 a wider form.

    python3 -I tools/conformance/text/emoji_font.py [--out DIR]

Nothing but Python 3's standard library, and the same bytes each time.
"""

import argparse
import os
import struct
import sys
import zlib

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import download  # noqa: E402 (tools/conformance/download.py)

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
UNITS, ASCENT, DESCENT = 1000, 900, -200

RED, GREEN, BLUE, YELLOW = (0xE0, 0x20, 0x20), (0x20, 0xA0, 0x20), (0x20, 0x20, 0xE0), (0xF0, 0xC0, 0x20)
VIOLET, TEAL, ORANGE, GRAY = (0x80, 0x20, 0xE0), (0x20, 0xB0, 0xB0), (0xF0, 0x80, 0x20), (0x60, 0x60, 0x60)
PALETTE = [RED, GREEN, BLUE, YELLOW, VIOLET, TEAL, ORANGE, GRAY]
FOREGROUND = 0xFFFF

FULL = (50, -150, 950, 750)
INNER = (300, 100, 700, 500)


def png(width, height, colors):
    """Four rectangles of a color each: top left, top right, bottom left, bottom right."""

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b""
    for y in range(height):
        below = 2 if y >= height // 2 else 0
        rows += b"\0" + bytes(below + (1 if x >= width // 2 else 0) for x in range(width))
    # Stored, not deflated: the same bytes whatever the version of zlib.
    packed = b"\x78\x01" + b"\x01" + struct.pack("<HH", len(rows), len(rows) ^ 0xFFFF) + rows
    packed += struct.pack(">I", zlib.adler32(rows))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", b"".join(bytes(c) for c in colors))
        + chunk(b"IDAT", packed)
        + chunk(b"IEND", b"")
    )


def boxes(*rects):
    """A simple glyph of rectangles (left, bottom, right, top)."""
    if not rects:
        return b""
    points = [p for l, b, r, t in rects for p in ((l, b), (l, t), (r, t), (r, b))]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    data = struct.pack(">5h", len(rects), min(xs), min(ys), max(xs), max(ys))
    data += b"".join(struct.pack(">H", 4 * k + 3) for k in range(len(rects))) + b"\0\0"
    data += b"\x01" * len(points)
    for values in (xs, ys):
        last = 0
        for value in values:
            data += struct.pack(">h", value - last)
            last = value
    return data + b"\0" * (-len(data) % 4)


def name_table(family):
    records, strings = b"", b""
    names = [(1, family), (2, "Regular"), (4, family), (6, family.replace(" ", ""))]
    for which, text in names:
        encoded = text.encode("utf-16-be")
        records += struct.pack(">6H", 3, 1, 0x409, which, len(encoded), len(strings))
        strings += encoded
    return struct.pack(">3H", 0, len(names), 6 + len(records)) + records + strings


def cmap_table(characters, sequences=()):
    """`sequences` are (character, selector, glyph), the glyph none for the one the character has."""
    groups = b"".join(struct.pack(">3I", c, c, g) for c, g in sorted(characters.items()))
    sub = struct.pack(">HHIII", 12, 0, 16 + len(groups), 0, len(characters)) + groups
    if not sequences:
        return struct.pack(">HHHHI", 0, 1, 3, 10, 12) + sub
    records, body, first = b"", b"", 10 + 11 * len(sequences)
    for character, selector, glyph in sorted(sequences, key=lambda s: s[1]):
        at = first + len(body)
        records += selector.to_bytes(3, "big") + struct.pack(">II", *((at, 0) if glyph is None else (0, at)))
        body += struct.pack(">I", 1) + character.to_bytes(3, "big")
        body += b"\0" if glyph is None else struct.pack(">H", glyph)
    varied = struct.pack(">HII", 14, first + len(body), len(sequences)) + records + body
    head = struct.pack(">HH", 0, 2) + struct.pack(">HHI", 0, 5, 20) + struct.pack(">HHI", 3, 10, 20 + len(varied))
    return head + varied + sub


def svg_table(glyph):
    """One document: its em is the glyph's, down from the baseline."""

    def rect(box, fill):
        left, bottom, right, top = box
        return '<rect x="%d" y="%d" width="%d" height="%d" fill="%s"/>' % (left, -top, right - left, top - bottom, fill)

    text = '<svg xmlns="http://www.w3.org/2000/svg"><g id="glyph%d">%s%s</g></svg>' % (
        glyph, rect(FULL, "#%02x%02x%02x" % GREEN), rect(INNER, "currentColor"))
    data = text.encode()
    listed = struct.pack(">H", 1) + struct.pack(">HHII", glyph, glyph, 14, len(data)) + data
    return struct.pack(">HII", 0, 10, 0) + listed


def gsub_table(ligatures):
    """One `ccmp` of ligatures, for every script: [(first, rest...), made]."""
    firsts = sorted({parts[0] for parts, _ in ligatures})
    sets, offsets, at = b"", b"", 6 + 2 * len(firsts)
    for first in firsts:
        mine = [(parts, made) for parts, made in ligatures if parts[0] == first]
        head, body, inner = struct.pack(">H", len(mine)), b"", 2 + 2 * len(mine)
        for parts, made in mine:
            head += struct.pack(">H", inner + len(body))
            body += struct.pack(">HH", made, len(parts)) + b"".join(struct.pack(">H", g) for g in parts[1:])
        offsets += struct.pack(">H", at + len(sets))
        sets += head + body
    coverage = struct.pack(">HH", 1, len(firsts)) + b"".join(struct.pack(">H", g) for g in firsts)
    sub = struct.pack(">HHH", 1, at + len(sets), len(firsts)) + offsets + sets + coverage
    lookups = struct.pack(">HH", 1, 4) + struct.pack(">HHHH", 4, 0, 1, 8) + sub
    scripts = struct.pack(">H4sH", 1, b"DFLT", 8) + struct.pack(">HH", 4, 0) + struct.pack(">HHHH", 0, 0xFFFF, 1, 0)
    features = struct.pack(">H4sH", 1, b"ccmp", 8) + struct.pack(">HHH", 0, 1, 0)
    return struct.pack(">5H", 1, 0, 10, 10 + len(scripts), 10 + len(scripts) + len(features)) + scripts + features + lookups


def cpal_table():
    records = b"".join(bytes((b, g, r, 255)) for r, g, b in PALETTE)
    return struct.pack(">4HIH", 0, len(PALETTE), 1, len(PALETTE), 14, 0) + records


def colr_table(layered, gradient):
    """Version 1: each layered glyph's (shape, palette entry) layers, and one glyph painted by a gradient."""
    bases, layers = b"", b""
    for glyph, parts in sorted(layered.items()):
        bases += struct.pack(">3H", glyph, len(layers) // 4, len(parts))
        layers += b"".join(struct.pack(">HH", shape, entry) for shape, entry in parts)
    glyph, shape = gradient
    line = struct.pack(">BH", 0, 2) + struct.pack(">hHh", 0, 0, 1 << 14) + struct.pack(">hHh", 1 << 14, 2, 1 << 14)
    # From the left edge to the right one; the third point is straight up from the first.
    fill = b"\x04" + (16).to_bytes(3, "big") + struct.pack(">6h", FULL[0], 0, FULL[2], 0, FULL[0], 900) + line
    paint = b"\x0A" + (6).to_bytes(3, "big") + struct.pack(">H", shape) + fill
    listed = struct.pack(">I", 1) + struct.pack(">HI", glyph, 10) + paint
    clips = struct.pack(">BI", 1, 1) + struct.pack(">HH", glyph, glyph) + (12).to_bytes(3, "big")
    clips += b"\x01" + struct.pack(">4h", *FULL)
    at = 34
    header = struct.pack(">HHII", 1, len(bases) // 6, at, at + len(bases)) + struct.pack(">H", len(layers) // 4)
    list_at = at + len(bases) + len(layers)
    header += struct.pack(">5I", list_at, 0, list_at + len(listed), 0, 0)
    return header + bases + layers + listed + clips


def sbix_table(count, glyph, strikes):
    """The glyph's image in each strike, an eighth of an em below the baseline."""
    body, offsets, at = b"", b"", 8 + 4 * len(strikes)
    for ppem, image in strikes:
        data = struct.pack(">hh4s", 0, -(ppem // 8), b"png ") + image
        first = 4 + 4 * (count + 1)
        places = b"".join(struct.pack(">I", first + (len(data) if k > glyph else 0)) for k in range(count + 1))
        strike = struct.pack(">HH", ppem, 72) + places + data
        strike += b"\0" * (-len(strike) % 4)
        offsets += struct.pack(">I", at + len(body))
        body += strike
    return struct.pack(">HHI", 1, 1, len(strikes)) + offsets + body


def cbdt_tables(glyph, ppem, width, height, image):
    """One strike of one glyph: small metrics and a PNG (format 17), its bottom an eighth of an em down."""
    top = height - ppem // 8
    data = struct.pack(">BBbbB", height, width, 0, top, width) + struct.pack(">I", len(image)) + image
    cbdt = struct.pack(">HH", 3, 0) + data
    line = struct.pack(">bbBbbbbbbbbb", top, top - height, width, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    array = struct.pack(">HHI", glyph, glyph, 8) + struct.pack(">HHI", 1, 17, 4) + struct.pack(">II", 0, len(data))
    strike = struct.pack(">4I", 56, len(array), 1, 0) + line + line
    strike += struct.pack(">HHBBBb", glyph, glyph, ppem, ppem, 32, 1)
    return struct.pack(">HHI", 3, 0, 1) + strike + array, cbdt


def font(family, glyphs, characters, extra, sequences=()):
    """The sfnt of the glyphs, each (advance, outline), and the tables beside them."""
    glyf, loca = b"", b""
    for _, outline in glyphs:
        loca += struct.pack(">I", len(glyf))
        glyf += outline
    loca += struct.pack(">I", len(glyf))
    codes = sorted(characters)
    os2 = struct.pack(">HhHHH", 4, UNITS, 400, 5, 0) + struct.pack(">10h", *[0] * 10) + struct.pack(">h", 0) + b"\0" * 10
    os2 += struct.pack(">4I", 0, 0, 0, 0) + b"ANBU" + struct.pack(">HHH", 0x40, min(codes[0], 0xFFFF), min(codes[-1], 0xFFFF))
    os2 += struct.pack(">hhhHH", ASCENT, DESCENT, 0, ASCENT, -DESCENT) + struct.pack(">II", 1, 0)
    os2 += struct.pack(">hhHHH", 500, 750, 0, 32, 1)
    tables = {
        b"OS/2": os2,
        b"cmap": cmap_table(characters, sequences),
        b"glyf": glyf,
        b"head": struct.pack(">IIIIHHQQ4hHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 3, UNITS, 0, 0, 0, DESCENT, UNITS, ASCENT, 0, 8, 2, 1, 0),
        b"hhea": struct.pack(">IhhhHhhh8hH", 0x10000, ASCENT, DESCENT, 0, max(a for a, _ in glyphs), 0, 0, UNITS, 1, *[0] * 7, len(glyphs)),
        b"hmtx": b"".join(struct.pack(">Hh", advance, struct.unpack(">h", o[2:4])[0] if o else 0) for advance, o in glyphs),
        b"loca": loca,
        b"maxp": struct.pack(">IH", 0x10000, len(glyphs)) + struct.pack(">13H", 8, 2, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0),
        b"name": name_table(family),
        b"post": struct.pack(">IIhhIIIII", 0x30000, 0, -100, 50, 0, 0, 0, 0, 0),
    }
    tables.update(extra)

    def total(data):
        data += b"\0" * (-len(data) % 4)
        return sum(struct.unpack(">%dI" % (len(data) // 4), data)) & 0xFFFFFFFF

    power = 1
    while power * 2 <= len(tables):
        power *= 2
    head = struct.pack(">IHHHH", 0x10000, len(tables), power * 16, power.bit_length() - 1, (len(tables) - power) * 16)
    at, directory, body = 12 + 16 * len(tables), b"", b""
    head_at = 0
    for tag in sorted(tables):
        data = tables[tag]
        if tag == b"head":
            head_at = at + len(body)
        directory += struct.pack(">4sIII", tag, total(data), at + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    made = bytearray(head + directory + body)
    struct.pack_into(">I", made, head_at + 8, (0xB1B0AFBA - total(bytes(made))) & 0xFFFFFFFF)
    return bytes(made)


NOTDEF = boxes((100, 0, 500, 700))


def emoji():
    glyphs, characters, layered = [(600, NOTDEF), (1000, boxes(FULL)), (1000, boxes(INNER))], {}, {}
    full, inner = 1, 2

    def add(character, outline=b"", advance=1000):
        glyphs.append((advance, outline))
        if character is not None:
            characters[character] = len(glyphs) - 1
        return len(glyphs) - 1

    def square(character, *entries):
        # Its own outline is the square too, as Segoe UI Emoji's are: what an
        # application that reads no color draws.
        glyph = add(character, boxes(FULL))
        layered[glyph] = [(shape, entry) for shape, entry in zip((full, inner), entries)]
        return glyph

    add(0x20, advance=300)
    joiner, selector = add(0x200D, advance=0), add(0xFE0F, advance=0)
    apple, noto = add(0x1F600), add(0x1F602, advance=1250)
    square(0x1F601, 0, FOREGROUND)
    rainbow = add(0x1F308, boxes(FULL))
    square(0x2764, 0)
    square(0x231A, 7)
    woman, laptop = square(0x1F469, 3), square(0x1F4BB, 7)
    thumb, light = square(0x1F44D, 3), square(0x1F3FB, 6)
    c, h = square(0x1F1E8, 1), square(0x1F1ED, 2)
    one, cap = square(0x31, 5), square(0x20E3, 5)
    ligatures = [
        ((woman, joiner, laptop), square(None, 4)),
        ((thumb, light), square(None, 6)),
        ((c, h), square(None, 0)),
        ((one, selector, cap), square(None, 2)),
    ]
    apple_red = add(0x1F34E, boxes(FULL))
    quarters = (RED, GREEN, BLUE, YELLOW)
    cblc, cbdt = cbdt_tables(noto, 32, 40, 32, png(40, 32, (VIOLET, TEAL, ORANGE, GRAY)))
    return font("Anbu Test Emoji", glyphs, characters, {
        b"CBDT": cbdt,
        b"CBLC": cblc,
        b"COLR": colr_table(layered, (rainbow, full)),
        b"CPAL": cpal_table(),
        b"GSUB": gsub_table(ligatures),
        b"SVG ": svg_table(apple_red),
        b"sbix": sbix_table(len(glyphs), apple, [(16, png(16, 16, quarters)), (32, png(32, 32, quarters))]),
    })


def symbols():
    shape = boxes((100, 0, 500, 600))
    glyphs = [(600, NOTDEF), (600, b"")] + [(600, shape)] * 5 + [(900, boxes((100, 0, 800, 600)))]
    characters = {0x20: 1, 0x31: 2, 0x231A: 3, 0x2764: 4, 0x1F600: 5, 0x65E5: 6}
    return font("Anbu Test Symbols", glyphs, characters, {}, [(0x65E5, 0xE0100, None), (0x65E5, 0xE0101, 7)])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "fonts"), help="the folder to write (default: %(default)s)")
    out = parser.parse_args().out
    for name, data in (("AnbuTestEmoji.ttf", emoji()), ("AnbuTestSymbols.ttf", symbols())):
        download.replace(os.path.join(out, name), data)
        print("%s: %d bytes" % (name, len(data)))


if __name__ == "__main__":
    main()
