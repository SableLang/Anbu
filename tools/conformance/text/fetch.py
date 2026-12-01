#!/usr/bin/env python3
"""Fetch the Unicode test file of UAX #14 line breaking, for
LineBreakConformanceTests to wrap through Anbu.Text.

    python3 -I tools/conformance/text/fetch.py
    python3 -I tools/conformance/text/fetch.py --out /some/dir

It downloads LineBreakTest.txt of Unicode 16.0.0, the version of the
tables Sable 0.6.0's line breaker (Sable.Text's LineBreaks.sb) is built
from, checks its SHA-256, and writes it to <out> (default
tools/conformance/data/text) with a REVISION file naming the version and
the digest. Nothing is run: the file is data, read by the test.

Python 3's standard library only.
"""

import argparse
import hashlib
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_OUT = HERE.parent / "data" / "text"

VERSION = "16.0.0"
URL = f"https://www.unicode.org/Public/{VERSION}/ucd/auxiliary/LineBreakTest.txt"
SHA256 = "910759a611a479f37df4f535d2e64d7589be3c5ac5f7491cf1fb4fa4cdb211e9"

# A generic client name: never anything about the user or their project.
USER_AGENT = "anbu-conformance-fetch/1 (python-urllib)"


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
    (out / "REVISION").write_text(f"unicode {VERSION} LineBreakTest.txt {SHA256}\n", encoding="utf-8")
    cases = sum(1 for line in data.decode("utf-8").splitlines() if line.split("#", 1)[0].strip())
    print(f"LineBreakTest.txt of Unicode {VERSION} ({SHA256[:12]}): {cases} cases, written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
