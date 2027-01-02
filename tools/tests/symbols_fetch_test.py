"""tools/symbols/fetch.py over a small release made here: nothing is
downloaded."""

import contextlib
import hashlib
import importlib.util
import io
import json
import pathlib
import tarfile
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("symbols_fetch", ROOT / "tools" / "symbols" / "fetch.py")
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)


def icon(name, aliases=(), tags=(), deprecated=False):
    return {"name": name, "aliases": list(aliases), "tags": list(tags), "deprecated": deprecated}


def release(*icons, **paths):
    """An archive of these icons, each with its path or a plain one."""
    files = {"package/meta.json": json.dumps(icons).encode(), "package/LICENSE": b"one\r\ntwo\r\n"}
    for made in icons:
        path = paths.get(made["name"], "M0,0Z")
        files[f"package/svg/{made['name']}.svg"] = f'<svg xmlns="http://www.w3.org/2000/svg" id="x" viewBox="0 0 24 24"><path d="{path}" /></svg>'.encode()
    whole = io.BytesIO()
    with tarfile.open(fileobj=whole, mode="w:gz") as archive:
        for name, data in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return whole.getvalue()


class SymbolsFetch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        self.out = self.root / "out"
        self.out.mkdir()
        self.archive, self.license = self.root / "a.tgz", self.root / "license"
        self.archive.write_bytes(release(icon("a")))
        self.license.write_bytes(b"the license\n")
        pins = {"SHA256": self.archive, "LICENSE_SHA256": self.license}
        for name, value in [("OUT", self.out), *((pin, hashlib.sha256(file.read_bytes()).hexdigest()) for pin, file in pins.items())]:
            patch = mock.patch.object(fetch, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_it(self, *arguments):
        """What it ends with, none where it ran to its end."""
        given = ["fetch.py", "--archive", str(self.archive), "--license", str(self.license), *arguments]
        with mock.patch("sys.argv", given), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                fetch.main()
            except SystemExit as end:
                return str(end.code)
        return None

    def test_a_given_file_that_is_not_there_or_another_is_told_in_a_line(self):
        self.archive.write_bytes(b"another")
        self.assertRegex(self.run_it(), r"a\.tgz: it is not what is pinned: SHA-256 [0-9a-f]{64}, expected [0-9a-f]{64}$")
        self.archive.unlink()
        self.assertRegex(self.run_it(), r"a\.tgz: No such file or directory$")
        self.assertEqual(list(self.out.iterdir()), [])

    def test_a_check_names_each_file_that_is_wrong(self):
        self.assertIsNone(self.run_it())
        self.assertIsNone(self.run_it("--check"))
        (self.out / "MaterialDesignIcons.tsv").write_bytes(b"edited")
        (self.out / "Apache-2.0.LICENSE").write_bytes(b"edited")
        (self.out / "MaterialDesignIcons.LICENSE").unlink()
        said = self.run_it("--check").splitlines()
        self.assertEqual([line.replace("\\", "/").rpartition("/")[2] for line in said[:-1]], [
            "MaterialDesignIcons.tsv: it is not what this script writes", "MaterialDesignIcons.LICENSE: it is missing", "Apache-2.0.LICENSE: it is not what this script writes",
        ])
        self.assertIn("without --check", said[-1])
        self.assertFalse((self.out / "MaterialDesignIcons.LICENSE").exists())

    # ---- What is written ---------------------------------------------------

    def test_the_committed_files_are_as_they_were_written(self):
        for name, pin in {**fetch.WRITTEN, "Apache-2.0.LICENSE": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"}.items():
            with self.subTest(name):
                data = (ROOT / "src" / "Symbols" / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), pin, "tools/symbols/fetch.py writes it, and nobody edits it")

    def test_icons_are_sorted_with_their_words_once_and_none_deprecated(self):
        made = fetch.digest(release(icon("b", ["Bee", "bee "], ["Insect"]), icon("a"), icon("old", deprecated=True), b="M1,1Z"))
        self.assertEqual(made, {"MaterialDesignIcons.tsv": b"a\t\tM0,0Z\nb\tbee,insect\tM1,1Z\n", "MaterialDesignIcons.LICENSE": b"one\ntwo\n"})

    def test_what_it_cannot_write_stops_it(self):
        for given, said in [
            (release(icon("a", ["x,y"])), "a: an alias or tag with a separator in it"),
            (release(icon("a"), a='M0,0Z" /><path d="M1,1Z'), "a: not one path on a 24-square grid"),
            (release(icon("A b")), "A b: not one path on a 24-square grid"),
        ]:
            with self.subTest(said), self.assertRaises(SystemExit) as end:
                fetch.digest(given)
            self.assertEqual(str(end.exception), said)


if __name__ == "__main__":
    unittest.main()
