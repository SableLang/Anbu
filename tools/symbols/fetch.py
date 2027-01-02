#!/usr/bin/env python3
"""Write Anbu.Symbols' data from the Material Design Icons release (#661).

    python3 -I tools/symbols/fetch.py
    python3 -I tools/symbols/fetch.py --archive /some/svg-7.4.47.tgz --license /some/LICENSE-2.0.txt
    python3 -I tools/symbols/fetch.py --check

It downloads @mdi/svg 7.4.47 from the npm registry, pinned by its SHA-256,
and reads it in memory, as data: nothing in it is unpacked or run. The
icons' license is the release's own ("Pictogrammers Free License": Apache
2.0, but for those redistributed under licenses of their own, which it does
not name); its text is written beside the data.

What it writes, under src/Symbols:

    MaterialDesignIcons.tsv      one icon a line, by name, tab-separated:
                                 its name; its aliases and tags, lower case,
                                 comma-separated; its path on a 24-square grid
    MaterialDesignIcons.LICENSE  the release's license
    Apache-2.0.LICENSE           the text of the license that one names, from
                                 the Apache Software Foundation, pinned too

Icons the release marks as deprecated are left out: those that have been
renamed, and most brands' logos. Some marks of other companies are not marked
so and remain (`bluetooth`, `cast-variant`). With --check it writes nothing, and fails when
the files are not what it would write.

Python 3's standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import re
import sys
import tarfile

sys.path.append(str(pathlib.Path(__file__).resolve().parents[1] / "conformance"))
import download  # noqa: E402 (tools/conformance/download.py)

URL = "https://registry.npmjs.org/@mdi/svg/-/svg-7.4.47.tgz"
SHA256 = "de92e5dc9ce46c392ab5c53aa7190b19f82b40cb48872a083f788c7e13e91fef"
LICENSE_URL = "https://www.apache.org/licenses/LICENSE-2.0.txt"
LICENSE_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
# What it writes: the tests hold the committed files to these, as nobody edits
# them. They change with the release.
WRITTEN = {
    "MaterialDesignIcons.tsv": "c68cb4dbdad09502c71b41cc6bc939a7db7b0b44445dffd5679fc3d1491772b3",
    "MaterialDesignIcons.LICENSE": "3bae6305bcaa6d10219b999f65c342034c2d40b1c0e8567fa08605e73ccba829",
    "Apache-2.0.LICENSE": LICENSE_SHA256,
}
OUT = pathlib.Path(__file__).resolve().parents[2] / "src" / "Symbols"

# Every file of the release is this and nothing else; one that is not stops
# the script rather than losing what it draws.
SVG = re.compile(
    r'<svg xmlns="http://www\.w3\.org/2000/svg" id="[^"]*" viewBox="0 0 24 24">'
    r'<path d="([MmLlHhVvCcSsQqTtAaZz0-9 ,.+-]+)" /></svg>'
)


def digest(archive: bytes) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as release:
        files = {member.name: release.extractfile(member).read() for member in release if member.isfile()}

    lines = []
    for icon in json.loads(files["package/meta.json"]):
        if icon["deprecated"]:
            continue

        name = icon["name"]
        found = SVG.fullmatch(files[f"package/svg/{name}.svg"].decode().strip())
        if not found or not re.fullmatch(r"[a-z0-9-]+", name):
            sys.exit(f"{name}: not one path on a 24-square grid")

        words = dict.fromkeys(word.strip().lower() for word in icon["aliases"] + icon["tags"])
        if any(re.search(r"[\t\r\n,]", word) for word in words):
            sys.exit(f"{name}: an alias or tag with a separator in it")

        lines.append((name, ",".join(words), found[1]))

    lines.sort()
    return {
        "MaterialDesignIcons.tsv": "".join("\t".join(line) + "\n" for line in lines).encode(),
        # As git checks it out (.gitattributes): the release has CRLF.
        "MaterialDesignIcons.LICENSE": files["package/LICENSE"].replace(b"\r\n", b"\n"),
    }


def pinned(given: pathlib.Path | None, url: str, sha256: str) -> bytes:
    """A file already downloaded, or a download, of this SHA-256."""
    accept = download.sha256(sha256)
    if given is None:
        return download.pinned(url, accept)
    try:
        return accept(given.read_bytes())
    except OSError as error:
        sys.exit(f"{given}: {error.strerror}")
    except download.Refused as why:
        sys.exit(f"{given}: it is not what is pinned: {why}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", type=pathlib.Path, help="the release, already downloaded")
    parser.add_argument("--license", type=pathlib.Path, help="the Apache License 2.0, already downloaded")
    parser.add_argument("--check", action="store_true", help="write nothing; fail when the files differ")
    options = parser.parse_args()

    files = digest(pinned(options.archive, URL, SHA256))
    files["Apache-2.0.LICENSE"] = pinned(options.license, LICENSE_URL, LICENSE_SHA256)
    wrong = []
    for name, data in files.items():
        path = OUT / name
        if options.check:
            if not path.is_file():
                wrong.append(f"{path}: it is missing")
            elif path.read_bytes() != data:
                wrong.append(f"{path}: it is not what this script writes")
        else:
            download.replace(path, data)
        lines = data.count(b"\n")
        print(f"{name}: {len(data):,} bytes, {lines:,} lines")
        if (made := hashlib.sha256(data).hexdigest()) != WRITTEN[name]:
            print(f"{name}: its SHA-256 is {made}: WRITTEN in this script has another", file=sys.stderr)
    if wrong:
        sys.exit("\n".join([*wrong, "run this without --check to write them"]))


if __name__ == "__main__":
    main()
