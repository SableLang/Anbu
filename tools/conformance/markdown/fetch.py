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
agree now. The tests read the default place, so --run is refused with
another --out. A run that fails for another reason, or in which no example ran,
says so with what `sable test` wrote.

Python 3's standard library only.
"""

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import download  # noqa: E402 (tools/conformance/download.py)

VERSION = "0.31.2"
URL = "https://spec.commonmark.org/0.31.2/spec.json"
SHA256 = "d431b29d97b6f73e69d547109cf5081578fac931e72afe95639ebe766c1b2a20"

ROOT = pathlib.Path(__file__).resolve().parents[3]
DEFAULT_OUT = ROOT / "tools" / "conformance" / "data" / "markdown"


def escaped(text):
    return text.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def fetch(out):
    data = download.pinned(URL, download.sha256(SHA256))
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
    try:
        result = subprocess.run([sable, "test", "-j", "2", "MarkdownConformanceTests"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as error:
        sys.exit(f"{sable}: {error.strerror}: the tests need the Sable toolchain, on PATH or named by SABLE")
    output = result.stdout + result.stderr
    examples = re.findall(r"commonMarkExample\((.*?)\) \.\.\. (\w+)", output)
    failed = sorted({int(number) for number, what in examples if what == "FAILED" and number.isdigit()})
    passed = sum(1 for _, what in examples if what == "ok")
    if failed:
        for line in output.splitlines():
            if line.startswith("test result"):
                print(line)
        print("failing:", *failed)
    elif result.returncode != 0:
        print(output.rstrip("\n"))
        print(f"`sable test` failed (exit status {result.returncode}), and no example did")
    elif passed == 0 or passed < len(examples):
        print(output.rstrip("\n"))
        print(f"{len(examples) - passed} examples were skipped and {passed} ran: nothing is known of the others")
        return 1
    else:
        print(f"every example agrees ({passed}), or is a difference tests/Controls.Advanced/CodeMarkup/MarkdownDifferences.txt names")
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT, help="the folder to write (default: %(default)s)")
    parser.add_argument("--run", action="store_true", help="run MarkdownConformanceTests afterwards and list what fails")
    arguments = parser.parse_args()
    if arguments.run and arguments.out.resolve() != DEFAULT_OUT:
        parser.error(f"--run with --out {arguments.out}: the tests read {DEFAULT_OUT} and no other place")
    fetch(arguments.out)
    if arguments.run:
        sys.exit(run())


if __name__ == "__main__":
    main()
