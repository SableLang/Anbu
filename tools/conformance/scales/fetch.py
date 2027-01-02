#!/usr/bin/env python3
"""Fetch d3's tick and nice tests and digest them into cases for
ScaleConformanceTests to ask of Anbu.Charts' scales.

    python3 -I tools/conformance/scales/fetch.py
    python3 -I tools/conformance/scales/fetch.py --out /some/dir

It downloads six test files, each pinned by its SHA-256: d3-array 3.2.4's
ticks, tickIncrement and tickStep tests, and d3-scale 4.0.2's linear, log and
utcTime tests (ISC license). They are JavaScript, and none of it is run or
evaluated: each assertion of a shape this script knows is read with a
regular expression, and its numbers are parsed as numbers (NaN, Infinity and
-Infinity included). An assertion of another shape is not a case, but a row of
skipped.tsv, as one of a known shape that is left out is: cases.tsv and
skipped.tsv together have every assertion of the six files. What is recognized:

    ticks        assert.deepStrictEqual(ticks(a, b, n), [ ... ])
    increment    assert.strictEqual(tickIncrement(a, b, n), x)
    step         assert.strictEqual(tickStep(a, b, n), x)
    nice         scaleLinear().domain([a, b]).nice(n?).domain(), [c, d]
    logticks     scaleLog().domain([a, b]).ticks(n?)(.map(round))?, [ ... ](.reverse())?
                 and the same on a `const s = scaleLog();` of the test
    utcticks     const x = scaleUtc().domain([utc(...), utc(...)]); then
                 x.ticks(n), [utc(...), ...] with a whole-number count

What it writes, under <out> (default tools/conformance/data/scales):

    REVISION     the files' releases and SHA-256s
    cases.tsv    one case a line, tab-separated:
                   kind      as above
                   name      file:line of the assertion
                   args      the arguments, comma-separated
                   expected  the expected numbers, comma-separated; a
                             utc(...) is its milliseconds since 1970
                   rounded   1 where d3 rounds both sides to 1e-12 first
    skipped.tsv  name, reason: each assertion that is no case

Everything downloaded is untrusted data, read as text. Python 3's standard
library only.
"""

import argparse
import bisect
import pathlib
import re
import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent))
import download  # noqa: E402 (tools/conformance/download.py)

FILES = [
    ("d3-array/v3.2.4", "test/ticks-test.js", "d3f0b86906240b86b7969255eb2cebb781151eb679b74dea6aedfe5c347e4ac8"),
    ("d3-array/v3.2.4", "test/tickIncrement-test.js", "09e7c3ed8b1a2ffe1abb0713096ce4a51ea6dc80509c3c91a078b5646aa633ee"),
    ("d3-array/v3.2.4", "test/tickStep-test.js", "ee2d2e3d9ba4e6f0771759a460c1c873de85a4d82186f89f51e64f0bd051bc75"),
    ("d3-scale/v4.0.2", "test/linear-test.js", "8639cc496c0cc23aee24a0d605a54a9fb57caf5dc598a512d7d858d6a0319254"),
    ("d3-scale/v4.0.2", "test/log-test.js", "65cf5885778400d85db5596d6c54f69d517d5a99323224350427717ae0f75fbe"),
    ("d3-scale/v4.0.2", "test/utcTime-test.js", "c74c6f2343ccd134087d189c261a190fff5d84d10d872936aa98b40a6fec783b"),
]

NUMBER = r"-?(?:NaN|Infinity|\d+(?:\.\d+)?(?:e[+-]?\d+)?|\.\d+(?:e[+-]?\d+)?)"


def number(text):
    text = text.strip()
    if not re.fullmatch(NUMBER, text):
        raise ValueError(text)
    if text in ("NaN", "-NaN"):
        return float("nan")
    return float(text)


def numbers(text):
    text = text.strip()
    if not text:
        return []
    return [number(part) for part in text.split(",") if part.strip()]


def write(value):
    if value != value:
        return "nan"
    if value == float("inf"):
        return "inf"
    if value == float("-inf"):
        return "-inf"
    return repr(value)


def whole(value):
    return value == value and abs(value) != float("inf") and value == int(value)


def utc(text):
    # d3's test helper utc(year, month, day = 1, hours = 0, ...), month from 0.
    parts = [int(part) for part in text.split(",")]
    year, month, day, hour, minute, second, millisecond = (parts + [1, 0, 0, 0, 0][len(parts) - 2:])[:7]
    # Overflowing fields carry, as Date.UTC's do (a month of 12 is January).
    year += month // 12
    month = month % 12
    days = days_from_civil(year, month + 1, 1) + day - 1
    return ((days * 24 + hour) * 60 + minute) * 60000 + second * 1000 + millisecond


def days_from_civil(year, month, day):
    # Howard Hinnant's days_from_civil: the proleptic Gregorian calendar,
    # any year, 0 included.
    year -= month <= 2
    era = (year if year >= 0 else year - 399) // 400
    year_of_era = year - era * 400
    day_of_year = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    day_of_era = year_of_era * 365 + year_of_era // 4 - year_of_era // 100 + day_of_year
    return era * 146097 + day_of_era - 719468


def fetch(repository, path, digest):
    url = f"https://raw.githubusercontent.com/d3/{repository.split('/')[0]}/{repository.split('/')[1]}/{path}"
    return download.pinned(url, download.sha256(digest)).decode("utf-8")


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


ASSERTION = re.compile(r"(?<![\w.])assert\w*(?:\.\w+)?\(")


def digest(name, text, cases, skipped):
    short = name.split("/")[-1]
    # Comments made blank, each character for one, so that the lines stay.
    text = re.sub(r"(?m)^([ \t]*)(//.*)$", lambda line: line.group(1) + " " * len(line.group(2)), text)
    assertions = [match.start() for match in ASSERTION.finditer(text)]
    known = set()

    def place(offset):
        """The name of the assertion that something is found in, which is
        then a case or skipped with a reason of its own."""
        at = bisect.bisect_right(assertions, offset) - 1
        if at >= 0:
            known.add(assertions[at])
        return f"{short}:{line_of(text, offset)}"

    for match in re.finditer(r"assert\.deepStrictEqual\(ticks\(([^)]*)\), \[([^\]]*)\]\);", text):
        where = place(match.start())
        try:
            args = numbers(match.group(1))
            expected = numbers(match.group(2))
        except ValueError as error:
            skipped.append((where, f"not a number: {error}"))
            continue
        if not whole(args[2]):
            skipped.append((where, "the count is not a whole number: Anbu's count is an Int"))
            continue
        cases.append(("ticks", where, args, expected, 0))
    for kind, function in (("increment", "tickIncrement"), ("step", "tickStep")):
        for match in re.finditer(r"assert\.strictEqual\(" + function + r"\(([^)]*)\), (" + NUMBER + r")\);", text):
            where = place(match.start())
            try:
                args = numbers(match.group(1))
                expected = [number(match.group(2))]
            except ValueError as error:
                skipped.append((where, f"not a number: {error}"))
                continue
            if not whole(args[2]):
                skipped.append((where, "the count is not a whole number: Anbu's count is an Int"))
                continue
            cases.append((kind, where, args, expected, 0))
    for match in re.finditer(r"scaleLinear\(\)\.domain\(\[([^\]]*)\]\)\.nice\((\d*)\)\.domain\(\), \[([^\]]*)\]\)", text):
        where = place(match.start())
        try:
            domain = numbers(match.group(1))
            expected = numbers(match.group(3))
        except ValueError as error:
            skipped.append((where, f"not a number: {error}"))
            continue
        if len(domain) != 2:
            skipped.append((where, "a domain of more than two values"))
            continue
        count = float(match.group(2) or 10)
        cases.append(("nice", where, domain + [count], expected, 0))
    log_scale = re.compile(r"(?:scaleLog\(\)|\bs)\.domain\(\[([^\]]*)\]\)\.ticks\((\d*)\)(\.map\(round\))?, \[([^\]]*)\](\.reverse\(\))?\)")
    for match in log_scale.finditer(text):
        block_start = text.rfind("\nit(", 0, match.start())
        block = text[block_start:match.start()]
        if not match.group(0).startswith("scaleLog") and "const s = scaleLog();" not in block:
            continue
        where = place(match.start())
        if ".base(" in block:
            skipped.append((where, "a base other than 10"))
            continue
        try:
            domain = numbers(match.group(1))
            expected = numbers(match.group(4))
        except ValueError as error:
            skipped.append((where, f"not a number: {error}"))
            continue
        if match.group(5):
            expected.reverse()
        count = float(match.group(2) or 10)
        cases.append(("logticks", where, domain + [count], expected, 1 if match.group(3) else 0))
    for block_match in re.finditer(r"\nit\(\"[^\"]*\", \(\) => \{\n(.*?)\n\}\);", text, re.S):
        block = block_match.group(1)
        scale = re.search(r"const x = scaleUtc\(\)\.domain\(\[utc\(([^)]*)\), utc\(([^)]*)\)\]\);", block)
        if not scale:
            continue
        for match in re.finditer(r"x\.ticks\(([^)]*)\), \[(.*?)\]\);", block, re.S):
            where = place(block_match.start(1) + match.start())
            if not re.fullmatch(r"\d+", match.group(1).strip()):
                skipped.append((where, f"ticks({match.group(1).strip()}): an interval, not a count"))
                continue
            dates = re.findall(r"utc\(([^)]*)\)", match.group(2))
            expected = [float(utc(date)) for date in dates]
            domain = [float(utc(scale.group(1))), float(utc(scale.group(2)))]
            cases.append(("utcticks", where, domain + [float(match.group(1))], expected, 0))
    for start in assertions:
        if start not in known:
            skipped.append((f"{short}:{line_of(text, start)}", "a shape the script does not read"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    root = pathlib.Path(__file__).resolve().parents[3]
    parser.add_argument("--out", default=str(root / "tools/conformance/data/scales"), help="the folder to write (default: %(default)s)")
    out = pathlib.Path(parser.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    cases = []
    skipped = []
    revision = []
    for repository, path, sha in FILES:
        text = fetch(repository, path, sha)
        revision.append(f"{repository} {path} {sha}")
        digest(f"{repository}/{path}", text, cases, skipped)
    with open(out / "cases.tsv", "w", encoding="utf-8") as file:
        for kind, name, args, expected, rounded in cases:
            file.write("\t".join([kind, name, ",".join(write(a) for a in args), ",".join(write(e) for e in expected), str(rounded)]) + "\n")
    with open(out / "skipped.tsv", "w", encoding="utf-8") as file:
        for name, reason in skipped:
            file.write(f"{name}\t{reason}\n")
    (out / "REVISION").write_text("\n".join(revision) + "\n", encoding="utf-8")
    print(f"{len(cases)} cases, {len(skipped)} skipped, in {out}")


if __name__ == "__main__":
    main()
