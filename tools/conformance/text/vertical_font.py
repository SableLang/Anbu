#!/usr/bin/env python3
"""Make tests/fonts/SableTestVert.otf, the test font of vertical text (#369).

The other test fonts have no `vhea`, `vmtx`, `VORG` or `vert`. This keeps the
glyphs of TEXT, and their `vert` alternates, of Source Han Sans JP Regular,
release 2.005R (Adobe, SIL Open Font License 1.1) with HarfBuzz's
`hb-subset`, and gives the font a name of its own, since the license reserves
the name Source:

    python3 -I tools/conformance/text/vertical_font.py [--cache DIR] [--out PATH]

The original is downloaded once into the cache (`tools/conformance/data/fonts`,
not committed) and refused unless its SHA-256 is SHA256. It is data, never run.
`hb-subset` is HarfBuzz's, from the machine; what is committed was made by
15.1.0. Nothing else but Python 3's standard library.
"""

import argparse
import hashlib
import os
import shutil
import struct
import subprocess
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import download  # noqa: E402 (tools/conformance/download.py)

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
URL = "https://github.com/adobe-fonts/source-han-sans/raw/2.005R/SubsetOTF/JP/SourceHanSansJP-Regular.otf"
SHA256 = "40d1b760d1135539f6b6e0ee2b9f415de6d97576f7676840b06306c7c190c074"

# Upright (日本語縦書き), upright by an alternate (っ、。), turned by one or
# upright without (「」ー…（）), and turned (Latin, digits, space, hyphens).
TEXT = "日本語縦書きっ、。「」ー…（）ABCHabcghx 123-‐"
FAMILY = "Sable Test Vert"
LICENSE = "SIL Open Font License 1.1, https://openfontlicense.org"


def fetch(cache):
    path = os.path.join(cache, "SourceHanSansJP-Regular.otf")
    download.cached(URL, path, download.sha256(SHA256))
    return path


def name_table():
    """A `name` table of the family, its style and the license, for Windows."""
    names = [(1, FAMILY), (2, "Regular"), (4, FAMILY), (6, FAMILY.replace(" ", "")), (13, LICENSE)]
    records, strings = b"", b""
    for which, text in names:
        encoded = text.encode("utf-16-be")
        records += struct.pack(">6H", 3, 1, 0x409, which, len(encoded), len(strings))
        strings += encoded
    return struct.pack(">3H", 0, len(names), 6 + len(records)) + records + strings


def tables_of(data):
    count = struct.unpack(">H", data[4:6])[0]
    found = {}
    for k in range(count):
        tag, _, offset, length = struct.unpack(">4s3I", data[12 + 16 * k:28 + 16 * k])
        found[tag] = data[offset:offset + length]
    return found


def checksum(data):
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(">%dI" % (len(data) // 4), data)) & 0xFFFFFFFF


def assemble(tables):
    count = len(tables)
    power = 1
    while power * 2 <= count:
        power *= 2
    head = b"OTTO" + struct.pack(">4H", count, power * 16, power.bit_length() - 1, (count - power) * 16)
    offset = 12 + 16 * count
    tables[b"head"] = tables[b"head"][:8] + b"\0\0\0\0" + tables[b"head"][12:]
    directory, body, at_head = b"", b"", 0
    for tag in sorted(tables):
        data = tables[tag]
        if tag == b"head":
            at_head = offset + len(body)
        directory += struct.pack(">4s3I", tag, checksum(data), offset + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    whole = head + directory + body
    adjustment = (0xB1B0AFBA - checksum(whole)) & 0xFFFFFFFF
    return whole[:at_head + 8] + struct.pack(">I", adjustment) + whole[at_head + 12:]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cache", default=os.path.join(ROOT, "tools", "conformance", "data", "fonts"), help="the folder the original is kept in (default: %(default)s)")
    parser.add_argument("--out", default=os.path.join(ROOT, "tests", "fonts", "SableTestVert.otf"), help="the file to write (default: %(default)s)")
    args = parser.parse_args()

    if shutil.which("hb-subset") is None:
        sys.exit("hb-subset is not installed: it is HarfBuzz's, and this font is cut with it")
    source = fetch(args.cache)
    made = os.path.join(args.cache, "SableTestVert.subset.otf")
    done = subprocess.run(
        ["hb-subset", source, "--unicodes=" + ",".join("%X" % ord(c) for c in TEXT), "--layout-features=vert",
         "--no-hinting", "--desubroutinize", "--name-IDs=", "--drop-tables+=BASE,DSIG,GDEF,GPOS", "-o", made])
    if done.returncode != 0:
        sys.exit("hb-subset ended with %d" % done.returncode)
    with open(made, "rb") as file:
        tables = tables_of(file.read())
    tables[b"name"] = name_table()
    # The CFF table has the name too: as long a one put in its place, so
    # that nothing in it moves.
    reserved, own = b"SourceHanSansJP", b"SableTestVertJP"
    assert len(reserved) == len(own)
    tables[b"CFF "] = tables[b"CFF "].replace(reserved, own).replace(b"Source Han Sans JP", b"Sable Test Vert JP")
    whole = assemble(tables)
    download.replace(args.out, whole)
    version = subprocess.run(["hb-subset", "--version"], stdout=subprocess.PIPE).stdout.decode("utf-8", "replace").partition("\n")[0].strip()
    print("%s: %d bytes, SHA-256 %s, by %s" % (args.out, len(whole), hashlib.sha256(whole).hexdigest(), version or "an hb-subset that does not say its version"))


if __name__ == "__main__":
    main()
