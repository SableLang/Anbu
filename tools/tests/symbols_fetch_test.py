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
        with mock.patch("sys.argv", given), contextlib.redirect_stdout(io.StringIO()):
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


if __name__ == "__main__":
    unittest.main()
