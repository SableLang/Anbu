"""tools/conformance/download.py: what is downloaded, or in a cache, is held to
what is pinned. No network: the answers are made up."""

import contextlib
import hashlib
import importlib.util
import io
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("download", os.path.join(HERE, "..", "conformance", "download.py"))
download = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(download)

GOOD = b"the pinned file"
URL = "https://example.invalid/a"


class Cached(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.path = os.path.join(folder.name, "cache", "a")
        self.accept = download.sha256(hashlib.sha256(GOOD).hexdigest())
        self.asked = 0

    def cached(self, answer, **named):
        """What is given back, whether from the cache, and what was said."""

        def read(request, *_):
            self.asked += 1
            self.assertEqual(request.full_url, URL)
            if isinstance(answer, Exception):
                raise answer
            return answer

        said = io.StringIO()
        with mock.patch.object(download, "read", read), contextlib.redirect_stderr(said):
            data, hit = download.cached(URL, self.path, self.accept, **named)
        return data, hit, said.getvalue()

    def put(self, data):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "wb") as file:
            file.write(data)

    def held(self):
        with open(self.path, "rb") as file:
            return file.read()

    def test_it_is_downloaded_once(self):
        self.assertEqual(self.cached(GOOD), (GOOD, False, ""))
        self.assertEqual(self.cached(AssertionError()), (GOOD, True, ""))
        self.assertEqual(self.asked, 1)
        self.assertEqual(os.listdir(os.path.dirname(self.path)), ["a"])

    def test_a_damaged_copy_is_said_and_downloaded_again(self):
        self.put(GOOD[:5])
        data, hit, said = self.cached(GOOD)
        self.assertEqual((data, hit, self.held()), (GOOD, False, GOOD))
        self.assertIn(self.path + ": the cached copy", said)

    def test_a_download_that_is_not_the_pinned_one_ends_the_run_and_is_not_kept(self):
        self.put(GOOD[:5])
        with self.assertRaises(SystemExit) as end:
            self.cached(b"another file")
        self.assertTrue(str(end.exception).startswith(URL + ": what was downloaded"), end.exception)
        self.assertFalse(os.path.exists(self.path))

    def test_without_the_cache_the_copy_is_replaced(self):
        self.put(GOOD[:5])
        self.assertEqual(self.cached(GOOD, use_cache=False), (GOOD, False, ""))
        self.assertEqual(self.held(), GOOD)
        self.cached(GOOD, use_cache=False)
        self.assertEqual(self.asked, 2)

    def test_a_file_is_held_to_the_name_git_gives_it(self):
        # `git hash-object` of a file that says "hello".
        accept = download.git_blob("ce013625030ba8dba906f756967f9e9ca394464a")
        self.assertEqual(accept(b"hello\n"), b"hello\n")
        with self.assertRaises(download.Refused):
            accept(b"hello")

    def test_an_answer_that_never_comes_names_the_address(self):
        for error in (urllib.error.HTTPError(URL, 404, "Not Found", None, None), TimeoutError("timed out")):
            with self.assertRaises(SystemExit) as end:
                self.cached(error)
            self.assertTrue(str(end.exception).startswith(URL + ": "), end.exception)
            self.assertIn(str(error), str(end.exception))
        for error in (TimeoutError(), ConnectionResetError()):
            with self.assertRaises(SystemExit) as end:
                self.cached(error)
            self.assertEqual(str(end.exception), f"{URL}: {type(error).__name__}")


if __name__ == "__main__":
    unittest.main()
