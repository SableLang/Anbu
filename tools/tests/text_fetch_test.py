"""What tools/conformance/text/fetch.py takes of the white-space tests, over a
made-up directory. No network."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import tempfile
import unittest
import urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("text_fetch", os.path.join(HERE, "..", "conformance", "text", "fetch.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)

WIDTHS = "assert_equals(document.getElementById('%s').firstChild.offsetWidth, document.getElementById('ref').firstChild.offsetWidth);"
PAGE = "<div id='a'><span>x\r\ny&#x20;</span></div><div id='b'><span>x<b>y</b></span></div><div id='ref'><span>x y</span></div>"
BREAKS = b"# comment\n\xc3\x97 0041 \xc3\xb7\n"
PAGES = {
    "one.html": (PAGE + WIDTHS % "a").encode(),
    # A span that holds markup, one that is not there and another assertion.
    "sub/part.htm": (PAGE + WIDTHS % "a" + WIDTHS % "b" + WIDTHS % "c" + "assert_equals(1, 1)").encode(),
    "drawn.xht": b"<link rel='match' href='reference/drawn-ref.xht'/>",
    "layout.xhtml": b"<p data-expected-width='5' data-offset-x=\"1\"></p>",
}
OTHERS = ["one-ref.html", "reference/a.html", "sub/support/a.html", "font.woff", "META.yml"]


def git_name(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Text(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = pathlib.Path(folder.name)
        names = {path: git_name(data) for path, data in PAGES.items()} | {path: "0" * 40 for path in OTHERS}
        self.answers = {f"{fetch.WPT_RAW}/{path}": data for path, data in PAGES.items()}
        self.answers[fetch.URL] = BREAKS
        self.answers[fetch.WPT_LISTING] = json.dumps({"tree": [{"path": path, "sha": name, "type": "blob"} for path, name in names.items()] + [{"path": "sub", "sha": "1", "type": "tree"}]}).encode()
        listing = "".join(f"{path} {names[path]}\n" for path in sorted(names))
        for name, value in (("SHA256", BREAKS), ("WPT_LISTING_SHA256", listing.encode())):
            patch = mock.patch.object(fetch, name, hashlib.sha256(value).hexdigest())
            patch.start()
            self.addCleanup(patch.stop)

    def run_it(self):
        asked = []

        def read(request, *_):
            asked.append(request)
            answer = self.answers[request.full_url]
            if isinstance(answer, Exception):
                raise answer
            return answer

        with mock.patch.object(fetch.download, "read", read), contextlib.redirect_stdout(io.StringIO()):
            fetch.main(["--out", str(self.out)])
        return asked

    def test_each_test_of_every_ending_and_folder_is_a_row(self):
        self.run_it()
        self.assertEqual((self.out / "white-space-files.tsv").read_text(), "drawn.xht\t0\t0\nlayout.xhtml\t0\t2\none.html\t1\t0\nsub/part.htm\t1\t3\n")
        self.assertEqual((self.out / "white-space.tsv").read_text(), "one.html#a=ref\tx\\ny \tx y\nsub/part.htm#a=ref\tx\\ny \tx y\n")
        self.assertEqual((self.out / "LineBreakTest.txt").read_bytes(), BREAKS)
        self.assertEqual(self.run_it(), [], "the second run has it all in the cache")

    def test_the_token_goes_to_the_listing_alone(self):
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "made-up"}):
            asked = self.run_it()
        self.assertEqual([request.full_url for request in asked if request.has_header("Authorization")], [fetch.WPT_LISTING])

    def test_what_cannot_be_had_ends_the_run_with_nothing_written(self):
        page = f"{fetch.WPT_RAW}/sub/part.htm"
        other = json.dumps({"tree": []}).encode()
        for url, answer in ((page, urllib.error.HTTPError(page, 503, "busy", None, None)), (page, b"another page"), (fetch.WPT_LISTING, other), (fetch.WPT_LISTING, b"<html>")):
            with self.subTest(url=url, answer=answer), mock.patch.dict(self.answers, {url: answer}):
                for old in (self.out / "cache").glob("*.json"):
                    old.unlink()
                with self.assertRaises(SystemExit) as end:
                    self.run_it()
                self.assertTrue(str(end.exception).startswith(url + ": "), end.exception)
                self.assertEqual([path.name for path in self.out.iterdir()], ["cache"])


if __name__ == "__main__":
    unittest.main()
