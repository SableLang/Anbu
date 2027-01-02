#!/usr/bin/env python3
"""Fetch the Unicode test file of UAX #14 line breaking, for
LineBreakConformanceTests to wrap through Anbu.Text, and the
web-platform-tests cases of CSS white-space processing that need no font,
for WhiteSpaceConformanceTests.

    python3 -I tools/conformance/text/fetch.py
    python3 -I tools/conformance/text/fetch.py --out /some/dir

It downloads LineBreakTest.txt of Unicode 16.0.0, the version of the
tables Sable 0.7.0's line breaker (Sable.Text's LineBreaks.sb) is built
from, checks its SHA-256, and writes it to <out> (default
tools/conformance/data/text) with a REVISION file naming the version and
the digest.

Then it lists web-platform-tests' css/css-text/white-space/ at the pinned
WPT_REVISION and reads every test in it, in whatever folder below it and
whichever of HTML's endings it has, but no reference or support file. The
listing is held to WPT_LISTING_SHA256 and each file to the name git gives it
there; both are kept in <out>/cache. The cases that need no font are
the testharness.js ones that compare two spans' offsetWidth: a span of
text written with white space to collapse beside the same text written
collapsed, equal in any font. Each pair goes to white-space.tsv as
'name<TAB>test<TAB>reference', the texts with their character references
decoded and escaped ('\\', '\n', '\t', '\r'). Every test file goes to
white-space-files.tsv as 'file<TAB>cases<TAB>assertions not read', so that
the test can say which files it did not run, or not whole (reftests, which
need a renderer and the Ahem font, crash tests, and assertions of another
shape). Nothing is run: every file is data, read by awk-like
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

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import download  # noqa: E402 (tools/conformance/download.py)

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_OUT = HERE.parent / "data" / "text"

VERSION = "16.0.0"
URL = f"https://www.unicode.org/Public/{VERSION}/ucd/auxiliary/LineBreakTest.txt"
SHA256 = "910759a611a479f37df4f535d2e64d7589be3c5ac5f7491cf1fb4fa4cdb211e9"

# web-platform-tests at the commit the white-space cases are read at.
WPT_REVISION = "e18fbe34b8b26992a6908709dcdbc29f663f9228"
WPT_DIRECTORY = "css/css-text/white-space"
WPT_LISTING = f"https://api.github.com/repos/web-platform-tests/wpt/git/trees/{WPT_REVISION}%3A{WPT_DIRECTORY.replace('/', '%2F')}?recursive=1"
# Over a line of each file's path, a space and git's name for it, sorted.
WPT_LISTING_SHA256 = "080662a2261094b288ee898b339988a439c4b38961b101b51a3862008bfa3f73"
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
# Every assertion of testharness.js, and of check-layout-th.js, whose are
# attributes.
ASSERTION = re.compile(r"\bassert_\w+\s*\(|\bdata-(?:expected|offset|total)-[\w-]+\s*=")


def listed(data):
    """git's name for each file of the listing, by its path."""
    try:
        listing = json.loads(data.decode("utf-8"))
        files = {entry["path"]: entry["sha"] for entry in listing["tree"] if entry["type"] == "blob"}
    except (ValueError, KeyError, TypeError) as error:
        raise download.Refused(f"no listing of a tree: {error!r}") from None
    found = hashlib.sha256("".join(f"{path} {files[path]}\n" for path in sorted(files)).encode("utf-8")).hexdigest()
    if found != WPT_LISTING_SHA256:
        raise download.Refused(f"SHA-256 {found} over its {len(files)} names, expected {WPT_LISTING_SHA256}")
    return files


def is_test(path):
    folder, _, name = path.rpartition("/")
    stem, _, ending = name.rpartition(".")
    if ending not in ("html", "htm", "xht", "xhtml") or stem.endswith("-ref"):
        return False
    return not {"reference", "support", "resources", "tools"} & set(folder.split("/"))


def pages(cache):
    """Each test of the directory by its path, and its text."""
    # GitHub's API allows 60 unauthenticated requests an hour per address,
    # which shared CI runners run out of; the workflow's own token, where
    # there is one, is sent to that host and no other.
    token = os.environ.get("GITHUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    files, _ = download.cached(WPT_LISTING, cache / "white-space.json", listed, headers=headers)
    found = {}
    for path in sorted(filter(is_test, files)):
        data, _ = download.cached(f"{WPT_RAW}/{path}", cache / "white-space" / path, download.git_blob(files[path]))
        # HTML's own newline normalization, before anything reads the text.
        found[path] = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return found


def escape(text):
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")


def width_cases(name, source):
    """The rows of white-space.tsv a page gives, and how many of its
    assertions are in none."""
    spans = {ident: html.unescape(text) for ident, text in SPAN.findall(source)}
    rows = {}
    read = 0
    for test, reference in WIDTHS.findall(source):
        # A span whose text holds markup is not plain text.
        if any(ident not in spans or "<" in spans[ident] for ident in (test, reference)):
            continue
        read += 1
        rows[test, reference] = f"{name}#{test}={reference}\t{escape(spans[test])}\t{escape(spans[reference])}\n"
    return list(rows.values()), len(ASSERTION.findall(source)) - read


def white_space(sources, out):
    """Writes white-space.tsv and white-space-files.tsv; returns the counts
    of cases, files and assertions not read."""
    rows = []
    files = []
    not_read = 0
    for name, source in sources.items():
        cases, others = width_cases(name, source)
        rows += cases
        not_read += others
        files.append(f"{name}\t{len(cases)}\t{others}\n")
    (out / "white-space.tsv").write_text("".join(rows), encoding="utf-8", newline="\n")
    (out / "white-space-files.tsv").write_text("".join(files), encoding="utf-8", newline="\n")
    return len(rows), len(files), not_read


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT, help="the folder to write (default: %(default)s)")
    args = parser.parse_args(argv)
    out = args.out.resolve()
    # Everything is had before anything is written, so that what is there is
    # whole and what its REVISION says.
    data, _ = download.cached(URL, out / "cache" / f"LineBreakTest-{VERSION}.txt", download.sha256(SHA256))
    sources = pages(out / "cache")
    (out / "LineBreakTest.txt").write_bytes(data)
    cases = sum(1 for line in data.decode("utf-8").splitlines() if line.split("#", 1)[0].strip())
    print(f"LineBreakTest.txt of Unicode {VERSION} ({SHA256[:12]}): {cases} cases, written to {out}")
    pairs, files, not_read = white_space(sources, out)
    (out / "REVISION").write_text(
        f"unicode {VERSION} LineBreakTest.txt {SHA256}\nweb-platform-tests {WPT_REVISION} {WPT_DIRECTORY}\n", encoding="utf-8", newline="\n"
    )
    print(f"{WPT_DIRECTORY} at {WPT_REVISION[:12]}: {files} files, {pairs} width cases, {not_read} assertions not read, written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
