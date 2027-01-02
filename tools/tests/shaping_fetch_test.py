"""What tools/conformance/shaping/fetch.py reads of a case, and the files it
leaves, over made-up fonts. No network."""

import contextlib
import hashlib
import importlib.util
import io
import os
import pathlib
import struct
import tarfile
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("shaping_fetch", os.path.join(HERE, "..", "conformance", "shaping", "fetch.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)


class CodePoints(unittest.TestCase):
    def test_with_and_without_the_prefix(self):
        self.assertEqual(fetch.code_points("U+0041,U+1F636"), [0x41, 0x1F636])
        # emoji-clusters.tests writes none: every digit counts.
        self.assertEqual(fetch.code_points("1F636,200D,FE0F"), [0x1F636, 0x200D, 0xFE0F])


def font(outlines, cmap_format=4, units=1000):
    """A font of two glyphs: as much of one as the script reads."""
    subtable = struct.pack(">HHIIIIII", 13, 0, 28, 0, 1, 0x41, 0x42, 1) if cmap_format == 13 else struct.pack(">H", cmap_format)
    head = bytearray(54)
    struct.pack_into(">H", head, 18, units)
    tables = {"cmap": struct.pack(">HHHHI", 0, 1, 3, 1, 12) + subtable, "head": bytes(head), "maxp": struct.pack(">IH", 0x5000, 2)}
    if outlines == "CFF ":
        # A CID font, whose glyphs have no names: no names, one top
        # dictionary that says so, no strings.
        tables["CFF "] = b"\1\0\4\1" + b"\0\0" + b"\0\1\1\1\6" + bytes([139, 139, 139, 12, 30]) + b"\0\0"
    else:
        tables["glyf"] = b"outlines"
        tables["loca"] = bytes(6)
    data = bytearray(struct.pack(">IHHHH", 0x4F54544F if outlines == "CFF " else 0x00010000, len(tables), 0, 0, 0))
    at = 12 + 16 * len(tables)
    for tag, table in tables.items():
        data += struct.pack(">4sIII", tag.encode(), 0, at, len(table))
        at += len(table)
    return bytes(data) + b"".join(tables.values())


def rows(lines, **fonts):
    """The fonts written, and each case and each skipped line by its number."""
    files = {f"in-house/fonts/{name}.ttf": data for name, data in fonts.items()}
    files["in-house/tests/a.tests"] = "\n".join(lines).encode()
    made, kept, skipped = fetch.digest(files)
    cases = {int(row.split("\t")[0].rsplit(":", 1)[1]): row.split("\t")[1:] for row in kept}
    return made, cases, {int(name.rsplit(":", 1)[1]): why for name, why in skipped}


class Digest(unittest.TestCase):
    def test_each_direction_is_a_case(self):
        lines = [f"../fonts/a.ttf;--direction={name};U+0041;[gid1=0]" for name in ("ltr", "l", "RTL", "ttb", "t", "btt", "b", "up")]
        _, cases, skipped = rows(lines, a=font("glyf"))
        self.assertEqual([row[8] for row in cases.values()], ["ltr", "ltr", "rtl", "ttb", "ttb", "btt", "btt"])
        self.assertEqual(skipped, {8: "the direction up"})

    def test_a_script_no_tier_shapes_is_skipped(self):
        # Ogham, a Korean letter by its parts, and Ethiopic.
        lines = [f"../fonts/a.ttf;;U+{code};[gid1=0]" for code in ("1680", "1100", "1200")]
        _, cases, skipped = rows(lines, a=font("glyf"))
        self.assertEqual((list(cases), skipped), ([1, 2], {3: "a script of a later tier"}))

    def test_a_feature_has_a_number(self):
        lines = [f"../fonts/a.ttf;--features={written};U+0041;[gid1=0]" for written in ("salt=2", "-liga", "kern=on", "salt=x", "salt[1:2]=1")]
        _, cases, skipped = rows(lines, a=font("glyf"))
        self.assertEqual([row[2] for row in cases.values()], ["salt=2", "liga=0", "kern=1"])
        self.assertEqual(skipped, {4: "a feature value that is no number", 5: "a feature over a range"})

    def test_a_line_that_is_no_case_is_a_row(self):
        _, cases, skipped = rows(["# a comment", "", "../fonts/a.ttf;;U+0041", "../fonts/a.ttf;;U+0041;[gid1=0]"], a=font("glyf"))
        self.assertEqual((list(cases), skipped), ([4], {3: "a line of 3 fields, where a case has four"}))

    def test_a_case_down_the_page_has_the_font_itself(self):
        data = font("CFF ")
        made, cases, _ = rows(["../fonts/a.ttf;;U+0041;[gid1=0]", "../fonts/a.ttf;--direction=ttb;U+0041;[gid1=0]"], a=data)
        self.assertEqual([row[0] for row in cases.values()], ["in-house_fonts_a.ttf.tt.ttf", "in-house_fonts_a.ttf"])
        self.assertEqual(made.files["in-house_fonts_a.ttf"], data)
        self.assertNotEqual(made.files["in-house_fonts_a.ttf.tt.ttf"], data)

    def test_a_copy_without_outlines_is_no_font_for_a_case_down_the_page(self):
        made, cases, skipped = rows(["../fonts/a.ttf;;U+0041;[gid1=0]", "../fonts/a.ttf;--direction=ttb;U+0041;[gid1=0]"], a=font("glyf", 13))
        self.assertEqual((cases[1][0], list(skipped)), ("in-house_fonts_a.ttf.cmap12.ttf", [2]))
        self.assertIn("does not read", skipped[2])


class Written(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = pathlib.Path(folder.name)

    def test_no_font_of_an_earlier_run_is_left(self):
        fonts = self.out / "fonts"
        fonts.mkdir()
        (fonts / "in-house_fonts_a.ttf").write_bytes(b"cut short")
        (fonts / "of-another-release.ttf").write_bytes(b"old")
        (self.out / "REVISION").write_text("harfbuzz 1.0 0\n")
        (self.out / "cases.tsv").write_text("")
        data = font("glyf")
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as tar:
            for name, content in {"fonts/a.ttf": data, "tests/a.tests": b"../fonts/a.ttf;;U+0041;[gid1=0]\n"}.items():
                member = tarfile.TarInfo("harfbuzz/test/shape/data/in-house/" + name)
                member.size = len(content)
                tar.addfile(member, io.BytesIO(content))
        release = archive.getvalue()
        with mock.patch.object(fetch, "SHA256", hashlib.sha256(release).hexdigest()), \
                mock.patch.object(fetch.download, "read", lambda *_: release), contextlib.redirect_stdout(io.StringIO()):
            fetch.main(["--out", str(self.out)])
        self.assertEqual({path.name: path.read_bytes() for path in fonts.iterdir()}, {"in-house_fonts_a.ttf": data})
        self.assertEqual((self.out / "skipped.tsv").read_text(), "")

    def test_a_folder_of_fonts_it_did_not_make_is_left(self):
        fonts = self.out / "fonts"
        fonts.mkdir()
        (fonts / "Mine.ttf").write_bytes(b"mine")
        (self.out / "REVISION").write_text("of something else\n")
        with mock.patch.object(fetch.download, "read", side_effect=AssertionError("it was fetched")), self.assertRaises(SystemExit) as end:
            fetch.main(["--out", str(self.out)])
        self.assertIn("did not make", str(end.exception))
        self.assertEqual((fonts / "Mine.ttf").read_bytes(), b"mine")
        self.assertEqual(sorted(path.name for path in self.out.iterdir()), ["REVISION", "fonts"])

    def test_two_fonts_never_share_a_file(self):
        made = fetch.Fonts()
        one, two = font("glyf"), font("glyf", units=2000)
        names = [made.add(path, fetch.Sfnt(data), data, [0x41], False) for path, data in (("a/b_c.ttf", one), ("a_b/c.ttf", two), ("a/b_c.ttf", one))]
        self.assertEqual(names[0], names[2])
        self.assertEqual([made.files[name] for name in names], [one, two, one])


if __name__ == "__main__":
    unittest.main()
