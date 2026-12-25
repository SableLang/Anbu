#!/usr/bin/env python3
"""Fetch CommonMark's own test suite and digest it into cases for
MarkdownConformanceTests to ask of CodeMarkup's reader (#557).

    python3 -I tools/conformance/markdown/fetch.py
    python3 -I tools/conformance/markdown/fetch.py --out /some/dir
    python3 -I tools/conformance/markdown/fetch.py --run

It downloads the examples of CommonMark 0.31.2 (spec.json, from
spec.commonmark.org, CC-BY-SA 4.0), pinned by its SHA-256. It is JSON, read
as data; nothing in it is run.

What it writes, under <out> (default tools/conformance/data/markdown):

    REVISION   the spec's version, address and SHA-256
    cases.tsv  one example a line, tab-separated: its number, its section,
               the Markdown and the HTML CommonMark's renderer writes,
               each with backslash, tab and line break escaped as \\\\, \\t
               and \\n

With --run it then runs `sable test MarkdownConformanceTests` (the
`sable` on PATH, or SABLE) and lists the examples that fail: those
tests/Controls.Advanced/CodeMarkup/MarkdownDifferences.txt does not name, and those it names that
agree now.

Python 3's standard library only.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import download  # noqa: E402 (tools/conformance/download.py)

VERSION = "0.31.2"
URL = "https://spec.commonmark.org/0.31.2/spec.json"
SHA256 = "d431b29d97b6f73e69d547109cf5081578fac931e72afe95639ebe766c1b2a20"

ROOT = pathlib.Path(__file__).resolve().parents[3]


def escaped(text):
    return text.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def fetch(out):
    request = urllib.request.Request(URL, headers={"User-Agent": "anbu-conformance"})
    data = download.read(request)
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        sys.exit(f"{URL}: SHA-256 {digest}, not the pinned {SHA256}")

    examples = json.loads(data.decode("utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    for example in examples:
        number = int(example["example"])
        section = str(example["section"]).replace("\t", " ").replace("\n", " ")
        lines.append(f"{number}\t{section}\t{escaped(example['markdown'])}\t{escaped(example['html'])}\n")

    (out / "cases.tsv").write_text("".join(lines), encoding="utf-8", newline="\n")
    (out / "REVISION").write_text(f"CommonMark {VERSION} {URL} {SHA256}\n", encoding="utf-8", newline="\n")
    print(f"CommonMark {VERSION}: {len(lines)} examples, sha256 {SHA256}, to {out}")


def run():
    sable = os.environ.get("SABLE", "sable")
    result = subprocess.run([sable, "test", "-j", "2", "MarkdownConformanceTests"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    output = result.stdout + result.stderr
    failed = sorted(set(re.findall(r"commonMarkExample\((\d+)\) \.\.\. FAILED", output)), key=int)
    for line in output.splitlines():
        if line.startswith("test result"):
            print(line)
    if failed:
        print("failing:", " ".join(failed))
    else:
        print("every example agrees, or is a difference tests/Controls.Advanced/CodeMarkup/MarkdownDifferences.txt names")
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "tools/conformance/data/markdown"))
    parser.add_argument("--run", action="store_true", help="run MarkdownConformanceTests afterwards and list what fails")
    arguments = parser.parse_args()
    fetch(pathlib.Path(arguments.out))
    if arguments.run:
        sys.exit(run())


if __name__ == "__main__":
    main()
