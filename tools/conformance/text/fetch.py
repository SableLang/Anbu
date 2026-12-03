#!/usr/bin/env python3
"""Fetch the Unicode test file of UAX #14 line breaking, for
LineBreakConformanceTests to wrap through Anbu.Text, and the
web-platform-tests cases of CSS white-space processing that need no font,
for WhiteSpaceConformanceTests.

    python3 -I tools/conformance/text/fetch.py
    python3 -I tools/conformance/text/fetch.py --out /some/dir

It downloads LineBreakTest.txt of Unicode 16.0.0, the version of the
tables Sable 0.6.0's line breaker (Sable.Text's LineBreaks.sb) is built
from, checks its SHA-256, and writes it to <out> (default
tools/conformance/data/text) with a REVISION file naming the version and
the digest.

Then it lists web-platform-tests' css/css-text/white-space/ at the pinned
WPT_REVISION and reads every test in it. The cases that need no font are
the testharness.js ones that compare two spans' offsetWidth: a span of
text written with white space to collapse beside the same text written
collapsed, equal in any font. Each pair goes to white-space.tsv as
'name<TAB>test<TAB>reference', the texts with their character references
decoded and escaped ('\\', '\n', '\t', '\r'). Every test file goes to
white-space-files.tsv as 'file<TAB>cases', so that the test can say which
files it did not run (reftests, which need a renderer and the Ahem font,
and crash tests). Nothing is run: every file is data, read by awk-like
regular expressions here and by the test.

Python 3's standard library only.
"""

import argparse
import hashlib
import html
import json
import os
import pathlib
import re
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_OUT = HERE.parent / "data" / "text"

VERSION = "16.0.0"
URL = f"https://www.unicode.org/Public/{VERSION}/ucd/auxiliary/LineBreakTest.txt"
SHA256 = "910759a611a479f37df4f535d2e64d7589be3c5ac5f7491cf1fb4fa4cdb211e9"

# A generic client name: never anything about the user or their project.
USER_AGENT = "anbu-conformance-fetch/1 (python-urllib)"

# web-platform-tests at the commit the white-space cases are read at.
WPT_REVISION = "e18fbe34b8b26992a6908709dcdbc29f663f9228"
WPT_DIRECTORY = "css/css-text/white-space"
WPT_LISTING = f"https://api.github.com/repos/web-platform-tests/wpt/contents/{WPT_DIRECTORY}?ref={WPT_REVISION}"
WPT_RAW = f"https://raw.githubusercontent.com/web-platform-tests/wpt/{WPT_REVISION}/{WPT_DIRECTORY}"

# '<div id="test1" class="test"><span>text</span></div>', the shape every
# offsetWidth case writes its spans in.
SPAN = re.compile(r"""<div\s+id=['"]([^'"]+)['"][^>]*>\s*<span>(.*?)</span>\s*</div>""", re.S)
# 'assert_equals(document.getElementById('a').firstChild.offsetWidth,
#  document.getElementById('b').firstChild.offsetWidth)'.
WIDTHS = re.compile(
    r"""assert_equals\(\s*document\.getElementById\(['"]([^'"]+)['"]\)\.firstChild\.offsetWidth\s*,"""
    r"""\s*document\.getElementById\(['"]([^'"]+)['"]\)\.firstChild\.offsetWidth\s*\)"""
)


def get(url):
    headers = {"User-Agent": USER_AGENT}
    # GitHub's API allows 60 unauthenticated requests an hour per address,
    # which shared CI runners run out of; the workflow's own token, where
    # there is one, is sent to that host and no other.
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request) as response:  # noqa: S310 (https only)
        return response.read()


def escape(text):
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")


def white_space(out):
    """Writes white-space.tsv and white-space-files.tsv; returns the counts."""
    listing = json.loads(get(WPT_LISTING).decode("utf-8"))
    names = sorted(
        entry["name"]
        for entry in listing
        if entry.get("type") == "file" and entry["name"].endswith(".html") and not entry["name"].endswith("-ref.html")
    )
    rows = []
    files = []
    for name in names:
        source = get(f"{WPT_RAW}/{name}").decode("utf-8")
        # HTML's own newline normalisation, before anything reads the text.
        source = source.replace("\r\n", "\n").replace("\r", "\n")
        spans = {ident: html.unescape(text) for ident, text in SPAN.findall(source)}
        seen = set()
        count = 0
        for test, reference in WIDTHS.findall(source):
            if (test, reference) in seen or test not in spans or reference not in spans:
                continue
            seen.add((test, reference))
            # A span whose text holds markup is not plain text.
            if "<" in spans[test] or "<" in spans[reference]:
                continue
            rows.append(f"{name}#{test}={reference}\t{escape(spans[test])}\t{escape(spans[reference])}\n")
            count += 1
        files.append(f"{name}\t{count}\n")
    (out / "white-space.tsv").write_text("".join(rows), encoding="utf-8")
    (out / "white-space-files.tsv").write_text("".join(files), encoding="utf-8")
    return len(rows), len(files)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    out = args.out.resolve()
    request = urllib.request.Request(URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request) as response:  # noqa: S310 (https only)
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        sys.exit(f"{URL}: SHA-256 {digest}, expected {SHA256}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "LineBreakTest.txt").write_bytes(data)
    cases = sum(1 for line in data.decode("utf-8").splitlines() if line.split("#", 1)[0].strip())
    print(f"LineBreakTest.txt of Unicode {VERSION} ({SHA256[:12]}): {cases} cases, written to {out}")
    pairs, files = white_space(out)
    (out / "REVISION").write_text(
        f"unicode {VERSION} LineBreakTest.txt {SHA256}\nweb-platform-tests {WPT_REVISION} {WPT_DIRECTORY}\n", encoding="utf-8"
    )
    print(f"{WPT_DIRECTORY} at {WPT_REVISION[:12]}: {files} files, {pairs} width cases, written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
