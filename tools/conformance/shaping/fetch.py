#!/usr/bin/env python3
"""Fetch HarfBuzz's shaping tests and digest the cases Sable.Drawing's
first two tiers of scripts cover, for ShapingConformanceTests to shape
through Anbu.Text.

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
options split as a shell would, never run) and decides what to skip exactly
as Sable's tools/conformance/drawing/shape.py does at v0.7.0 -- the code
below is ported from it -- so that the cases run here are the cases Sable
runs against OpenTypeShaper: a script of tier 3 (Indic, the USE, Hangul
jamo, Thai...), a vertical direction, variations, AAT tables, a cluster
level other than 0, context before or after the text, features over a
range, CFF glyph names and font collections are skipped, with the reason.
A case keeps the direction hb-shape is given, or the one it would guess
from the first character of a script (Arabic's and Hebrew's right to left).

What it writes, under <out> (default tools/conformance/data/shaping):

    REVISION      the release and the archive's SHA-256
    fonts/        the fonts the kept cases name, as they are, and a
                  TrueType-flavoured copy of each CFF one (its outlines
                  left out, an empty glyf and loca added: shaping reads no
                  outline), as Sable's runner shapes them
    cases.tsv     one kept case a line, tab-separated:
                    name      suite/file.tests:line
                    font      the font's path under <out>/fonts
                    codes     the code points, hex, comma-separated
                    features  tag=0 or tag=1, comma-separated
                    script    an OpenType script tag, or '-'
                    language  hb-shape's --language, or '-'
                    size      --font-size, or '-' for the font's units
                    want      which of p(ositions) c(lusters) a(dvances)
                              u(tf8 clusters) HarfBuzz wrote
                    expected  HarfBuzz's glyphs as hb-shape writes them,
                              each glyph's name made its id from the
                              font's post table
                    direction ltr or rtl
    skipped.tsv   name, reason: each case left out, and why

Everything downloaded is untrusted data: the archive is opened in memory,
member paths are checked (no absolute paths, no '..', regular files only),
and only test/shape/data is read. Python 3's standard library only.
"""

import argparse
import hashlib
import io
import os
import pathlib
import shlex
import struct
import sys
import tarfile
import unicodedata
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_OUT = HERE.parent / "data" / "shaping"

RELEASE = "10.1.0"
URL = f"https://github.com/harfbuzz/harfbuzz/archive/refs/tags/{RELEASE}.tar.gz"
SHA256 = "c758fdce8587641b00403ee0df2cd5d30cbea7803d43c65fddd76224f7b49b88"
SUITES = ("in-house", "aots", "text-rendering-tests")

# A generic client name: never anything about the user or their project.
USER_AGENT = "anbu-conformance-fetch/1 (python-urllib)"

# ---- From Sable v0.7.0's tools/conformance/drawing/shape.py ---------------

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
           "thaa": "thaa", "samr": "samr"}

# The second tier's blocks: Hebrew, Arabic, Syriac, Thaana, N'Ko, Samaritan,
# Mandaic, Mongolian, Phags-pa, and those of the other scripts the Arabic
# shaper joins, first and last.
TIER_TWO = [(0x591, 0x8FF), (0x1800, 0x18AF), (0xA840, 0xA87F), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFF), (0x10AC0, 0x10AFF),
            (0x10B80, 0x10BAF), (0x10D00, 0x10D3F), (0x10E60, 0x10E7F), (0x10EC0, 0x10EFF), (0x10F30, 0x10FDF),
            (0x11660, 0x1167F), (0x1E900, 0x1E95F), (0x1EE00, 0x1EEFF)]


class Skip(Exception):
    """A case tiers 1 and 2 do not cover, and why."""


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
        self.names = self.post_names()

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

    def name(self, glyph):
        if self.names and glyph < len(self.names) and self.names[glyph]:
            return self.names[glyph]
        return f"gid{glyph}"

    def truetype(self):
        """The font as a TrueType-flavoured sfnt: its tables, an empty
        glyf, a short loca of zeros, and head saying so."""
        tables = {tag: self.table(tag) for tag in self.tables if tag not in ("glyf", "loca", "CFF ", "CFF2", "VORG")}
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


# The characters of Arabic's blocks of every script (Common in Scripts.txt),
# as OpenTypeShaper.sb's arabicCommon has them.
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


def tiers_one_and_two(code):
    """Whether the character is of a script tier 1 or 2 shapes, or of none."""
    if any(low <= code <= high for low, high in TIER_TWO):
        return True
    if code < 0x370:
        return True
    if 0x370 <= code <= 0x52F or 0x1C80 <= code <= 0x1C8F or 0x1D00 <= code <= 0x1DFF or 0x1E00 <= code <= 0x1FFF:
        return True
    if 0x2000 <= code <= 0x2BFF or 0x2C60 <= code <= 0x2C7F or 0x2DE0 <= code <= 0x2DFF or 0x2E00 <= code <= 0x2E7F:
        return True
    if 0x2E80 <= code <= 0x30FF or 0x3190 <= code <= 0x9FFF or 0xA640 <= code <= 0xA69F or 0xA700 <= code <= 0xA7FF:
        return True
    if 0xAB30 <= code <= 0xAB6F or 0xF900 <= code <= 0xFB06 or 0xFE00 <= code <= 0xFE0F or 0xFE20 <= code <= 0xFE6F:
        return True
    if 0xFF00 <= code <= 0xFFEF or 0xFFF0 <= code <= 0xFFFF:
        return True
    if 0x1F000 <= code <= 0x1FAFF or 0x20000 <= code <= 0x3FFFF or 0xE0000 <= code <= 0xE0FFF:
        return True
    return False


def features_of(text):
    """hb-shape's --features as tag=0/1 words; Skip for ranges and values
    other than on and off."""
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
            if v not in ("0", "1", "on", "off", "true", "false"):
                raise Skip("a feature value other than on or off")
            value = 1 if v in ("1", "on", "true") else 0
        words.append(f"{item[:4]}={value}")
    return ",".join(words)


def read_case(options, codes):
    """What to ask and how the answer is written, or Skip."""
    want = {"names": True, "positions": True, "clusters": True, "advances": True, "size": None, "utf8": False}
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
            else:
                raise Skip("a vertical direction")
        elif key == "--script":
            if value.lower() not in SCRIPTS:
                raise Skip("a script of a later tier")
            script = SCRIPTS[value.lower()]
        elif key == "--language":
            language = value
        elif key == "--cluster-level":
            if value != "0":
                raise Skip("a cluster level other than 0")
        elif key in ("--remove-default-ignorables", "--bot", "--eot", "--preserve-default-ignorables"):
            if any(unicodedata.category(chr(c)) == "Cf" or 0xFE00 <= c <= 0xFE0F or c == 0xAD for c in codes):
                raise Skip("default ignorables handled otherwise")
        else:
            raise Skip(f"the option {key}")
    for c in codes:
        if not tiers_one_and_two(c):
            raise Skip("a script of a later tier")
        if 0x1100 <= c <= 0x11FF or 0x3130 <= c <= 0x318F or 0xA960 <= c <= 0xA97F or 0xD7B0 <= c <= 0xD7FF:
            raise Skip("Hangul jamo (the Hangul shaper)")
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
    if cache.exists():
        data = cache.read_bytes()
    else:
        request = urllib.request.Request(URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request) as response:  # noqa: S310 (https only)
            data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        sys.exit(f"{URL}: SHA-256 {digest}, expected {SHA256}")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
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
            raise Skip("a glyph name the font's post table does not give")
        parts.append(f"{ids[name]}{item[cut:]}")
    return "[" + "|".join(parts) + "]"


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    out = args.out.resolve()
    data = fetch(out / "cache" / f"harfbuzz-{RELEASE}.tar.gz")
    files = read_data(data)
    fonts_dir = out / "fonts"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    fonts = {}
    kept = []
    skipped = []
    for path in sorted(files):
        suite, _, rest = path.partition("/")
        if not rest.startswith("tests/") or not rest.endswith(".tests"):
            continue
        text = files[path].decode("utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split(";")
            if len(fields) != 4:
                continue
            font_name, options, unicodes, expected = fields
            name = f"{suite}/{rest[len('tests/'):]}:{number}"
            try:
                if expected.strip() == "*":
                    raise Skip("HarfBuzz expects no glyphs in particular")
                codes = [int(u.strip()[2:], 16) for u in unicodes.split(",") if u.strip()]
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
                if font.cff and want["names"]:
                    raise Skip("CFF glyph names")
                written = expected_ids(font, expected, want)
                stem = font_path.replace("/", "_")
                if font.cff or "glyf" not in font.tables or "loca" not in font.tables:
                    stem = os.path.splitext(stem)[0] + ".tt.ttf"
                    target = fonts_dir / stem
                    if not target.exists():
                        target.write_bytes(font.truetype())
                else:
                    target = fonts_dir / stem
                    if not target.exists():
                        target.write_bytes(files[font_path])
            except Skip as why:
                skipped.append((name, str(why)))
                continue
            flags = "".join(k for k, on in (("p", want["positions"]), ("c", want["clusters"]), ("a", want["advances"]), ("u", want["utf8"])) if on)
            kept.append("\t".join([
                name, stem, ",".join(f"{c:X}" for c in codes), features or "-", script, language or "-",
                str(want["size"]) if want["size"] else "-", flags or "-", written, direction,
            ]))
    (out / "cases.tsv").write_text("".join(row + "\n" for row in kept), encoding="utf-8")
    (out / "skipped.tsv").write_text("".join(f"{n}\t{r}\n" for n, r in skipped), encoding="utf-8")
    (out / "REVISION").write_text(f"harfbuzz {RELEASE} {SHA256}\n", encoding="utf-8")
    print(f"harfbuzz {RELEASE} ({SHA256[:12]}): {len(kept)} cases kept, {len(skipped)} skipped, written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
