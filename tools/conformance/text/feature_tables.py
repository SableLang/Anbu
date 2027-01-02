#!/usr/bin/env python3
"""Print the GSUB and GPOS tables of the feature test font (#410), in hex.

The feature test font is tests/fonts/TestMono.ttf made proportional — its
one advance (1229 units of 2048) given to every glyph but the digits 1 and
7 (700 and 900), the lower-case letters (1000) and O (1500) — with these
two tables added. It is built in memory where it is used, by
`FeatureTestFont` (tests/FeatureTestFont.sb) in Sable and by
tools/conformance/inline/measure.html in the browser, rather than committed
as a font of its own, which would select every test (`package.sb`). The
tables carry what the CSS font properties ask for and no test font has:

  GSUB  liga  f i -> numbersign         (on by default)
        smcp  a..z -> A..Z
        zero  zero -> O
  GPOS  tnum  one +529, seven +329      (back to 1229, so every digit is)

each under DFLT and latn. Both hold the hex this prints; run it
again after changing it, and paste it into both.

    python3 -I tools/conformance/text/feature_tables.py

Python 3's standard library alone.
"""

import argparse
import struct

ONE, SEVEN, ZERO, LETTER_O = 18, 24, 17, 48
F, I, NUMBERSIGN = 71, 74, 4
A_LOWER, Z_LOWER, A_UPPER = 66, 91, 34


def u16(*values):
    return b"".join(struct.pack(">H", v & 0xFFFF) for v in values)


def coverage(glyphs):
    return u16(1, len(glyphs), *glyphs)


def layout(features, lookups):
    """A GSUB or GPOS table: `features` is [(tag, [lookup index])] sorted by
    tag, `lookups` is [(type, subtable bytes)]."""
    count = len(features)
    langsys = u16(0, 0xFFFF, count, *range(count))
    script = u16(4, 0) + langsys
    scripts = u16(2) + b"DFLT" + u16(2 + 12) + b"latn" + u16(2 + 12 + len(script)) + script + script
    feature_tables = b""
    records = b""
    at = 2 + 6 * count
    for tag, indices in features:
        table = u16(0, len(indices), *indices)
        records += tag.encode() + u16(at + len(feature_tables))
        feature_tables += table
    feature_list = u16(count) + records + feature_tables
    lookup_tables = b""
    offsets = []
    at = 2 + 2 * len(lookups)
    for kind, subtable in lookups:
        offsets.append(at + len(lookup_tables))
        lookup_tables += u16(kind, 0, 1, 8) + subtable
    lookup_list = u16(len(lookups), *offsets) + lookup_tables
    head = 10
    return u16(1, 0, head, head + len(scripts), head + len(scripts) + len(feature_list)) + scripts + feature_list + lookup_list


def gsub():
    # Lookup 0, liga: a ligature substitution of f i. The header, then the
    # one ligature set (a count, an offset, the ligature), then coverage.
    ligset = u16(1, 4) + u16(NUMBERSIGN, 2, I)
    liga = u16(1, 8 + len(ligset), 1, 8) + ligset + coverage([F])
    # Lookup 1, smcp: a..z down to A..Z, by a delta over a range.
    smcp = u16(1, 6, A_UPPER - A_LOWER) + u16(2, 1, A_LOWER, Z_LOWER, 0)
    # Lookup 2, zero: 0 to O.
    zero = u16(1, 6, LETTER_O - ZERO) + coverage([ZERO])
    return layout([("liga", [0]), ("smcp", [1]), ("zero", [2])], [(4, liga), (1, smcp), (1, zero)])


def gpos():
    # Lookup 0, tnum: one value record (an x advance) a glyph.
    cov = coverage([ONE, SEVEN])
    tnum = u16(2, 12, 0x0004, 2, 529, 329) + cov
    return layout([("tnum", [0])], [(1, tnum)])


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    print("GSUB", gsub().hex())
    print("GPOS", gpos().hex())
