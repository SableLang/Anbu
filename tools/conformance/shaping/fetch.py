#!/usr/bin/env python3
"""Fetch HarfBuzz's shaping tests and digest the cases Sable.Drawing's
three tiers of scripts cover, for ShapingConformanceTests to shape through
Anbu.Text.

    python3 -I tools/conformance/shaping/fetch.py
    python3 -I tools/conformance/shaping/fetch.py --out /some/dir

It downloads HarfBuzz 10.1.0 (the release Sable's own run of these tests
reads: Sable's tools/conformance/README.md, "drawing: HarfBuzz's shaping
tests"), checks the archive's SHA-256, and keeps test/shape/data alone: the
in-house tests (Old MIT), Adobe's AOTS tests (Apache 2.0) and Unicode's
text-rendering-tests (Apache 2.0), each a tests/ of .tests files and the
fonts/ they name. Nothing of HarfBuzz is run or built.

A line of a .tests file is the font, hb-shape's options, the code points and
the glyphs HarfBuzz shapes them to. This script reads each as data (the
options split as a shell would, never run) and decides what to skip by the
rules of Sable's tools/conformance/drawing/shape.py, which the code below is
ported from, so that the cases run here are the cases Sable runs against
OpenTypeShaper. The two were last compared at Sable v0.31.0; compare them
again when sable-toolchain is raised. Skipped, with the reason, are: a script
no tier shapes yet (Ethiopic...), variations, AAT tables, a cluster level
other than 0, context before or after the text, the beginning of the text
before a mark, features over a range, a glyph name of CFF's standard strings,
font collections and the files a suite's DISABLED list names (which HarfBuzz
does not run either).
A case keeps the direction hb-shape is given (down the page, from the top or
the bottom, too), or the one it would guess from the first character of a
script (Arabic's and Hebrew's right to left).

What it writes, under <out> (default tools/conformance/data/shaping):

    REVISION      the release and the archive's SHA-256
    fonts/        the fonts the kept cases name and nothing else, as they
                  are, and a TrueType-flavored copy of each CFF one (its
                  outlines left out, an empty glyf and loca added: shaping
                  along a line reads no outline, and a case down the page
                  has the font itself), as Sable's runner shapes them; and
                  of each whose
                  cmap is of format 10 or 13, which Font does not read
                  (Rikarin/Sable#5634), a copy with one of format 12 for
                  the code points its cases use
    cases.tsv     one kept case a line, tab-separated, eleven fields:
                    name      suite/file.tests:line
                    font      the font's path under <out>/fonts
                    codes     the code points, hex, comma-separated
                    features  tag=value, comma-separated
                    script    an OpenType script tag, or '-'
                    language  hb-shape's --language, or '-'
                    size      --font-size, or '-' for the font's units
                    want      which of p(ositions) c(lusters) a(dvances)
                              u(tf8 clusters) HarfBuzz wrote
                    expected  HarfBuzz's glyphs as hb-shape writes them,
                              each glyph's name made its id from the
                              font's post table
                    direction ltr, rtl, ttb or btt
                    ignorables removed where hb-shape was given
                              --remove-default-ignorables, else '-'
    skipped.tsv   name, reason: each case left out, and why, and each line
                  that is no comment and no case

Everything downloaded is untrusted data: the archive is opened in memory,
member paths are checked (no absolute paths, no '..', regular files only),
and only test/shape/data is read. Python 3's standard library only.
"""

import argparse
import io
import os
import pathlib
import shlex
import struct
import sys
import tarfile
import unicodedata

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import download  # noqa: E402 (tools/conformance/download.py)

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_OUT = HERE.parent / "data" / "shaping"

RELEASE = "10.1.0"
URL = f"https://github.com/harfbuzz/harfbuzz/archive/refs/tags/{RELEASE}.tar.gz"
SHA256 = "c758fdce8587641b00403ee0df2cd5d30cbea7803d43c65fddd76224f7b49b88"
SUITES = ("in-house", "aots", "text-rendering-tests")

# ---- From Sable v0.31.0's tools/conformance/drawing/shape.py ---------------

MAC_NAMES = """.notdef .null nonmarkingreturn space exclam quotedbl numbersign dollar percent ampersand quotesingle
parenleft parenright asterisk plus comma hyphen period slash zero one two three four five six seven eight nine colon
semicolon less equal greater question at A B C D E F G H I J K L M N O P Q R S T U V W X Y Z bracketleft backslash
bracketright asciicircum underscore grave a b c d e f g h i j k l m n o p q r s t u v w x y z braceleft bar braceright
asciitilde Adieresis Aring Ccedilla Eacute Ntilde Odieresis Udieresis aacute agrave acircumflex adieresis atilde aring
ccedilla eacute egrave ecircumflex edieresis iacute igrave icircumflex idieresis ntilde oacute ograve ocircumflex
odieresis otilde uacute ugrave ucircumflex udieresis dagger degree cent sterling section bullet paragraph germandbls
registered copyright trademark acute dieresis notequal AE Oslash infinity plusminus lessequal greaterequal yen mu
partialdiff summation product pi integral ordfeminine ordmasculine Omega ae oslash questiondown exclamdown logicalnot
radical florin approxequal Delta guillemotleft guillemotright ellipsis nonbreakingspace Agrave Atilde Otilde OE oe
endash emdash quotedblleft quotedblright quoteleft quoteright divide lozenge ydieresis Ydieresis fraction currency
guilsinglleft guilsinglright fi fl daggerdbl periodcentered quotesinglbase quotedblbase perthousand Acircumflex
Ecircumflex Aacute Edieresis Egrave Iacute Icircumflex Idieresis Igrave Oacute Ocircumflex apple Ograve Uacute
Ucircumflex Ugrave dotlessi circumflex tilde macron breve dotaccent ring cedilla hungarumlaut ogonek caron Lslash
lslash Scaron scaron Zcaron zcaron brokenbar Eth eth Yacute yacute Thorn thorn minus multiply onesuperior twosuperior
threesuperior onehalf onequarter threequarters franc Gbreve gbreve Idotaccent Scedilla scedilla Cacute cacute Ccaron
ccaron dcroat""".split()
assert len(MAC_NAMES) == 258

# hb-shape's --script (ISO 15924) as the tiers' OpenType tags.
SCRIPTS = {"latn": "latn", "grek": "grek", "cyrl": "cyrl", "hani": "hani", "hira": "kana", "kana": "kana", "zyyy": "DFLT", "zinh": "DFLT",
           "arab": "arab", "hebr": "hebr", "syrc": "syrc", "nkoo": "nko ", "mong": "mong", "phag": "phag", "mand": "mand",
           "mani": "mani", "phlp": "phlp", "rohg": "rohg", "sogd": "sogd", "ougr": "ougr", "chrs": "chrs", "adlm": "adlm",
           "thaa": "thaa", "samr": "samr", "thai": "thai", "laoo": "lao ",
           "khmr": "khmr", "mymr": "mym2", "deva": "dev2", "beng": "bng2", "guru": "gur2", "gujr": "gjr2", "orya": "ory2",
           "taml": "tml2", "telu": "tel2", "knda": "knd2", "mlym": "mlm2"}
# The Universal Shaping Engine's, whose OpenType tags are their codes.
SCRIPTS.update((tag, tag) for tag in """ahom bali batk bhks brah bugi buhd cakm cham cpmn diak dogr dupl egyp elym gara gong gonm gran gukh hano hmng hmnp java kali kawi khar khoj kits krai kthi lana lepc limb mahj maka marc medf modi mtei mult nagm nand newa onao plrd rjng saur shrd sidd sind sinh sogo soyo sund sunu sylo tagb takr tale tavt tfng tglg tibt tirh tnsa todr toto tutg vith wcho yezi zanb""".split())

# The second tier's blocks: Hebrew, Arabic, Syriac, Thaana, N'Ko, Samaritan,
# Mandaic, Mongolian, Phags-pa, and those of the other scripts the Arabic
# shaper joins, first and last.
TIER_TWO = [(0x591, 0x8FF), (0x1800, 0x18AF), (0xA840, 0xA87F), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFF), (0x10AC0, 0x10AFF),
            (0x10B80, 0x10BAF), (0x10D00, 0x10D3F), (0x10E60, 0x10E7F), (0x10EC0, 0x10EFF), (0x10F30, 0x10FDF),
            (0x11660, 0x1167F), (0x1E900, 0x1E95F), (0x1EE00, 0x1EEFF)]


# The third tier's blocks: the Indic shaper's (Devanagari to Malayalam,
# Devanagari Extended), Thai and Lao, Myanmar and its extensions, Khmer and
# its symbols, and the Universal Shaping Engine's scripts' blocks.
TIER_THREE = [(0x900, 0xD7F), (0xA8E0, 0xA8FF), (0xD80, 0xDFF), (0xE00, 0xEFF), (0xF00, 0xFFF), (0x1000, 0x109F), (0x1700, 0x171F), (0x1720, 0x173F), (0x1740, 0x175F),
              (0x1760, 0x177F), (0x1780, 0x17FF), (0x1900, 0x194F), (0x1950, 0x197F), (0x19E0, 0x19FF), (0x1A00, 0x1A1F), (0x1A20, 0x1AAF),
              (0x1B00, 0x1B7F), (0x1B80, 0x1BBF), (0x1BC0, 0x1BFF), (0x1C00, 0x1C4F), (0x1CC0, 0x1CCF), (0x2D30, 0x2D7F), (0xA800, 0xA82F),
              (0xA880, 0xA8DF), (0xA900, 0xA92F), (0xA930, 0xA95F), (0xA980, 0xA9DF), (0xA9E0, 0xA9FF), (0xAA00, 0xAA5F), (0xAA60, 0xAA7F),
              (0xAA80, 0xAADF), (0xAAE0, 0xAAFF), (0xABC0, 0xABFF), (0x10570, 0x105BF), (0x105C0, 0x105FF), (0x10A00, 0x10A5F), (0x10D40, 0x10D8F),
              (0x10E80, 0x10EBF), (0x10F00, 0x10F2F), (0x10FE0, 0x10FFF), (0x11000, 0x1107F), (0x11080, 0x110CF), (0x11100, 0x1114F), (0x11150, 0x1117F),
              (0x11180, 0x111DF), (0x111E0, 0x111FF), (0x11200, 0x1124F), (0x11280, 0x112AF), (0x112B0, 0x112FF), (0x11300, 0x1137F), (0x11380, 0x113FF),
              (0x11400, 0x1147F), (0x11480, 0x114DF), (0x11580, 0x115FF), (0x11600, 0x1165F), (0x11680, 0x116CF), (0x11700, 0x1174F), (0x11800, 0x1184F),
              (0x11900, 0x1195F), (0x119A0, 0x119FF), (0x11A00, 0x11A4F), (0x11A50, 0x11AAF), (0x11BC0, 0x11BFF), (0x11C00, 0x11C6F), (0x11C70, 0x11CBF),
              (0x11D00, 0x11D5F), (0x11D60, 0x11DAF), (0x11EE0, 0x11EFF), (0x11F00, 0x11F5F), (0x12F90, 0x12FFF), (0x13000, 0x1342F), (0x13430, 0x1345F),
              (0x13460, 0x143FF), (0x16100, 0x1613F), (0x16A70, 0x16ACF), (0x16B00, 0x16B8F), (0x16D40, 0x16D7F), (0x16E40, 0x16E9F), (0x16F00, 0x16F9F),
              (0x18B00, 0x18CFF), (0x1BC00, 0x1BC9F), (0x1E100, 0x1E14F), (0x1E290, 0x1E2BF), (0x1E2C0, 0x1E2FF), (0x1E4D0, 0x1E4FF), (0x1E5D0, 0x1E5FF)]


class Skip(Exception):
    """A case the tiers do not cover, and why."""


class Sfnt:
    """The tables of a font, and what the digest needs of them."""

    def __init__(self, data):
        self.data = data
        version, count = struct.unpack_from(">IH", data, 0)
        if version == 0x74746366:
            raise Skip("a font collection")
        self.cff = version == 0x4F54544F
        self.tables = {}
        for k in range(count):
            tag, _, offset, length = struct.unpack_from(">4sIII", data, 12 + 16 * k)
            self.tables[tag.decode("latin-1")] = (offset, length)
        head = self.table("head")
        self.units = struct.unpack_from(">H", head, 18)[0]
        self.glyph_count = struct.unpack_from(">H", self.table("maxp"), 4)[0]
        self.names = self.cff_names() if self.cff else self.post_names()

    def table(self, tag):
        offset, length = self.tables[tag]
        return self.data[offset:offset + length]

    def post_names(self):
        if "post" not in self.tables:
            return None
        post = self.table("post")
        version = struct.unpack_from(">I", post, 0)[0]
        if version == 0x00010000:
            return MAC_NAMES[:]
        if version != 0x00020000 or len(post) < 34:
            return None
        count = struct.unpack_from(">H", post, 32)[0]
        indices = struct.unpack_from(f">{count}H", post, 34)
        extra = []
        at = 34 + 2 * count
        while at < len(post):
            n = post[at]
            extra.append(post[at + 1:at + 1 + n].decode("latin-1"))
            at += 1 + n
        names = []
        for i in indices:
            if i < 258:
                names.append(MAC_NAMES[i])
            elif i - 258 < len(extra):
                names.append(extra[i - 258])
            else:
                names.append(None)
        return names

    def cff_names(self):
        """The glyph names of the CFF table's charset: its own strings, and
        "?" for one of CFF's standard strings, which Sable's runner has not."""
        cff = self.table("CFF ")

        def index(at):
            count = struct.unpack_from(">H", cff, at)[0]
            if count == 0:
                return [], at + 2
            size = cff[at + 2]
            offsets = [int.from_bytes(cff[at + 3 + size * k:at + 3 + size * (k + 1)], "big") for k in range(count + 1)]
            base = at + 2 + size * (count + 1)
            return [cff[base + offsets[k]:base + offsets[k + 1]] for k in range(count)], base + offsets[count] - 1 + 1

        _, at = index(cff[2])
        tops, at = index(at)
        strings, _ = index(at)
        top, operands, k = {}, [], 0
        data = tops[0]
        while k < len(data):
            b = data[k]
            if b <= 21:
                op = b if b != 12 else 1200 + data[k + 1]
                k += 1 if b != 12 else 2
                top[op] = operands
                operands = []
            elif b == 28:
                operands.append(struct.unpack_from(">h", data, k + 1)[0])
                k += 3
            elif b == 29:
                operands.append(struct.unpack_from(">i", data, k + 1)[0])
                k += 5
            elif b == 30:
                k += 1
                while k < len(data) and (data[k] & 0x0F) != 0x0F and (data[k] >> 4) != 0x0F:
                    k += 1
                k += 1
                operands.append(0)
            elif b <= 246:
                operands.append(b - 139)
                k += 1
            elif b <= 250:
                operands.append((b - 247) * 256 + data[k + 1] + 108)
                k += 2
            else:
                operands.append(-(b - 251) * 256 - data[k + 1] - 108)
                k += 2
        if 1230 in top:
            # A CID font's glyphs have no names: hb-shape writes gidN.
            return []
        charset = top.get(15, [0])[0]
        if charset <= 2:
            # A predefined charset: names the runner has not.
            return None
        sids = [0]
        fmt = cff[charset]
        at = charset + 1
        while len(sids) < self.glyph_count:
            if fmt == 0:
                sids.append(struct.unpack_from(">H", cff, at)[0])
                at += 2
                continue
            first = struct.unpack_from(">H", cff, at)[0]
            count = cff[at + 2] if fmt == 1 else struct.unpack_from(">H", cff, at + 2)[0]
            at += 3 if fmt == 1 else 4
            sids.extend(range(first, first + count + 1))
        if any(sid - 391 >= len(strings) for sid in sids[:self.glyph_count]):
            return None
        return [".notdef" if sid == 0 else ("?" if sid < 391 else strings[sid - 391].decode("latin-1")) for sid in sids[:self.glyph_count]]

    def name(self, glyph):
        if self.names and glyph < len(self.names) and self.names[glyph]:
            return self.names[glyph]
        return f"gid{glyph}"

    def unread_cmap(self):
        """The offset in the cmap table of the subtable Font would read, and
        its format, where that is 10 or 13, neither of which it reads; else
        None."""
        cmap = self.table("cmap")
        records = [struct.unpack_from(">HHI", cmap, 4 + 8 * k) for k in range(struct.unpack_from(">H", cmap, 2)[0])]
        # Font's order (Sable.Drawing's chooseCmap).
        for wanted in ((3, 0), (3, 10), (0, 6), (0, 4), (3, 1), (0, 3), (0, 2), (0, 1), (0, 0), (1, 0)):
            for platform, encoding, offset in records:
                if (platform, encoding) == wanted:
                    fmt = struct.unpack_from(">H", cmap, offset)[0]
                    return (offset, fmt) if fmt in (10, 13) else None
        return None

    def cmap12(self, codes):
        """A cmap of format 12 alone, that maps those of the code points
        the unread subtable maps, to the glyphs it does."""
        cmap = self.table("cmap")
        at, fmt = self.unread_cmap()
        first, count = struct.unpack_from(">II", cmap, at + 12) if fmt == 10 else (0, struct.unpack_from(">I", cmap, at + 12)[0])
        groups = [] if fmt == 10 else [struct.unpack_from(">III", cmap, at + 16 + 12 * k) for k in range(count)]
        mapped = []
        for code in sorted(codes):
            glyph = 0
            if fmt == 10 and first <= code < first + count:
                glyph = struct.unpack_from(">H", cmap, at + 20 + 2 * (code - first))[0]
            for low, high, one in groups:
                if low <= code <= high:
                    glyph = one
            if glyph:
                mapped.append((code, code, glyph))
        body = b"".join(struct.pack(">III", *group) for group in mapped)
        return struct.pack(">HHHHI", 0, 1, 3, 10, 12) + struct.pack(">HHIII", 12, 0, 16 + len(body), 0, len(mapped)) + body

    def truetype(self, cmap=None):
        """The font as a TrueType-flavored sfnt: its tables, an empty
        glyf, a short loca of zeros, and head saying so; with another cmap
        where one is given."""
        tables = {tag: self.table(tag) for tag in self.tables if tag not in ("glyf", "loca", "CFF ", "CFF2", "VORG")}
        if cmap is not None:
            tables["cmap"] = cmap
        head = bytearray(tables["head"])
        struct.pack_into(">h", head, 50, 0)
        tables["head"] = bytes(head)
        tables["loca"] = bytes(2 * (self.glyph_count + 1))
        tables["glyf"] = b""
        tags = sorted(tables)
        out = bytearray(struct.pack(">IHHHH", 0x00010000, len(tags), 0, 0, 0))
        at = 12 + 16 * len(tags)
        body = bytearray()
        for tag in tags:
            data = tables[tag]
            out += struct.pack(">4sIII", tag.encode("latin-1"), 0, at + len(body), len(data))
            body += data
            while len(body) % 4:
                body.append(0)
        return bytes(out + body)


# The characters of Arabic's blocks of every script (Common in Scripts.txt).
ARABIC_COMMON = {0x605, 0x60C, 0x61B, 0x61F, 0x640, 0x6DD, 0x8E2, 0xFD3E, 0xFD3F, 0xFEFF}


def right_to_left(code):
    """Whether the character is of a script written right to left."""
    if code in ARABIC_COMMON:
        return False
    return any(low <= code <= high for low, high in [(0x591, 0x8FF), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFF),
                                                      (0x10800, 0x10FFF), (0x1E800, 0x1EEFF)])


def guessed_direction(codes):
    """hb-shape's direction for text it is given none for: that of the
    script of the first character that has one (a letter, or a digit or
    mark of a script written right to left), left to right where none has."""
    for c in codes:
        category = unicodedata.category(chr(c))
        if right_to_left(c) and category[0] in "LNM":
            return "rtl"
        if category[0] == "L":
            return "ltr"
    return "ltr"


def tiers_one_to_three(code):
    """Whether the character is of a script tiers 1 to 3 shape, or of none."""
    if any(low <= code <= high for low, high in TIER_TWO + TIER_THREE):
        return True
    if code < 0x370 or 0x1680 <= code <= 0x169F:
        return True
    if 0x370 <= code <= 0x52F or 0x1C80 <= code <= 0x1C8F or 0x1D00 <= code <= 0x1DFF or 0x1E00 <= code <= 0x1FFF:
        return True
    if 0x2000 <= code <= 0x2BFF or 0x2C60 <= code <= 0x2C7F or 0x2DE0 <= code <= 0x2DFF or 0x2E00 <= code <= 0x2E7F:
        return True
    if 0x2E80 <= code <= 0x30FF or 0x3190 <= code <= 0x9FFF or 0xA640 <= code <= 0xA69F or 0xA700 <= code <= 0xA7FF:
        return True
    if 0x1100 <= code <= 0x11FF or 0x3130 <= code <= 0x318F or 0xA960 <= code <= 0xA97F or 0xAC00 <= code <= 0xD7FF:
        return True
    if 0xAB30 <= code <= 0xAB6F or 0xF900 <= code <= 0xFB06 or 0xFE00 <= code <= 0xFE0F or 0xFE20 <= code <= 0xFE6F:
        return True
    if 0xFF00 <= code <= 0xFFEF or 0xFFF0 <= code <= 0xFFFF:
        return True
    if 0x1F000 <= code <= 0x1FAFF or 0x20000 <= code <= 0x3FFFF or 0xE0000 <= code <= 0xE0FFF:
        return True
    return False


def features_of(text):
    """hb-shape's --features as tag=value words; Skip for ranges, which are
    of clusters it counts as it is told."""
    words = []
    for item in text.split(","):
        item = item.strip()
        if not item:
            continue
        if "[" in item:
            raise Skip("a feature over a range")
        value = 1
        if item[0] in "+-":
            value = 0 if item[0] == "-" else 1
            item = item[1:]
        if "=" in item:
            item, v = item.split("=", 1)
            value = {"on": 1, "true": 1, "off": 0, "false": 0}.get(v)
            if value is None:
                if not v.isdigit():
                    raise Skip("a feature value that is no number")
                value = int(v)
        words.append(f"{item[:4]}={value}")
    return ",".join(words)


def read_case(options, codes):
    """What to ask and how the answer is written, or Skip."""
    want = {"names": True, "positions": True, "clusters": True, "advances": True, "size": None, "utf8": False, "remove": False}
    features, script, language, direction = "", "-", "-", guessed_direction(codes)
    for option in shlex.split(options):
        key, _, value = option.partition("=")
        value = value.strip('"')
        if key in ("--font-funcs", "--single-par", "--verify", "--num-iterations", "--font-ptem"):
            continue
        if key == "--shaper":
            if value != "ot":
                raise Skip(f"the {value} shaper")
        elif key == "--no-glyph-names":
            want["names"] = False
        elif key == "--no-positions":
            want["positions"] = False
        elif key == "--no-clusters":
            want["clusters"] = False
        elif key == "--no-advances":
            want["advances"] = False
        elif key == "--ned":
            want["clusters"] = False
            want["advances"] = False
        elif key == "--utf8-clusters":
            want["utf8"] = True
        elif key == "--font-size":
            want["size"] = int(value.split()[0])
        elif key == "--features":
            features = features_of(value)
        elif key == "--direction":
            if value.lower() in ("ltr", "l"):
                direction = "ltr"
            elif value.lower() in ("rtl", "r"):
                direction = "rtl"
            elif value.lower() in ("ttb", "t"):
                direction = "ttb"
            elif value.lower() in ("btt", "b"):
                direction = "btt"
            else:
                raise Skip(f"the direction {value}")
        elif key == "--script":
            if value.lower() not in SCRIPTS:
                raise Skip("a script of a later tier")
            script = SCRIPTS[value.lower()]
        elif key == "--language":
            language = value
        elif key == "--cluster-level":
            if value != "0":
                raise Skip("a cluster level other than 0")
        elif key == "--bot" and codes and unicodedata.category(chr(codes[0]))[0] == "M":
            raise Skip("the beginning of the text before a mark (a dotted circle)")
        elif key in ("--remove-default-ignorables", "--bot", "--eot", "--preserve-default-ignorables"):
            want["remove"] = want["remove"] or key == "--remove-default-ignorables"
            if any(unicodedata.category(chr(c)) == "Cf" or 0xFE00 <= c <= 0xFE0F or c == 0xAD for c in codes):
                raise Skip("default ignorables handled otherwise")
        else:
            raise Skip(f"the option {key}")
    for c in codes:
        if not tiers_one_to_three(c):
            raise Skip("a script of a later tier")
    return want, features, script, language, direction

# ---- End of what is ported from shape.py ----------------------------------


def member_is_safe(name):
    """True when a tar member path is safe to key the in-memory reads by."""
    if not name or name.startswith("/") or name.startswith("\\"):
        return False
    if ":" in name.split("/", 1)[0]:
        return False
    parts = name.replace("\\", "/").split("/")
    return not any(p in ("", ".", "..") for p in parts)


def fetch(cache):
    """The archive's bytes, from the cache when it is there, checked."""
    data, _ = download.cached(URL, cache, download.sha256(SHA256))
    return data


def read_data(data):
    """test/shape/data's files, by their path under it, in memory."""
    prefix = "test/shape/data/"
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            if not member.isfile() or not member_is_safe(member.name):
                continue
            relative = member.name.split("/", 1)[1] if "/" in member.name else ""
            if not relative.startswith(prefix):
                continue
            relative = relative[len(prefix):]
            if relative.split("/", 1)[0] not in SUITES:
                continue
            handle = archive.extractfile(member)
            if handle is not None:
                out[relative] = handle.read()
    return out


def expected_ids(font, expected, want):
    """HarfBuzz's glyphs with each name its glyph id, or Skip."""
    if not want["names"]:
        return expected
    ids = {}
    for g in range(font.glyph_count):
        if font.name(g) != "?":
            ids.setdefault(font.name(g), g)
    parts = []
    for item in expected.strip()[1:-1].split("|"):
        cut = len(item)
        for mark in "=@+":
            k = item.find(mark)
            if k >= 0:
                cut = min(cut, k)
        name = item[:cut]
        if name not in ids:
            if font.cff:
                raise Skip("a glyph of CFF's standard names")
            raise Skip("a glyph name the font's post table does not give")
        parts.append(f"{ids[name]}{item[cut:]}")
    return "[" + "|".join(parts) + "]"


def code_points(text):
    """The code points of a case, `U+0041,U+0042`; some files leave out the
    `U+`."""
    return [int(u.strip().removeprefix("U+"), 16) for u in text.split(",") if u.strip()]


def asked(codes):
    """The code points shaping a text may look up: its own, those it is
    composed and decomposed to, and the ones a shaper puts in."""
    text = "".join(chr(c) for c in codes)
    found = {0x20, 0x25CC, 0x2010, *codes}
    for form in ("NFC", "NFD"):
        found.update(ord(c) for c in unicodedata.normalize(form, text))
    return found


def disabled(files):
    """The test files a suite's DISABLED file lists, which HarfBuzz does not
    run either, each with the comment above it (why)."""
    off = {}
    for suite in SUITES:
        listed = files.get(f"{suite}/DISABLED")
        if listed is None:
            continue
        why = "listed"
        for line in listed.decode("utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("#"):
                why = line.lstrip("# ").lower()
            elif line:
                off[(suite, line.rsplit("/", 1)[-1])] = why
    return off


class Fonts:
    """The files of fonts/, each under a name no other font has."""

    def __init__(self):
        self.files = {}
        self.owners = {}
        self.recoded = {}

    def name(self, path, ending=""):
        """The name of a font's file: its path with the folders in it, and
        what the copy is, where it is one."""
        name = path.replace("/", "_") + ending
        while self.owners.setdefault(name, (path, ending)) != (path, ending):
            name = "_" + name
        return name

    def add(self, path, font, data, codes, vertical):
        """The name of the file a case shapes the font from."""
        if font.unread_cmap():
            if vertical:
                # The copy has no outlines, which its glyphs hang from.
                raise Skip("a font Font does not read (Rikarin/Sable#5634)")
            name = self.name(path, ".cmap12.ttf")
            self.recoded.setdefault(name, (font, set()))[1].update(asked(codes))
        elif font.cff and not vertical or not font.cff and ("glyf" not in font.tables or "loca" not in font.tables):
            name = self.name(path, ".tt.ttf")
            if name not in self.files:
                self.files[name] = font.truetype()
        else:
            name = self.name(path)
            self.files[name] = data
        return name

    def write(self, folder):
        """Leaves in the folder these files and no other: one of an earlier
        run may be cut short, or another release's."""
        for name, (font, codes) in self.recoded.items():
            # Only now are the code points of all its cases known.
            self.files[name] = font.truetype(font.cmap12(codes))
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.iterdir():
            if old.is_file():
                old.unlink()
        for name, data in self.files.items():
            (folder / name).write_bytes(data)


def digest(files):
    """The fonts, the rows of cases.tsv and the rows of skipped.tsv: each
    line of a .tests file that is no comment is in one of the two."""
    made = Fonts()
    fonts = {}
    kept = []
    skipped = []
    off = disabled(files)
    for path in sorted(files):
        suite, _, rest = path.partition("/")
        if not rest.startswith("tests/") or not rest.endswith(".tests"):
            continue
        text = files[path].decode("utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name = f"{suite}/{rest[len('tests/'):]}:{number}"
            fields = line.split(";")
            try:
                if len(fields) != 4:
                    raise Skip(f"a line of {len(fields)} fields, where a case has four")
                font_name, options, unicodes, expected = fields
                if (suite, rest.rsplit("/", 1)[-1]) in off:
                    raise Skip(f"disabled in HarfBuzz: {off[(suite, rest.rsplit('/', 1)[-1])]}")
                if expected.strip() == "*":
                    raise Skip("HarfBuzz expects no glyphs in particular")
                codes = code_points(unicodes)
                font_path = os.path.normpath(f"{suite}/tests/{font_name}").replace("\\", "/")
                if font_path not in files:
                    raise Skip("the font is not in the data")
                if font_path not in fonts:
                    try:
                        fonts[font_path] = Sfnt(files[font_path])
                    except Skip as why:
                        fonts[font_path] = why
                    except (struct.error, KeyError):
                        fonts[font_path] = Skip("a font the digest cannot read")
                font = fonts[font_path]
                if isinstance(font, Skip):
                    raise font
                if any(t in font.tables for t in ("morx", "mort", "kerx")) and "GSUB" not in font.tables:
                    raise Skip("AAT tables")
                if "fvar" in font.tables and "--variations" in options:
                    raise Skip("variations")
                want, features, script, language, direction = read_case(options, codes)
                if font.cff and want["names"] and font.names is None:
                    raise Skip("CFF glyph names")
                written = expected_ids(font, expected, want)
                stem = made.add(font_path, font, files[font_path], codes, direction in ("ttb", "btt"))
            except Skip as why:
                skipped.append((name, str(why)))
                continue
            flags = "".join(k for k, on in (("p", want["positions"]), ("c", want["clusters"]), ("a", want["advances"]), ("u", want["utf8"])) if on)
            kept.append("\t".join([
                name, stem, ",".join(f"{c:X}" for c in codes), features or "-", script, language or "-",
                str(want["size"]) if want["size"] else "-", flags or "-", written, direction,
                "removed" if want["remove"] else "-",
            ]))
    return made, kept, skipped


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT, help="the folder to write (default: %(default)s)")
    args = parser.parse_args(argv)
    out = args.out.resolve()
    fonts = out / "fonts"
    if fonts.exists() and (not fonts.is_dir() or any(fonts.iterdir())) and not all((out / name).is_file() for name in ("REVISION", "cases.tsv")):
        sys.exit(f"fetch.py: {fonts} holds something this script did not make, or not to its end, and what is in it would be removed: "
                 "give --out another folder, or remove that one")
    made, kept, skipped = digest(read_data(fetch(out / "cache" / f"harfbuzz-{RELEASE}.tar.gz")))
    made.write(fonts)
    (out / "cases.tsv").write_text("".join(row + "\n" for row in kept), encoding="utf-8")
    (out / "skipped.tsv").write_text("".join(f"{n}\t{r}\n" for n, r in skipped), encoding="utf-8")
    (out / "REVISION").write_text(f"harfbuzz {RELEASE} {SHA256}\n", encoding="utf-8")
    print(f"harfbuzz {RELEASE} ({SHA256[:12]}): {len(kept)} cases kept, {len(skipped)} skipped, written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
