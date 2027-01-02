#!/usr/bin/env python3
"""Fetch and convert the Yoga and Taffy layout conformance suites, and the
web-platform-tests check-layout tests of floats and subgrids (see "web-platform-tests"
below: those are HTML, read by html.parser, not generated tests).

Both projects generate their layout tests from HTML fixtures by driving Chrome,
and commit the generated tests with the expected numbers baked in. We cannot run
Chrome, so this script reads the *committed generated tests* -- which carry both
the input style tree and the expected layout -- and writes each suite twice:

    <out>/<suite>.json              every case in one document, to read by hand
    <out>/<suite>/index.json        name + features + file per case: the
                                    machine entry point
    <out>/<suite>/cases/<i>.json    one case each, <i> being its 0-based
                                    position in index.json's order

A test runner reads `index.json` once, filters on `features` while listing the
tests, and then reads only the cases it will run -- rather than parsing the
whole combined document once per test process.

Run it from anywhere: without --out it writes to tools/conformance/data/layout.

    python3 -I tools/conformance/layout/fetch.py
    python3 -I tools/conformance/layout/fetch.py --out /some/dir
    python3 -I tools/conformance/layout/fetch.py --suite yoga

Everything downloaded is untrusted data. It is read, never executed: the
tarballs are opened in memory, member paths are validated (no absolute paths, no
"..", regular files only), and nothing from them is imported or run. The data
lands in a gitignored path and is never committed.

Python 3 standard library only.

`features` names everything a case needs that is NOT flexbox. README.md beside
this script lists the tokens, under "The `features` tokens".

--------------------------------------------------------------------------------
Raising the pinned revisions
--------------------------------------------------------------------------------
Pick the new commit and put its FULL sha in YOGA_REVISION, TAFFY_REVISION or
WPT_REVISION below, and the SHA-256 of what is read of it in YOGA_SHA256 or
TAFFY_SHA256, or beside each page in WPT_FILES: the script ends where it is
another, and says the one it found. Re-run it, and say in the commit message why
the revision was raised and how the case counts moved. The counts stand beside each suite in SUITES, and the
script ends with an error where they differ from what it read. If a suite changes
shape, the parser marks cases "unparsed" rather than dropping them, and that
count moves.
"""

import argparse
import hashlib
import html.parser
import io
import json
import os
import re
import sys
import tarfile
import zlib

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import download  # noqa: E402 (tools/conformance/download.py)

# --- The pinned revisions -----------------------------------------------------
# A full commit sha each. See "Raising the pinned revisions" above. The
# SHA-256 of an archive is over the names and bytes of the files that are read
# (`files_digest`), and not over the archive, which GitHub may pack otherwise
# another day.

YOGA_OWNER_REPO = "facebook/yoga"
YOGA_REVISION = "3a201ff472877df6558e05a1719edd273c2373e7"
YOGA_SHA256 = "b8670db85fa2e77c488751e0d08cf5f466b6ab049edc9b7539c63c419031b2d4"

TAFFY_OWNER_REPO = "DioxusLabs/taffy"
TAFFY_REVISION = "497de49c200daee81a18ce627bec98d5340ae57a"
TAFFY_SHA256 = "e8fa7ed75769831ac1c7dfd2b5e8d69710c9fbc988bf41c9f4f2cb81697e7051"

GENERATOR = "tools/conformance/layout/fetch.py"

# `tools/conformance/`: the directory a relative --out is resolved against.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODELOAD = "https://codeload.github.com/{owner_repo}/tar.gz/{revision}"


# ==============================================================================
# Downloading and unpacking, treating everything as untrusted data
# ==============================================================================


def member_is_safe(name):
    """True when a tar member path is safe to key our in-memory reads by."""
    if not name or name.startswith("/") or name.startswith("\\"):
        return False
    if ":" in name.split("/", 1)[0]:  # a Windows drive letter
        return False
    parts = name.replace("\\", "/").split("/")
    return not any(p in ("", ".", "..") for p in parts)


def read_members(data, keep):
    """Read the members `keep(relative_path)` selects into a dict, in memory.

    `keep` is passed the path with the archive's single top-level directory
    stripped. Unsafe member paths, and anything that is not a regular file, are
    skipped. Nothing is written to disk and nothing is executed.
    """
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            if not member.isfile() or not member_is_safe(member.name):
                continue
            relative = member.name.split("/", 1)[1] if "/" in member.name else ""
            if not relative or not keep(relative):
                continue
            handle = archive.extractfile(member)
            if handle is None:
                continue
            out[relative] = handle.read()
    return out


def files_digest(files):
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.encode("utf-8") + b"\0" + len(files[path]).to_bytes(8, "big") + files[path])
    return digest.hexdigest()


def fetch_archive(spec, suite, cache_dir, use_cache):
    """The files of an archive that are read, its address, their digest, and
    whether it came from the cache."""

    def accept(data):
        try:
            files = read_members(data, spec["keep"])
        except (OSError, EOFError, tarfile.TarError, zlib.error) as error:
            raise download.Refused("a damaged archive: %s" % error) from None
        found = files_digest(files)
        if found != spec["sha256"]:
            raise download.Refused("SHA-256 %s over its %d files, expected %s" % (found, len(files), spec["sha256"]))
        return files

    url = CODELOAD.format(owner_repo=spec["owner_repo"], revision=spec["revision"])
    path = os.path.join(cache_dir, "%s-%s.tar.gz" % (suite, spec["revision"]))
    files, cached = download.cached(url, path, accept, use_cache)
    return files, url, spec["sha256"], cached


def decode(raw):
    """Decode a source file's bytes, never raising on bad input."""
    return raw.decode("utf-8", errors="replace")


# ==============================================================================
# The shared output vocabulary
# ==============================================================================

# Dimension units. "auto", the intrinsic keywords, "stretch" and "content"
# carry no meaningful value; they are written with "value": 0.0.
UNIT_POINT = "point"
UNIT_PERCENT = "percent"
UNIT_AUTO = "auto"
VALUELESS_UNITS = (
    UNIT_AUTO,
    "maxContent",
    "minContent",
    "fitContent",
    "stretch",
    "content",
)


def point(value):
    return {"unit": UNIT_POINT, "value": float(value)}


def percent(value):
    return {"unit": UNIT_PERCENT, "value": float(value)}


def keyword(unit):
    return {"unit": unit, "value": 0.0}


def camel(css_value):
    """`space-between` -> `spaceBetween`, `safe center` -> `safeCenter`."""
    head, *rest = re.split(r"[\s-]+", css_value.strip())
    return head + "".join(word[:1].upper() + word[1:] for word in rest)


def lower_camel(pascal_name):
    """`AlignItems` -> `alignItems`: a Yoga setter name as a style key."""
    return pascal_name[:1].lower() + pascal_name[1:]


class Unparsed(Exception):
    """Raised when the parser cannot fully understand a case."""


def converted(convert, placeholder):
    """`convert()`, or `placeholder(note)` where it cannot read the case.

    The parser is strict on purpose: when a suite changes shape, a case is kept
    and marked "unparsed" with a note rather than dropped. An error of any kind
    is one case's, a division by zero or a page nested too deep among them, so
    that the others are still written; and so is a number JSON has none for."""
    try:
        case = convert()
        json.dumps(case, allow_nan=False)
        return case
    except Unparsed as error:
        return placeholder(str(error))
    except Exception as error:  # noqa: BLE001
        return placeholder("%s: %s" % (type(error).__name__, error))


def unparsed_case(name, path, direction, note, defaults):
    """A placeholder for a case the parser could not understand."""
    return {
        "name": name,
        "file": path,
        "direction": direction,
        "features": ["unparsed"],
        "note": note,
        "viewport": {"width": None, "height": None},
        "root": {"style": dict(defaults)},
        "expected": {"left": 0.0, "top": 0.0, "width": 0.0, "height": 0.0},
    }


# ==============================================================================
# Yoga: tests/generated/*.cpp  (gtest C++ over the YGNodeStyleSet* API)
# ==============================================================================

YOGA_DIR = "tests/generated/"

# Yoga's own style defaults, which the generated tests get because they build
# their config with YGConfigNew() and so do NOT enable web defaults.
#   yoga/style/Style.h:930-948   (the member initializers)
#   yoga/style/Style.h:47-49     (DefaultFlexGrow 0, DefaultFlexShrink 0,
#                                 WebDefaultFlexShrink 1 -- unused here)
YOGA_DEFAULTS = {
    "flexDirection": "column",
    "flexWrap": "noWrap",
    "justifyContent": "flexStart",
    "alignItems": "stretch",
    "alignSelf": "auto",
    "alignContent": "flexStart",
    "position": "relative",
    "display": "flex",
    "overflow": "visible",
    "boxSizing": "borderBox",
    "flexGrow": 0.0,
    "flexShrink": 0.0,
}

YOGA_ENUMS = {
    "FlexDirection": {
        "YGFlexDirectionRow": "row",
        "YGFlexDirectionRowReverse": "rowReverse",
        "YGFlexDirectionColumn": "column",
        "YGFlexDirectionColumnReverse": "columnReverse",
    },
    "JustifyContent": {
        "YGJustifyFlexStart": "flexStart",
        "YGJustifyFlexEnd": "flexEnd",
        "YGJustifyCenter": "center",
        "YGJustifySpaceBetween": "spaceBetween",
        "YGJustifySpaceAround": "spaceAround",
        "YGJustifySpaceEvenly": "spaceEvenly",
    },
    "Align": {
        "YGAlignAuto": "auto",
        "YGAlignFlexStart": "flexStart",
        "YGAlignCenter": "center",
        "YGAlignFlexEnd": "flexEnd",
        "YGAlignStretch": "stretch",
        "YGAlignBaseline": "baseline",
        "YGAlignSpaceBetween": "spaceBetween",
        "YGAlignSpaceAround": "spaceAround",
        "YGAlignSpaceEvenly": "spaceEvenly",
    },
    "FlexWrap": {
        "YGWrapNoWrap": "noWrap",
        "YGWrapWrap": "wrap",
        "YGWrapWrapReverse": "wrapReverse",
    },
    "Overflow": {
        "YGOverflowVisible": "visible",
        "YGOverflowHidden": "hidden",
        "YGOverflowScroll": "scroll",
    },
    "Display": {
        "YGDisplayFlex": "flex",
        "YGDisplayNone": "none",
        "YGDisplayContents": "contents",
    },
    "PositionType": {
        "YGPositionTypeStatic": "static",
        "YGPositionTypeRelative": "relative",
        "YGPositionTypeAbsolute": "absolute",
    },
    "BoxSizing": {
        "YGBoxSizingBorderBox": "borderBox",
        "YGBoxSizingContentBox": "contentBox",
    },
    "Direction": {
        "YGDirectionInherit": "inherit",
        "YGDirectionLTR": "ltr",
        "YGDirectionRTL": "rtl",
    },
}

# YGEdgeAll / Horizontal / Vertical are expanded into the concrete physical
# edges. Start and End are kept as they are.
YOGA_EDGES = {
    "YGEdgeLeft": ("left",),
    "YGEdgeTop": ("top",),
    "YGEdgeRight": ("right",),
    "YGEdgeBottom": ("bottom",),
    "YGEdgeStart": ("start",),
    "YGEdgeEnd": ("end",),
    "YGEdgeHorizontal": ("left", "right"),
    "YGEdgeVertical": ("top", "bottom"),
    "YGEdgeAll": ("left", "top", "right", "bottom"),
}

YOGA_GUTTERS = {
    "YGGutterColumn": ("column",),
    "YGGutterRow": ("row",),
    "YGGutterAll": ("row", "column"),
}

# The measure functions the generated fixtures install, by their C++ name.
YOGA_MEASURE_KINDS = {"IntrinsicSizeMeasure": "text"}

YOGA_SIZE_KEYS = {
    "Width": "width",
    "Height": "height",
    "MinWidth": "minWidth",
    "MaxWidth": "maxWidth",
    "MinHeight": "minHeight",
    "MaxHeight": "maxHeight",
    "FlexBasis": "flexBasis",
}

YOGA_SIZE_KEYWORDS = {
    "Auto": UNIT_AUTO,
    "MaxContent": "maxContent",
    "MinContent": "minContent",
    "FitContent": "fitContent",
    "Stretch": "stretch",
}

YOGA_EDGE_KEYS = {
    "Margin": "margin",
    "Padding": "padding",
    "Border": "border",
    "Position": "inset",
}

_NUM = r"-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?f?"

YOGA_TEST_RE = re.compile(r"^TEST\(YogaTest, ([A-Za-z_]\w*)\) \{$")
# The head of a test however it is written: of another macro or fixture, or
# broken over lines.
YOGA_ANY_TEST_RE = re.compile(r"^\s*(?:[A-Z]+_)*TEST(?:_[A-Z]+)*\s*(?:\(|$)")
YOGA_ANY_NAME_RE = re.compile(r"^\s*\w+\s*\(\s*\w+\s*,\s*(\w+)")
YOGA_NEW_RE = re.compile(r"^YGNodeRef (\w+) = YGNodeNewWithConfig\(config\);$")
YOGA_INSERT_RE = re.compile(r"^YGNodeInsertChild\((\w+), (\w+), (\d+)\);$")
YOGA_CONTEXT_RE = re.compile(r'^YGNodeSetContext\((\w+), \(void\*\)"(.*)"\);$')
YOGA_MEASURE_RE = re.compile(
    r"^YGNodeSetMeasureFunc\((\w+), &facebook::yoga::test::(\w+)\);$"
)
YOGA_CALC_RE = re.compile(
    r"^YGNodeCalculateLayout\((\w+), (\S+), (\S+), YGDirection(LTR|RTL)\);$"
)
YOGA_ASSERT_RE = re.compile(
    r"^ASSERT_FLOAT_EQ\((" + _NUM + r"), YGNodeLayoutGet"
    r"(Left|Top|Width|Height)\((\w+)\)\);$"
)
YOGA_STYLE_RE = re.compile(r"^YGNodeStyleSet([A-Za-z]+)\((\w+)(?:, (.*))?\);$")

YOGA_IGNORED_RE = re.compile(
    r"^(?:YGConfigRef config = YGConfigNew\(\);"
    r"|YGConfigFree\(config\);"
    r"|YGNodeFreeRecursive\(\w+\);)$"
)

YOGA_LAYOUT_KEYS = {"Left": "left", "Top": "top", "Width": "width", "Height": "height"}


class YogaNode:
    __slots__ = ("name", "style", "measure", "children")

    def __init__(self, name):
        self.name = name
        self.style = {}
        self.measure = None
        self.children = []


def yoga_number(text):
    return float(text[:-1] if text.endswith("f") else text)


def yoga_set_edges(style, key, edges, value):
    bucket = style.setdefault(key, {})
    for edge in edges:
        bucket[edge] = value


def yoga_apply_style(node, setter, args):
    """Apply one YGNodeStyleSet<setter>(node, *args) call to a node's style."""
    style = node.style

    # Dimensions: Width / Height / Min* / Max* / FlexBasis, with an optional
    # Percent / Auto / MaxContent / MinContent / FitContent / Stretch suffix.
    for base, key in YOGA_SIZE_KEYS.items():
        if setter == base:
            style[key] = point(yoga_number(args[0]))
            return
        if setter == base + "Percent":
            style[key] = percent(yoga_number(args[0]))
            return
        for suffix, unit in YOGA_SIZE_KEYWORDS.items():
            if setter == base + suffix:
                style[key] = keyword(unit)
                return

    # Edge properties: Margin / Padding / Border / Position.
    for base, key in YOGA_EDGE_KEYS.items():
        if setter == base:
            yoga_set_edges(style, key, YOGA_EDGES[args[0]], point(yoga_number(args[1])))
            return
        if setter == base + "Percent":
            yoga_set_edges(
                style, key, YOGA_EDGES[args[0]], percent(yoga_number(args[1]))
            )
            return
        if setter == base + "Auto":
            yoga_set_edges(style, key, YOGA_EDGES[args[0]], keyword(UNIT_AUTO))
            return

    if setter in ("Gap", "GapPercent"):
        make = percent if setter.endswith("Percent") else point
        bucket = style.setdefault("gap", {})
        for gutter in YOGA_GUTTERS[args[0]]:
            bucket[gutter] = make(yoga_number(args[1]))
        return

    if setter in ("Flex", "FlexGrow", "FlexShrink", "AspectRatio"):
        style[lower_camel(setter)] = yoga_number(args[0])
        return

    if setter == "PositionType":
        style["position"] = YOGA_ENUMS["PositionType"][args[0]]
        return
    if setter in ("AlignItems", "AlignSelf", "AlignContent"):
        style[lower_camel(setter)] = YOGA_ENUMS["Align"][args[0]]
        return
    if setter in (
        "FlexDirection",
        "JustifyContent",
        "FlexWrap",
        "Overflow",
        "Display",
        "BoxSizing",
        "Direction",
    ):
        style[lower_camel(setter)] = YOGA_ENUMS[setter][args[0]]
        return

    raise Unparsed("unknown style setter YGNodeStyleSet%s" % setter)


def yoga_split_test(text):
    """Yield (name, body_lines, why) for each gtest test in a file: `why` it
    cannot be read, and no body, for one that does not start or end as they
    do."""
    lines = text.replace("\r\n", "\n").split("\n")
    index = 0
    while index < len(lines):
        start = index
        index += 1
        match = YOGA_TEST_RE.match(lines[start])
        if match is None:
            if YOGA_ANY_TEST_RE.match(lines[start]):
                head = " ".join(lines[start : start + 4])
                name = YOGA_ANY_NAME_RE.match(head)
                yield (
                    name.group(1) if name else "line-%d" % (start + 1),
                    None,
                    "a test that starts %r" % lines[start].strip()[:72],
                )
            continue
        body = []
        while index < len(lines) and lines[index] != "}" and not YOGA_ANY_TEST_RE.match(lines[index]):
            body.append(lines[index])
            index += 1
        if index == len(lines) or lines[index] != "}":
            yield match.group(1), None, "a test with no end"
            continue
        index += 1
        yield match.group(1), body, None


def yoga_parse_test(body):
    """Parse one test body into (root, blocks).

    A block is one YGNodeCalculateLayout call plus the assertions after it:
    (direction, viewport, {node name: {left, top, width, height}}).
    """
    nodes = {}
    order = []
    is_child = set()
    blocks = []
    current = None

    for raw in body:
        line = raw.strip()
        if not line or line.startswith("//") or YOGA_IGNORED_RE.match(line):
            continue

        # Every layout has the one tree that is read here, so what is done to
        # it after the first would be in that one too.
        if current is not None:
            for changes in (YOGA_NEW_RE, YOGA_INSERT_RE, YOGA_CONTEXT_RE, YOGA_MEASURE_RE, YOGA_STYLE_RE):
                if changes.match(line):
                    raise Unparsed("the tree is changed after a layout: %r" % line[:72])

        match = YOGA_NEW_RE.match(line)
        if match:
            name = match.group(1)
            if name in nodes:
                raise Unparsed("node %s declared twice" % name)
            nodes[name] = YogaNode(name)
            order.append(name)
            continue

        match = YOGA_INSERT_RE.match(line)
        if match:
            parent, child, at = match.group(1), match.group(2), int(match.group(3))
            if parent not in nodes or child not in nodes:
                raise Unparsed("YGNodeInsertChild with an unknown node")
            if child in is_child:
                raise Unparsed("node %s inserted twice" % child)
            nodes[parent].children.insert(at, nodes[child])
            is_child.add(child)
            continue

        match = YOGA_CONTEXT_RE.match(line)
        if match:
            node = nodes.get(match.group(1))
            if node is None:
                raise Unparsed("YGNodeSetContext on an unknown node")
            if "\\" in match.group(2):
                raise Unparsed("an escape sequence in a YGNodeSetContext string")
            node.measure = {"text": match.group(2)}
            continue

        match = YOGA_MEASURE_RE.match(line)
        if match:
            node = nodes.get(match.group(1))
            if node is None:
                raise Unparsed("YGNodeSetMeasureFunc on an unknown node")
            kind = YOGA_MEASURE_KINDS.get(match.group(2))
            if kind is None:
                raise Unparsed("unknown measure function %s" % match.group(2))
            if node.measure is None:
                raise Unparsed("a measure function with no YGNodeSetContext")
            node.measure["kind"] = kind
            continue

        match = YOGA_CALC_RE.match(line)
        if match:
            root_name, width, height, direction = match.groups()
            if root_name not in nodes:
                raise Unparsed("YGNodeCalculateLayout on an unknown node")
            viewport = {
                "width": None if width == "YGUndefined" else yoga_number(width),
                "height": None if height == "YGUndefined" else yoga_number(height),
            }
            current = (root_name, direction.lower(), viewport, {})
            blocks.append(current)
            continue

        match = YOGA_ASSERT_RE.match(line)
        if match:
            if current is None:
                raise Unparsed("an assertion before any YGNodeCalculateLayout")
            value, which, name = match.groups()
            if name not in nodes:
                raise Unparsed("an assertion about an unknown node")
            current[3].setdefault(name, {})[YOGA_LAYOUT_KEYS[which]] = yoga_number(value)
            continue

        match = YOGA_STYLE_RE.match(line)
        if match:
            setter, name, rest = match.groups()
            node = nodes.get(name)
            if node is None:
                raise Unparsed("a style setter on an unknown node")
            args = [a.strip() for a in rest.split(",")] if rest else []
            try:
                yoga_apply_style(node, setter, args)
            except (KeyError, IndexError, ValueError) as error:
                raise Unparsed(
                    "could not read YGNodeStyleSet%s: %s" % (setter, error)
                ) from error
            continue

        raise Unparsed("unknown statement %r" % line[:72])

    roots = [name for name in order if name not in is_child]
    if len(roots) != 1:
        raise Unparsed("expected exactly one root, found %d" % len(roots))
    if not blocks:
        raise Unparsed("no YGNodeCalculateLayout call")
    for root_name, _direction, _viewport, _layouts in blocks:
        if root_name != roots[0]:
            raise Unparsed("a layout call on a node that is not the root")
    return nodes[roots[0]], blocks


def yoga_node_json(node, defaults):
    style = dict(defaults)
    if "flex" in node.style:
        # `flex` is what they come to where they are not set themselves.
        del style["flexGrow"], style["flexShrink"]
    style.update(node.style)
    out = {"style": style}
    if node.measure is not None:
        if "kind" not in node.measure:
            raise Unparsed("a YGNodeSetContext string with no measure function")
        out["measure"] = {"kind": node.measure["kind"], "text": node.measure["text"]}
    if node.children:
        out["children"] = [yoga_node_json(child, defaults) for child in node.children]
    return out


def yoga_expected_json(node, layouts):
    found = layouts.get(node.name)
    if found is None or len(found) != 4:
        raise Unparsed("node %s has no complete expected layout" % node.name)
    out = dict(found)
    if node.children:
        out["children"] = [yoga_expected_json(c, layouts) for c in node.children]
    return out


def walk_nodes(node):
    """Yield every node of a parsed tree, the root first."""
    yield node
    for child in node.children:
        yield from walk_nodes(child)


def yoga_features(root):
    features = set()
    for node in walk_nodes(root):
        style = node.style
        if node.measure is not None:
            features.add("text")
        if style.get("display") == "contents":
            features.add("display-contents")
        if style.get("boxSizing") == "contentBox":
            features.add("box-sizing")
        if style.get("overflow") == "scroll":
            features.add("overflow-scroll")
        # A measured leaf aligned on its baseline needs the harness to report a
        # baseline for it, which plain flexbox cannot work out on its own.
        container = style.get("alignItems", YOGA_DEFAULTS["alignItems"])
        for child in node.children:
            aligned = child.style.get("alignSelf", "auto")
            if aligned == "auto":
                aligned = container
            if aligned == "baseline" and child.measure is not None:
                features.add("baseline")
    return features


def convert_yoga(files):
    """Convert the Yoga generated tests to cases. Returns (cases, file_count)."""
    cases = []
    for path in sorted(files):
        text = decode(files[path])
        for name, body, why in yoga_split_test(text):
            def refused(note, name=name, direction="ltr"):
                return unparsed_case(name, path, direction, note, YOGA_DEFAULTS)

            if body is None:
                cases.append(refused(why))
                continue
            try:
                root, blocks = yoga_parse_test(body)
            except Exception as error:  # noqa: BLE001 (see `converted`)
                cases.append(refused(str(error)))
                continue

            seen = set()
            for _root_name, direction, viewport, layouts in blocks:
                case_name = name if direction == "ltr" else name + "#rtl"
                while case_name in seen:
                    case_name += "'"
                seen.add(case_name)

                def convert():
                    return {
                        "name": case_name,
                        "file": path,
                        "direction": direction,
                        "features": sorted(yoga_features(root)),
                        "viewport": viewport,
                        "root": yoga_node_json(root, YOGA_DEFAULTS),
                        "expected": yoga_expected_json(root, layouts),
                    }

                cases.append(converted(convert, lambda note: refused(note, case_name, direction)))
    return cases, len(files)


# ==============================================================================
# Taffy: tests/xml/**/*.xml  (the committed generated fixtures)
# ==============================================================================

TAFFY_DIR = "tests/xml/"

# Taffy's own style defaults, with the crate's default feature set (which
# includes flexbox, so Display::DEFAULT is Flex).
#   src/style/mod.rs:876-950   (Style::DEFAULT)
#   src/style/mod.rs:271       (Display::DEFAULT = Display::Flex)
#   src/style/alignment.rs:164 (AlignItems::NORMAL)
#   src/style/alignment.rs:357 (AlignContent::NORMAL)
#   Cargo.toml [features] default = [... flexbox, grid, block_layout ...]
#
# Taffy keeps CSS's `normal` as a value of its own rather than resolving it to a
# concrete keyword, so that is what is written here. For a flex container
# `normal` means `stretch` for alignItems and alignContent and `flexStart` for
# justifyContent -- which is exactly what Yoga's concrete defaults say, except
# for alignContent, where Yoga really does differ from CSS. See the README.
TAFFY_DEFAULTS = {
    "flexDirection": "row",
    "flexWrap": "noWrap",
    "justifyContent": "normal",
    "alignItems": "normal",
    "alignSelf": "auto",
    "alignContent": "normal",
    "position": "static",
    "display": "flex",
    "overflowX": "visible",
    "overflowY": "visible",
    "boxSizing": "borderBox",
    "flexGrow": 0.0,
    "flexShrink": 1.0,
}

TAFFY_DIMENSION_KEYWORDS = {
    "auto": UNIT_AUTO,
    "max-content": "maxContent",
    "min-content": "minContent",
    "fit-content": "fitContent",
    "stretch": "stretch",
    "content": "content",
}

# attribute -> style key, for the scalar/enum properties whose effective value
# is always written.
TAFFY_ALWAYS = (
    ("flex-direction", "flexDirection"),
    ("flex-wrap", "flexWrap"),
    ("justify-content", "justifyContent"),
    ("align-items", "alignItems"),
    ("align-self", "alignSelf"),
    ("align-content", "alignContent"),
    ("position", "position"),
    ("display", "display"),
    ("overflow-x", "overflowX"),
    ("overflow-y", "overflowY"),
    ("box-sizing", "boxSizing"),
)

# attribute -> (style key, edge) for the edge properties.
TAFFY_EDGE_ATTRS = {
    "margin-left": ("margin", "left"),
    "margin-top": ("margin", "top"),
    "margin-right": ("margin", "right"),
    "margin-bottom": ("margin", "bottom"),
    "padding-left": ("padding", "left"),
    "padding-top": ("padding", "top"),
    "padding-right": ("padding", "right"),
    "padding-bottom": ("padding", "bottom"),
    "border-left": ("border", "left"),
    "border-top": ("border", "top"),
    "border-right": ("border", "right"),
    "border-bottom": ("border", "bottom"),
    "left": ("inset", "left"),
    "top": ("inset", "top"),
    "right": ("inset", "right"),
    "bottom": ("inset", "bottom"),
}

TAFFY_SIZE_ATTRS = {
    "width": "width",
    "height": "height",
    "min-width": "minWidth",
    "max-width": "maxWidth",
    "min-height": "minHeight",
    "max-height": "maxHeight",
    "flex-basis": "flexBasis",
}

TAFFY_GAP_ATTRS = {"row-gap": "row", "column-gap": "column"}

# Raw CSS strings a Sable grid parser will want verbatim.
TAFFY_GRID_STRINGS = {
    "grid-template-rows": "gridTemplateRows",
    "grid-template-columns": "gridTemplateColumns",
    "grid-auto-rows": "gridAutoRows",
    "grid-auto-columns": "gridAutoColumns",
    "grid-auto-flow": "gridAutoFlow",
}

TAFFY_GRID_LINES = {
    "grid-row-start": ("gridRow", "start"),
    "grid-row-end": ("gridRow", "end"),
    "grid-column-start": ("gridColumn", "start"),
    "grid-column-end": ("gridColumn", "end"),
}

# Attributes that are read elsewhere, or deliberately ignored.
TAFFY_HANDLED_ELSEWHERE = {"direction", "writing-mode"}


# --- A small, strict XML reader -----------------------------------------------
# The fixtures are machine-generated and very regular, so rather than reach for a
# general XML parser over untrusted input this reads exactly the shape they have
# and refuses anything else (which then shows up as an "unparsed" case).

TAFFY_TAG_RE = re.compile(
    r"<(?P<close>/?)(?P<name>[A-Za-z_][\w.-]*)"
    r"(?P<attrs>(?:\s+[A-Za-z_][\w.:-]*\s*=\s*\"[^\"<]*\")*)"
    r"\s*(?P<empty>/?)>"
)
TAFFY_ATTR_RE = re.compile(r"([A-Za-z_][\w.:-]*)\s*=\s*\"([^\"<]*)\"")
TAFFY_ENTITY_RE = re.compile(r"&(#x[0-9A-Fa-f]+|#\d+|[A-Za-z]+);")

TAFFY_NAMED_ENTITIES = {"lt": "<", "gt": ">", "amp": "&", "quot": '"', "apos": "'"}


class XmlElement:
    __slots__ = ("name", "attrs", "children", "text")

    def __init__(self, name, attrs):
        self.name = name
        self.attrs = attrs
        self.children = []
        self.text = ""


def xml_unescape(text):
    def one(match):
        body = match.group(1)
        if body.startswith("#x"):
            return chr(int(body[2:], 16))
        if body.startswith("#"):
            return chr(int(body[1:]))
        if body in TAFFY_NAMED_ENTITIES:
            return TAFFY_NAMED_ENTITIES[body]
        raise Unparsed("unknown XML entity &%s;" % body)

    if "&" not in text:
        return text
    if "&" in TAFFY_ENTITY_RE.sub("", text):
        raise Unparsed("an '&' that starts no entity")
    return TAFFY_ENTITY_RE.sub(one, text)


def parse_xml(source):
    """Parse one fixture into its root XmlElement. Strict: anything the fixtures
    do not actually use (comments, processing instructions, a doctype, CDATA,
    namespaces) is refused rather than guessed at."""
    root = None
    stack = []
    position = 0
    for match in TAFFY_TAG_RE.finditer(source):
        between = source[position : match.start()]
        if "<" in between or ">" in between:
            raise Unparsed("stray markup outside a tag")
        if stack:
            stack[-1].text += xml_unescape(between)
        elif between.strip():
            raise Unparsed("text outside the root element")
        position = match.end()

        name = match.group("name")
        if match.group("close"):
            if not stack or stack[-1].name != name:
                raise Unparsed("</%s> does not close the open element" % name)
            stack.pop()
            continue

        attrs = {}
        for key, value in TAFFY_ATTR_RE.findall(match.group("attrs")):
            if key in attrs:
                raise Unparsed("attribute %s given twice" % key)
            attrs[key] = xml_unescape(value)
        element = XmlElement(name, attrs)
        if stack:
            stack[-1].children.append(element)
        elif root is None:
            root = element
        else:
            raise Unparsed("more than one root element")
        if not match.group("empty"):
            stack.append(element)

    rest = source[position:]
    if "<" in rest or ">" in rest:
        raise Unparsed("stray markup after the root element")
    if stack:
        raise Unparsed("unclosed element <%s>" % stack[-1].name)
    if root is None:
        raise Unparsed("no root element")
    return root


def taffy_dimension(text):
    value = text.strip()
    if value in TAFFY_DIMENSION_KEYWORDS:
        return keyword(TAFFY_DIMENSION_KEYWORDS[value])
    if value.endswith("%"):
        return percent(float(value[:-1]))
    if value.endswith("px"):
        return point(float(value[:-2]))
    raise Unparsed("could not read the dimension %r" % value)


def taffy_child_elements(element, name=None):
    return [c for c in element.children if name is None or c.name == name]


# What an expected <node> says that a layout box does not hold.
TAFFY_EXPECTED_IGNORED = {"scroll_width", "scroll_height", "resolved-rows", "resolved-columns"}


def taffy_only(element, known, holds=()):
    """Refuses an element that says more than is read of it: an attribute, a
    child of another name where `holds` has any, or text."""
    unknown = sorted(set(element.attrs) - set(known))
    if unknown:
        raise Unparsed("unknown attributes of <%s>: %s" % (element.name, ", ".join(unknown)))
    if holds:
        for child in element.children:
            if child.name not in holds:
                raise Unparsed("a <%s> in <%s>" % (child.name, element.name))
    if element.text.strip():
        raise Unparsed("text in <%s>" % element.name)


def taffy_viewport_axis(text):
    value = text.strip()
    # max-content is Taffy's "undefined / shrink to fit" available space.
    if value in ("max-content", "auto"):
        return None
    # A min-content viewport is another question, which a case cannot ask.
    if value.endswith("px"):
        return float(value[:-2])
    raise Unparsed("could not read the viewport size %r" % value)


def taffy_style(attrs, parent_direction):
    style = dict(TAFFY_DEFAULTS)
    used = set(TAFFY_HANDLED_ELSEWHERE)

    for attr, key in TAFFY_ALWAYS:
        used.add(attr)
        if attr in attrs:
            style[key] = camel(attrs[attr])
    # `normal` stays itself, for align-self and justify-self too: `auto` is
    # what takes the container's.

    for attr, key in TAFFY_SIZE_ATTRS.items():
        used.add(attr)
        if attr in attrs:
            style[key] = taffy_dimension(attrs[attr])

    for attr, (key, edge) in TAFFY_EDGE_ATTRS.items():
        used.add(attr)
        if attr in attrs:
            style.setdefault(key, {})[edge] = taffy_dimension(attrs[attr])

    for attr, side in TAFFY_GAP_ATTRS.items():
        used.add(attr)
        if attr in attrs:
            style.setdefault("gap", {})[side] = taffy_dimension(attrs[attr])

    for attr, key in (
        ("flex-grow", "flexGrow"),
        ("flex-shrink", "flexShrink"),
        ("aspect-ratio", "aspectRatio"),
        ("scrollbar-width", "scrollbarWidth"),
    ):
        used.add(attr)
        if attr in attrs:
            style[key] = float(attrs[attr])

    used.add("flex-line-count")
    if "flex-line-count" in attrs:
        style["flexLineCount"] = int(attrs["flex-line-count"])

    for attr, key in (
        ("justify-items", "justifyItems"),
        ("justify-self", "justifySelf"),
    ):
        used.add(attr)
        if attr in attrs:
            style[key] = camel(attrs[attr])

    for attr, key in (("float", "float"), ("clear", "clear"), ("contain", "contain")):
        used.add(attr)
        if attr in attrs:
            style[key] = camel(attrs[attr])

    used.add("text-align")
    if "text-align" in attrs:
        # Taffy's fixtures write the -webkit- prefixed forms, which move a
        # block container's block-level children as well as its lines and
        # are a different keyword from the plain one: `-webkit-center` is
        # `legacyCenter`, `center` stays `center`.
        value = attrs["text-align"].strip()
        style["textAlign"] = (
            "legacy" + camel(value[len("-webkit-"):]).capitalize()
            if value.startswith("-webkit-")
            else camel(value)
        )

    for attr, key in TAFFY_GRID_STRINGS.items():
        used.add(attr)
        if attr in attrs:
            style[key] = attrs[attr].strip()

    for attr, (key, side) in TAFFY_GRID_LINES.items():
        used.add(attr)
        if attr in attrs:
            style.setdefault(key, {})[side] = attrs[attr].strip()

    # `direction` is set on every node by the generator; it is written only where
    # it differs from the parent's, as a box of a layout tree inherits it.
    if attrs.get("direction", parent_direction) != parent_direction:
        style["direction"] = attrs["direction"]

    unknown = sorted(set(attrs) - used)
    if unknown:
        raise Unparsed("unknown attributes %s" % ", ".join(unknown))
    return style


def taffy_node_json(element, parent_direction, features):
    if element.name not in ("div", "text"):
        raise Unparsed("unknown input element <%s>" % element.name)
    style = taffy_style(element.attrs, parent_direction)
    direction = element.attrs.get("direction", parent_direction)
    if direction not in ("ltr", "rtl"):
        raise Unparsed("unknown direction %r" % direction)
    out = {"style": style}
    mode = element.attrs.get("writing-mode", "horizontal-tb")
    if mode not in WPT_WRITING_MODES:
        raise Unparsed("writing-mode: %s" % mode)

    children = taffy_child_elements(element)
    if children:
        if element.text.strip():
            raise Unparsed("an element with both text and child elements")
        out["children"] = [
            taffy_node_json(child, direction, features) for child in children
        ]
    else:
        text = element.text.strip()
        if text:
            # Every non-empty leaf is given the Ahem text measure function;
            # the writing mode defaults to horizontal.
            vertical = mode != "horizontal-tb"
            out["measure"] = {
                "kind": "text",
                "text": text,
                "writingMode": "vertical" if vertical else "horizontal",
            }
            features.add("text")
            if vertical:
                features.add("vertical-writing-mode")
    if mode != "horizontal-tb" and "measure" not in out:
        # Only a leaf's measure says one.
        raise Unparsed("writing-mode: %s on a box with no text" % mode)

    # Feature detection, from the attributes as written.
    attrs = element.attrs
    display = attrs.get("display")
    if display == "grid" or any(a.startswith("grid-") for a in attrs):
        features.add("grid")
    if display in ("block", "flow-root"):
        features.add("block")
    if "float" in attrs or "clear" in attrs:
        features.add("float")
        features.add("block")
    if attrs.get("box-sizing") == "content-box":
        features.add("box-sizing")
    if "scroll" in (attrs.get("overflow-x"), attrs.get("overflow-y")):
        features.add("overflow-scroll")
    if float(attrs.get("scrollbar-width", 0)) != 0:
        features.add("scrollbar")
    if "contain" in attrs:
        features.add("contain")
    if "text-align" in attrs:
        features.add("text-align")
        features.add("block")
    if attrs.get("flex-wrap", "").find("balance") >= 0 or "flex-line-count" in attrs:
        features.add("flex-balance")
    return out


def taffy_expected_json(element, node_json):
    if element.name != "node":
        raise Unparsed("unknown expectation element <%s>" % element.name)
    taffy_only(element, {"x", "y", "width", "height"} | TAFFY_EXPECTED_IGNORED)
    try:
        out = {
            "left": float(element.attrs["x"]),
            "top": float(element.attrs["y"]),
            "width": float(element.attrs["width"]),
            "height": float(element.attrs["height"]),
        }
    except KeyError as error:
        raise Unparsed("an expectation with no %s" % error) from error
    children = taffy_child_elements(element)
    node_children = node_json.get("children", [])
    if len(children) != len(node_children):
        raise Unparsed("the expectation tree does not match the input tree")
    if children:
        out["children"] = [
            taffy_expected_json(child, node_child)
            for child, node_child in zip(children, node_children)
        ]
    return out


def taffy_mark_baseline(node_json, features):
    """Mark cases where a measured leaf is an item of a baseline-aligned box."""
    style = node_json["style"]
    for child in node_json.get("children", []):
        child_style = child["style"]
        aligned = child_style.get("alignSelf", "auto")
        if aligned == "auto":
            aligned = style.get("alignItems", "normal")
        if aligned == "baseline" and "measure" in child:
            features.add("baseline")
        taffy_mark_baseline(child, features)


def convert_taffy_case(path, source):
    root = parse_xml(source)
    if root.name != "test":
        raise Unparsed("the root element is <%s>, not <test>" % root.name)
    name = root.attrs.get("name")
    if not name:
        raise Unparsed("the <test> element has no name")

    viewports = taffy_child_elements(root, "viewport")
    inputs = taffy_child_elements(root, "input")
    expectations = taffy_child_elements(root, "expectations")
    if len(viewports) != 1 or len(inputs) != 1 or len(expectations) != 1:
        raise Unparsed("expected one each of <viewport>, <input>, <expectations>")
    taffy_only(root, ("name", "use-rounding"), ("viewport", "input", "expectations"))
    taffy_only(viewports[0], ("width", "height"))
    if viewports[0].children:
        raise Unparsed("an element in <viewport>")
    taffy_only(inputs[0], ())
    taffy_only(expectations[0], ())

    viewport = {
        "width": taffy_viewport_axis(viewports[0].attrs.get("width", "max-content")),
        "height": taffy_viewport_axis(viewports[0].attrs.get("height", "max-content")),
    }

    input_children = taffy_child_elements(inputs[0])
    expected_children = taffy_child_elements(expectations[0])
    if len(input_children) != 1 or len(expected_children) != 1:
        raise Unparsed("expected one root node in <input> and in <expectations>")

    case_direction = input_children[0].attrs.get("direction", "ltr")
    if case_direction not in ("ltr", "rtl"):
        raise Unparsed("unknown direction %r" % case_direction)

    features = set()
    node_json = taffy_node_json(input_children[0], case_direction, features)
    expected = taffy_expected_json(expected_children[0], node_json)
    taffy_mark_baseline(node_json, features)
    if root.attrs.get("use-rounding", "true") == "false":
        features.add("no-rounding")

    return {
        "name": name,
        "file": path,
        "direction": case_direction,
        "features": sorted(features),
        "viewport": viewport,
        "root": node_json,
        "expected": expected,
    }


def convert_taffy(files):
    """Convert the Taffy XML fixtures to cases. Returns (cases, file_count)."""
    cases = []
    for path in sorted(files):
        cases.append(
            converted(
                lambda: convert_taffy_case(path, decode(files[path])),
                lambda note: unparsed_case(
                    os.path.splitext(os.path.basename(path))[0],
                    path,
                    "rtl" if path.endswith("_rtl.xml") else "ltr",
                    note,
                    TAFFY_DEFAULTS,
                ),
            )
        )

    # Taffy's names repeat across the test groups; make the duplicates unique by
    # the group they come from, deterministically. Two of one name in one group
    # are told apart by nothing, which `run_suite` finds.
    by_name = {}
    for case in cases:
        by_name.setdefault(case["name"], []).append(case)
    for name, group in by_name.items():
        if len(group) > 1:
            for case in group:
                parts = case["file"].split("/")
                case["name"] = "%s#%s" % (name, parts[2] if len(parts) > 2 else "dup")
    return cases, len(files)


# ==============================================================================
# web-platform-tests: check-layout-th.js tests of floats and subgrids
# ==============================================================================
#
# WPT holds the only browser-written float expectations outside Taffy, and
# almost all of them are reftests, which compare two renderings and carry no
# number a layout tree can be held to. The exception is a test that loads
# `/resources/check-layout-th.js`: its boxes are plain markup, and each box it
# checks carries the answer as `data-offset-x`, `data-offset-y`,
# `data-expected-width` or `data-expected-height` (offsetLeft, offsetTop,
# offsetWidth, offsetHeight) or `data-expected-margin-left` / `-right`.
#
# WPT_FILES is every such test at WPT_REVISION that is about subgrids (its last
# part says which are left out), and every one about floats or clear:
# all four in css/CSS2/floats (the directory's other 226 files are 130
# reftests, crash tests, script tests and their references; css/CSS2/
# floats-clear has none), and those elsewhere whose subject is a float. They
# were found by reading both directories and by a search of the repository for
# check-layout tests that set `float` or `clear`; a test that uses a float only
# as a shrink-to-fit wrapper around something else is left out.
#
# Each file becomes one case: the root is the `<body>`, as wide as WPT's
# 800-pixel window less the body's margins, and its children are the body's
# elements. A <div> holding one word of text in Ahem is a measured leaf
# whose measure carries the font size (`wpt_text_measure`). A file the
# converter cannot read whole -- other text, an element other than <div>,
# <span> and <br> (and a <p> of prose above the checked boxes, which is left
# out, `wpt_is_prose`), a selector or property it does not know, an external stylesheet, an
# assertion it cannot express -- is kept as an "unparsed" case with a note
# saying why, so the test that reads it skips with that reason.

WPT_OWNER_REPO = "web-platform-tests/wpt"
WPT_REVISION = "e18fbe34b8b26992a6908709dcdbc29f663f9228"
WPT_RAW = "https://raw.githubusercontent.com/{owner_repo}/{revision}/{path}"

# Each with the SHA-256 of its bytes at that revision.
WPT_FILES = {
    "css/CSS2/floats/zero-space-between-floats-001.html":
        "3525c325772b132120cf517640aba684a00e84d46ca4ad63085128ed78c255f7",
    "css/CSS2/floats/zero-space-between-floats-002.html":
        "4cedcc06ffc4fc0af9b2efd0b0ec18be059c1afa4b480ba8c400bb03279e9016",
    "css/CSS2/floats/zero-space-between-floats-003.html":
        "e37c72064a6d1e2b420054a69338a5c7eed48f6c04361de67e53e6ab8a3849ed",
    "css/CSS2/floats/zero-space-between-floats-004.html":
        "af23e65331e01c9e84cf294bb16171db32ddf65c0518a03b18dfc2e4a03da5ac",
    "css/CSS2/normal-flow/auto-margins-used-values-with-floats.tentative.html":
        "eefb9d0a04cf8a35931662550b42bd7eea16e5a68559c0c4d9878f67605fe9fa",
    "css/css-align/blocks/align-content-block-float-001.html":
        "b703bfb52c69b9cb4e55165691a63ca947d8bab88b2a52d447612f34b9e04753",
    "css/css-grid/grid-model/grid-float-002.html":
        "6a35945fb93e4e5e3aa6cfb9458f87eae48912abc7bba3bfb0e869076b06aafd",
    "css/css-overflow/scrollable-overflow-float.html":
        "dc77162f18e2583b3042c6b143ddbb7a2467eeceb1a0d81a5f2ece0e03806533",
    "css/css-ruby/br-clear-all-000.html":
        "f8a2309235c1fd50a0daf7d33982c041759fee7f89fb869897e04734d9d7d4e5",
    "css/css-sizing/keyword-sizes-on-floated-element.html":
        "6fd6448a07f806e2b971a8b576717568e6eb86fba4868c52a51b937a27e918b2",
    "css/css-sizing/table-percentage-max-width-beside-float.html":
        "4fde7c7776c3a0039a81d8682e06dce1fecac6c2f9932d2944a5cb3154fccc94",
    "css/css-sizing/table-percentage-min-width-below-float.html":
        "30dddd597243ab44d99476e1adc25d26ef606db8ef06b3d1f3d1d235b10bc6de",
    "css/css-sizing/table-percentage-min-width-beside-float.html":
        "34154c71842cceab6703c2d22c099cfa31fae6a51c0455a1cd2489c61fb66c47",
    # Every check-layout test of subgrids (CSS Grid 2 § 9) at WPT_REVISION:
    # the directory's other tests are reftests, crash tests and parsing
    # tests. `placement-invalidation-001.html` is left out because a script
    # changes the grid before it checks, and the converter reads the markup
    # as written; `SubgridTests` restates it.
    "css/css-grid/subgrid/align-self-baseline-with-subgrid-mbp.html":
        "9b5049aa7138cfe6913076d0c11b548ecc042e76994a63a7e7cd1ae2868dfe89",
    "css/css-grid/subgrid/alignment-in-subgridded-axes-001.html":
        "b2041131aa5db03206def1a3b3c84bbfaa6bbf76408418a8962b068fff92d6f2",
    "css/css-grid/subgrid/subgrid-baseline-005.html":
        "cccbaca7fce35b37084a583a808d3b1d65237ae1c27931eab21d8edce86eb701",
    "css/css-grid/subgrid/subgrid-baseline-006.html":
        "0f16a75517c657c9dc0de0d29d74dd18419f899056997df0f05007a8feb669fe",
    "css/css-grid/subgrid/subgrid-baseline-007.html":
        "c34fcf29235f165d7721ee0a912f73ea13be1b7c3d108e3b1a6e0efbc1e0b818",
    "css/css-grid/subgrid/subgrid-baseline-008.html":
        "af8a1188c2a53b28dcaddace0fd675cdcb1882fa6a874cfa411fed18e0b1f35f",
    "css/css-grid/subgrid/subgrid-baseline-009.html":
        "82d098d0045fdfd03ed4cf1305db1d24ad107a68675dad0f847800a988d38ec5",
    "css/css-grid/subgrid/subgrid-baseline-010.html":
        "cfd132660287e6eb9c3b30698c36cd0bd7ee3b21b7fb7f065d19065ca38cbef5",
    "css/css-grid/subgrid/subgrid-baseline-011.html":
        "28861b5695c40321893a982cdd7486ecb19b009da21fea0559793d26d77f4752",
    "css/css-grid/subgrid/subgrid-baseline-013.html":
        "f3a1078698915d6c2102c452344647d5d6352b4c993de2a55b1107b885a6ac08",
    "css/css-grid/subgrid/subgrid-baseline-014.html":
        "056f8c4e648d5dd3c8a09e2d938f63fcd9bb50b46ec1e2ca781992ce3e141c29",
    "css/css-grid/subgrid/subgrid-baseline-015.html":
        "86747a53ac779a3006cf0b007ac5fb988a8ce24ed4809584e6d38ff2ec905a74",
    "css/css-grid/subgrid/subgrid-baseline-016.html":
        "4d3e4fefcdd7e2e50ec17924571ddc0de160b952f9056c783f6eb5822a26e9ea",
    "css/css-grid/subgrid/subgrid-baseline-017.html":
        "91f14d597a87e68fce91a7857dc48a722d3d981e32ca522e54fa0026e59abfbe",
    "css/css-grid/subgrid/subgrid-baseline-018.html":
        "7672678fd22a15a014af7866c1ecf2e228544820f0edda6a9318b54835773b1b",
    "css/css-grid/subgrid/subgrid-item-aspect-ratio-001.html":
        "3847e86f89d5a3c9c076ed6c8127a6a1956001e58dbb544faf78a580102ddc2f",
    "css/css-grid/subgrid/subgridded-axis-content-distribution-001.html":
        "d114645d3296c8793d0f274f18b71d7dafc5837a8fb8b4fa2f45a97702e7b6c5",
}

# WPT's window, and the body's margin in every UA stylesheet.
WPT_VIEWPORT_WIDTH = 800.0
WPT_BODY_MARGIN = 8.0

# The root's font size, which `rem` is of, and the body's font, in every
# UA stylesheet: 16px, in a family that is not Ahem.
WPT_ROOT_FONT_SIZE = 16.0
WPT_DEFAULT_FONT = (16.0, "serif", "normal")

# The font properties, read as what a text leaf is measured in
# (`wpt_font`) and not as layout of their own.
WPT_FONT_PROPERTIES = {"font", "font-size", "font-family", "line-height"}

# The writing modes a box can have, and their names in a case's style. A
# style says `writingMode` only where it is not horizontal, on every box
# that has it: the property is inherited in CSS and not in a layout tree.
WPT_WRITING_MODES = {
    "horizontal-tb": "horizontalTb",
    "vertical-rl": "verticalRl",
    "vertical-lr": "verticalLr",
}

# The elements read, and the display HTML gives each. A <br> is a forced
# line break (`measure.kind` is `lineBreak`) and has no box of its own.
WPT_ELEMENTS = {"div": "block", "span": "inline", "br": "inline"}

# The flow-relative sizes, as the physical ones they are in a horizontal
# writing mode; `wpt_physical` reads them in the element's own.
WPT_LOGICAL_SIZES = {
    "inline-size": "width",
    "block-size": "height",
    "min-inline-size": "min-width",
    "min-block-size": "min-height",
    "max-inline-size": "max-width",
    "max-block-size": "max-height",
}

WPT_DEFAULTS = {
    "display": "block",
    "position": "static",
    "boxSizing": "contentBox",
    "overflowX": "visible",
    "overflowY": "visible",
    "flexDirection": "row",
    "flexWrap": "noWrap",
    "justifyContent": "normal",
    "alignItems": "normal",
    "alignSelf": "auto",
    "alignContent": "normal",
    "flexGrow": 0.0,
    "flexShrink": 1.0,
}

# Properties that paint and do not lay out: read and dropped.
WPT_PAINT_ONLY = {
    "background",
    "background-color",
    "color",
    "outline",
    "opacity",
    "cursor",
}

# The grid properties, written as the CSS they are, as Taffy's are
# (`TAFFY_GRID_STRINGS`).
WPT_GRID_STRINGS = {
    "grid-template-columns": "gridTemplateColumns",
    "grid-template-rows": "gridTemplateRows",
    "grid-auto-columns": "gridAutoColumns",
    "grid-auto-rows": "gridAutoRows",
    "grid-auto-flow": "gridAutoFlow",
}

# Properties whose value is a keyword written as-is (camel-cased).
WPT_KEYWORDS = {
    "position": "position",
    "box-sizing": "boxSizing",
    "float": "float",
    "clear": "clear",
    "overflow-x": "overflowX",
    "overflow-y": "overflowY",
    "flex-direction": "flexDirection",
    "flex-wrap": "flexWrap",
    "justify-content": "justifyContent",
    "align-items": "alignItems",
    "align-self": "alignSelf",
    "align-content": "alignContent",
    "justify-items": "justifyItems",
    "justify-self": "justifySelf",
}

WPT_SIDES = ("top", "right", "bottom", "left")
WPT_NO_BORDER = {side: 0.0 for side in WPT_SIDES}
WPT_BORDER_WIDTHS = {"thin": 1.0, "medium": 3.0, "thick": 5.0}
WPT_BORDER_STYLES = {
    "none", "hidden", "dotted", "dashed", "solid", "double",
    "groove", "ridge", "inset", "outset",
}

WPT_COLOR_RE = re.compile(r"^(?:#[0-9A-Fa-f]+|(?:rgb|hsl)a?\([^()]*\))$")
# The names of CSS Color 4 § 6.1, and the two keywords beside them.
WPT_COLOR_NAMES = set("""
    aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue
    blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk
    crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki
    darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
    darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue
    dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite
    gold goldenrod gray green greenyellow grey honeydew hotpink indianred indigo ivory khaki
    lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
    lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen
    lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen
    magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen
    mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream
    mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
    palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
    powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown
    seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen
    steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow
    yellowgreen transparent currentcolor
""".split())

# One compound selector: a type, then ids, classes and `:nth-child(<n>)`.
WPT_SELECTOR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*|\*)?((?:[.#][A-Za-z_][\w-]*|:nth-child\(\d+\))*)$")
WPT_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


# The attributes read, or that change no box: any other refuses the page, as
# `dir` and `hidden` would change it. The `data-` ones are the assertions,
# each looked at in `wpt_node`.
WPT_ATTRIBUTES = {"class", "id", "style", "title", "lang"}

# What the scripts of a page may do: load the harness, and check the layout as
# it is, once the page or its fonts are there. One that does more may change
# the page before it is measured.
WPT_SCRIPT_SOURCES = {
    "/resources/testharness.js",
    "/resources/testharnessreport.js",
    "/resources/check-layout-th.js",
}
_CHECK = r"checkLayout\(\s*(?:'[^']*'|\"[^\"]*\")\s*(?:,\s*(?:true|false)\s*)?\)"
WPT_SCRIPT_RE = re.compile(r"^(?:document\.fonts\.ready\.then\(\s*\(\)\s*=>\s*" + _CHECK + r"\s*\)|" + _CHECK + r")?\s*;?$")


class WptElement:
    # `place` is which child of its parent it is, from 1, the elements that
    # are not kept (<script>, <style>) counted; `count` how many it has.
    __slots__ = ("tag", "attrs", "children", "text", "parent", "spaced", "place", "count")

    def __init__(self, tag, attrs, parent):
        self.tag = tag
        self.attrs = attrs
        self.children = []
        self.text = ""
        self.parent = parent
        # Whether white space comes after it, before its next sibling.
        self.spaced = False
        self.count = 0
        self.place = 1
        if parent is not None:
            parent.count += 1
            self.place = parent.count


class WptDocument(html.parser.HTMLParser):
    """The <body>'s element tree, the <style> sheets' text, and the external
    stylesheets linked. Only reads: html.parser runs nothing."""

    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        # The root element, whose first child is the <head> there is even
        # where none is written.
        self.html = WptElement("html", {}, None)
        self.html.count = 1
        self.body = None
        self.scripts = []
        self.stack = []
        self.sheets = []
        self.links = []
        self.in_style = False
        self.in_script = False
        self.in_title = False

    def handle_startendtag(self, tag, attrs):
        # HTML passes over the '/': the element is open until it is closed.
        if tag in ("style", "script", "title"):
            raise Unparsed("a <%s/>" % tag)
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        attrs = {k: (v if v is not None else "") for k, v in attrs}
        if tag in ("style", "script", "link") and self.stack:
            self.stack[-1].count += 1
        if tag == "style":
            self.in_style = True
            self.sheets.append("")
            return
        if tag == "script":
            self.in_script = True
            if "src" in attrs:
                if attrs["src"] not in WPT_SCRIPT_SOURCES:
                    raise Unparsed("the script %s" % attrs["src"])
            self.scripts.append("")
            return
        if tag == "link":
            if "stylesheet" in attrs.get("rel", "").split():
                self.links.append(attrs.get("href", ""))
            return
        if tag == "body" and self.body is not None:
            # One that content opened already, which stays as it is but for
            # the attributes it lacks.
            self.body.attrs = {**attrs, **self.body.attrs}
            return
        if tag == "body":
            self.body = WptElement("body", attrs, self.html)
            self.stack = [self.body]
            return
        if self.body is None:
            if tag == "html":
                self.html.attrs = attrs
                return
            if tag in ("head", "meta", "title"):
                self.in_title = tag == "title"
                return
            # Content before an explicit <body>: HTML opens the body for it.
            self.body = WptElement("body", {}, self.html)
            self.stack = [self.body]
        parent = self.stack[-1]
        element = WptElement(tag, attrs, parent)
        parent.children.append(element)
        if tag not in self.VOID:
            self.stack.append(element)

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
            return
        if tag == "script":
            self.in_script = False
            return
        if tag == "title":
            self.in_title = False
        if tag in ("body", "html"):
            return
        # Close the innermost open element of this name (HTML's p and li
        # closing rules are not needed: those elements are refused anyway).
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if self.in_style:
            self.sheets[-1] += data
        elif self.in_script:
            self.scripts[-1] += data
        elif self.in_title:
            return
        elif not self.stack:
            if data.strip():
                # It opens the body, as a box before one does.
                self.body = WptElement("body", {}, self.html)
                self.body.text = data
                self.stack = [self.body]
        else:
            parent = self.stack[-1]
            parent.text += data
            if parent.children:
                parent.children[-1].spaced = True


def wpt_compound(text):
    """(tag, ids, classes, nth) of one compound selector, or Unparsed."""
    match = WPT_SELECTOR_RE.match(text)
    if not text or not match:
        raise Unparsed("the selector %r" % text)
    tag = match.group(1)
    # A type selector ignores case in HTML, whose names html.parser gives in
    # small letters.
    tag = None if tag in ("*", None) else tag.lower()
    ids = re.findall(r"#([\w-]+)", match.group(2))
    classes = re.findall(r"\.([\w-]+)", match.group(2))
    nth = [int(n) for n in re.findall(r":nth-child\((\d+)\)", match.group(2))]
    return tag, ids, classes, nth


def wpt_selector(text):
    """[(combinator, compound)] from left to right, the first combinator
    None: descendant (' ') and child ('>') combinators, and the
    selector's specificity."""
    tokens = re.split(r"\s*(>)\s*|\s+", text.strip())
    parts = []
    combinator = None
    for token in tokens:
        if token is None or token == "":
            continue
        if token == ">":
            if combinator == ">" or not parts:
                raise Unparsed("the selector %r" % text)
            combinator = ">"
            continue
        parts.append((combinator if parts else None, wpt_compound(token)))
        combinator = " "
    if not parts or combinator == ">":
        raise Unparsed("the selector %r" % text)
    ids = sum(len(compound[1]) for _, compound in parts)
    classes = sum(len(compound[2]) + len(compound[3]) for _, compound in parts)
    tags = sum(1 for _, compound in parts if compound[0])
    return parts, (ids, classes, tags)


def wpt_rules(sheets):
    """[(specificity, order, selector, declarations)] of the sheets.
    Anything this reader does not understand raises Unparsed."""
    rules = []
    order = 0
    for sheet in sheets:
        text = WPT_COMMENT_RE.sub("", sheet)
        if "@" in text:
            raise Unparsed("an at-rule in a <style>")
        for block in text.split("}"):
            if not block.strip():
                continue
            if "{" not in block:
                raise Unparsed("could not read a style rule")
            prelude, body = block.split("{", 1)
            declarations = wpt_declarations(body)
            for selector in prelude.split(","):
                parts, specificity = wpt_selector(selector)
                rules.append((specificity, order, parts, declarations))
                order += 1
    rules.sort(key=lambda rule: (rule[0], rule[1]))
    return rules


def wpt_declarations(text):
    out = []
    for part in text.split(";"):
        if not part.strip():
            continue
        if ":" not in part:
            raise Unparsed("could not read the declaration %r" % part.strip())
        name, value = part.split(":", 1)
        name = name.strip().lower()
        value = " ".join(value.split())
        if "!important" in value:
            raise Unparsed("!important")
        out.append((name, value))
    return out


def wpt_matches_compound(element, compound):
    tag, ids, classes, nth = compound
    if tag and element.tag != tag:
        return False
    if any(element.attrs.get("id") != one for one in ids):
        return False
    have = element.attrs.get("class", "").split()
    if not all(one in have for one in classes):
        return False
    if nth:
        if any(element.place != n for n in nth):
            return False
    return True


def wpt_matches(element, selector):
    """Whether a selector's parts match the element, right to left."""
    return wpt_matches_from(element, selector, len(selector) - 1)


def wpt_matches_from(element, parts, at):
    combinator, compound = parts[at]
    if not wpt_matches_compound(element, compound):
        return False
    if at == 0:
        return True
    ancestor = element.parent
    if combinator == ">":
        return ancestor is not None and wpt_matches_from(ancestor, parts, at - 1)
    while ancestor is not None:
        if wpt_matches_from(ancestor, parts, at - 1):
            return True
        ancestor = ancestor.parent
    return False


def wpt_cascade(element, rules):
    """The element's declared values, in cascade order: matching rules by
    specificity then source order, then the style attribute."""
    declared = {}
    for _, _, selector, declarations in rules:
        if wpt_matches(element, selector):
            for name, value in declarations:
                # Last, and not where a rule before gave it: a flow-relative
                # property and the physical one it is are one property, so
                # their order is what decides between them.
                declared.pop(name, None)
                declared[name] = value
    for name, value in wpt_declarations(element.attrs.get("style", "")):
        declared.pop(name, None)
        declared[name] = value
    return declared


def wpt_attributes(element):
    """Refuses an attribute that is not known to change no box."""
    for name, value in element.attrs.items():
        if name in WPT_ATTRIBUTES or name.startswith("data-"):
            continue
        if name == "onload" and element.tag == "body" and WPT_SCRIPT_RE.match(value.strip()):
            continue
        raise Unparsed("the attribute '%s' of a <%s>" % (name, element.tag))


def wpt_length(text, what):
    value = text.strip()
    if value in TAFFY_DIMENSION_KEYWORDS:
        return keyword(TAFFY_DIMENSION_KEYWORDS[value])
    if value.endswith("%"):
        return percent(float(value[:-1]))
    if value.endswith("rem"):
        return point(float(value[:-3]) * WPT_ROOT_FONT_SIZE)
    if value.endswith("px"):
        return point(float(value[:-2]))
    if value == "0":
        return point(0.0)
    raise Unparsed("%s: %s" % (what, value))


def wpt_grid_string(value):
    """A grid property's CSS, with each `rem` in it made pixels: the
    root's font size is the UA's, nothing in a fixture sets it."""
    return re.sub(
        r"(\d+(?:\.\d+)?)rem\b",
        lambda match: "%gpx" % (float(match.group(1)) * WPT_ROOT_FONT_SIZE),
        value,
    )


def wpt_font(declared, inherited):
    """(size, family, line height) of an element from its declared font
    properties and its parent's: the font a text leaf is measured in.
    Pixel sizes only; a line height is kept as written."""
    size, family, line_height = inherited
    own = False
    for name, value in declared.items():
        if name == "font":
            match = re.match(r"^(\d+(?:\.\d+)?)px(?:/(\S+))?\s+(.+)$", value)
            if not match:
                raise Unparsed("font: %s" % value)
            size = float(match.group(1))
            line_height = match.group(2) or "normal"
            own = True
            family = match.group(3).strip().strip("'\"")
        elif name == "font-size":
            size = wpt_length(value, name)
            if size["unit"] != UNIT_POINT:
                raise Unparsed("font-size: %s" % value)
            size = size["value"]
        elif name == "font-family":
            family = value.strip().strip("'\"")
        elif name == "line-height":
            line_height = value
            own = True
    if own and line_height.endswith("%"):
        # Inherited as the pixels it comes to here, whatever size the text in
        # it has (CSS Inline 3 § 5.2).
        line_height = "%gpx" % (size * float(line_height[:-1]) / 100)
    return size, family, line_height


def wpt_text_measure(element, font, mode):
    """The measure of a <div> holding one word of text and nothing else,
    in Ahem, whose every glyph is a square of the font size with its
    baseline 0.8 of it down, and whose line is that square where the
    line height is 1 (or `normal`, which is 1 in Ahem)."""
    text = element.text.strip()
    if element.children:
        raise Unparsed("text beside elements")
    if any(character.isspace() for character in text):
        raise Unparsed("text of more than one word")
    size, family, line_height = font
    if family.lower() != "ahem":
        raise Unparsed("text in a font other than Ahem")
    if line_height not in ("1", "normal", "%gpx" % size):
        raise Unparsed("line-height: %s" % line_height)
    axis = "horizontal" if mode == "horizontal-tb" else "vertical"
    return {"kind": "text", "text": text, "writingMode": axis, "fontSize": size}


def wpt_inline_content(element, styles, font):
    """Refuses inline-level children that need what a case does not carry:
    the font a line box's height starts from, unless `line-height: 0` makes
    it nothing, and the space between two of them on one line."""
    inline = [style["display"].startswith("inline") and style.get("position", "static") in ("static", "relative")
              and "float" not in style for style in styles]
    if not any(inline):
        return
    if font[2] not in ("0", "0px"):
        raise Unparsed("inline content with a line-height other than 0")
    if not all(inline):
        raise Unparsed("inline content beside block-level boxes")
    for at in range(len(inline) - 1):
        child, after = element.children[at], element.children[at + 1]
        if child.spaced and child.tag != "br" and after.tag != "br":
            raise Unparsed("white space between two inline-level boxes")


def wpt_box_sides(value):
    parts = value.split()
    if not 1 <= len(parts) <= 4:
        raise Unparsed("could not read the edges %r" % value)
    top = parts[0]
    right = parts[1] if len(parts) > 1 else top
    bottom = parts[2] if len(parts) > 2 else top
    left = parts[3] if len(parts) > 3 else right
    return dict(zip(WPT_SIDES, (top, right, bottom, left)))


def wpt_border(value):
    """(width or None, style or None) of a `border` shorthand's value."""
    width = None
    style = None
    # The words of a function are one token.
    for token in re.sub(r"\s+(?=[^()]*\))", "", value).split():
        if token in WPT_BORDER_STYLES:
            style = token
        elif token in WPT_BORDER_WIDTHS or re.match(r"[-+.\d]", token):
            width = token
        elif token.lower() not in WPT_COLOR_NAMES and not WPT_COLOR_RE.match(token):
            raise Unparsed("border: %s" % value)
    return width, style


def wpt_border_width(token):
    if token in WPT_BORDER_WIDTHS:
        return WPT_BORDER_WIDTHS[token]
    length = wpt_length(token, "border-width")
    if length["unit"] != UNIT_POINT:
        raise Unparsed("border-width: %s" % token)
    return length["value"]


def wpt_side(axis, edge, direction, mode):
    """The physical side of a flow-relative edge (CSS Writing Modes 4 § 6.4)."""
    start = edge == "start"
    if axis == "block":
        sides = {
            "horizontal-tb": ("top", "bottom"),
            "vertical-rl": ("right", "left"),
            "vertical-lr": ("left", "right"),
        }[mode]
    else:
        sides = ("left", "right") if mode == "horizontal-tb" else ("top", "bottom")
        start = start == (direction == "ltr")
    return sides[0 if start else 1]


def wpt_physical(name, direction, mode):
    """A flow-relative property's physical name in the element's own
    direction and writing mode, or the name itself."""
    if name in WPT_LOGICAL_SIZES:
        physical = WPT_LOGICAL_SIZES[name]
        if mode == "horizontal-tb":
            return physical
        return physical.replace("width", "\0").replace("height", "width").replace("\0", "height")
    match = re.match(r"^(margin|padding)-(block|inline)-(start|end)$", name)
    if not match:
        return name
    box, axis, edge = match.groups()
    return "%s-%s" % (box, wpt_side(axis, edge, direction, mode))


def wpt_style(declared, direction="ltr", mode="horizontal-tb", display="block"):
    """The case's style object of one element, and its used border widths."""
    style = dict(WPT_DEFAULTS)
    style["display"] = display
    if mode != "horizontal-tb":
        style["writingMode"] = WPT_WRITING_MODES[mode]
    widths = {side: "medium" for side in WPT_SIDES}
    styles = {side: "none" for side in WPT_SIDES}
    for name, value in declared.items():
        if name in WPT_PAINT_ONLY or name in WPT_FONT_PROPERTIES:
            continue
        name = wpt_physical(name, direction, mode)
        if name in ("margin-block", "margin-inline", "padding-block", "padding-inline"):
            box, axis = name.split("-")
            tokens = value.split()
            for edge, token in (("start", tokens[0]), ("end", tokens[-1])):
                style.setdefault(box, {})[wpt_side(axis, edge, direction, mode)] = wpt_length(token, name)
        elif name == "display":
            style["display"] = camel(value)
        elif name in WPT_KEYWORDS:
            style[WPT_KEYWORDS[name]] = camel(value)
        elif name == "overflow":
            x, _, y = value.partition(" ")
            style["overflowX"] = camel(x)
            style["overflowY"] = camel(y or x)
        elif name in TAFFY_SIZE_ATTRS:
            style[TAFFY_SIZE_ATTRS[name]] = wpt_length(value, name)
        elif name in ("margin", "padding"):
            for side, token in wpt_box_sides(value).items():
                style.setdefault(name, {})[side] = wpt_length(token, name)
        elif name.startswith(("margin-", "padding-")) and name.split("-", 1)[1] in WPT_SIDES:
            box, side = name.split("-", 1)
            style.setdefault(box, {})[side] = wpt_length(value, name)
        elif name in ("top", "right", "bottom", "left"):
            style.setdefault("inset", {})[name] = wpt_length(value, name)
        elif name == "border":
            width, kind = wpt_border(value)
            for side in WPT_SIDES:
                widths[side] = width or "medium"
                styles[side] = kind or "none"
        elif name.startswith("border-") and name[7:] in WPT_SIDES:
            width, kind = wpt_border(value)
            widths[name[7:]] = width or "medium"
            styles[name[7:]] = kind or "none"
        elif name == "border-width":
            widths.update(wpt_box_sides(value))
        elif name == "border-style":
            styles.update(wpt_box_sides(value))
        elif name.startswith("border-") and name.endswith("-width") and name[7:-6] in WPT_SIDES:
            widths[name[7:-6]] = value
        elif name.startswith("border-") and name.endswith("-style") and name[7:-6] in WPT_SIDES:
            styles[name[7:-6]] = value
        elif name.startswith("border-") and name.endswith("-color"):
            continue
        elif name in WPT_GRID_STRINGS:
            style[WPT_GRID_STRINGS[name]] = wpt_grid_string(value)
        elif name == "grid-template":
            # `<rows> / <columns>`; a template with areas in it is not.
            if '"' in value or "'" in value:
                raise Unparsed("grid-template: %s" % value)
            rows, slash, columns = wpt_grid_string(value).partition("/")
            if slash:
                style["gridTemplateRows"] = rows.strip()
                style["gridTemplateColumns"] = columns.strip()
            elif rows.strip().lower() == "none":
                # Neither, whatever was declared before it.
                style.pop("gridTemplateRows", None)
                style.pop("gridTemplateColumns", None)
            else:
                raise Unparsed("grid-template: %s" % value)
        elif name in ("grid-column", "grid-row"):
            key = "gridColumn" if name == "grid-column" else "gridRow"
            start, slash, end = value.partition("/")
            style[key] = {"start": start.strip()}
            if slash:
                style[key]["end"] = end.strip()
            elif re.match(r"^-?[A-Za-z_][\w-]*$", start.strip()) and start.strip() != "auto":
                # A lone name is the end's name too (CSS Grid 1 § 8.4).
                style[key]["end"] = start.strip()
        elif name in TAFFY_GRID_LINES:
            key, side = TAFFY_GRID_LINES[name]
            style.setdefault(key, {})[side] = value
        elif name in ("gap", "row-gap", "column-gap", "grid-gap"):
            if name in ("gap", "grid-gap"):
                parts = value.split()
                row = parts[0]
                column = parts[1] if len(parts) > 1 else row
            else:
                row = column = value
            for side, token in (("row", row), ("column", column)):
                if name not in ("gap", "grid-gap") and not name.startswith(side):
                    continue
                if token == "normal":
                    # Over a gap declared before it.
                    style.get("gap", {}).pop(side, None)
                else:
                    style.setdefault("gap", {})[side] = wpt_length(token, name)
        elif name == "aspect-ratio":
            numbers = [part.strip() for part in value.split("/")]
            if len(numbers) > 2 or any(not re.match(r"^\d+(\.\d+)?$", one) for one in numbers):
                raise Unparsed("aspect-ratio: %s" % value)
            if any(float(one) == 0 for one in numbers):
                raise Unparsed("aspect-ratio: %s, which is as auto" % value)
            style["aspectRatio"] = float(numbers[0]) / (float(numbers[1]) if len(numbers) == 2 else 1.0)
        elif name in ("flex-grow", "flex-shrink"):
            style["flexGrow" if name == "flex-grow" else "flexShrink"] = float(value)
        elif name == "flex-basis":
            style["flexBasis"] = wpt_length(value, name)
        elif name in ("direction", "writing-mode"):
            # Read by the caller, which sees what is inherited.
            continue
        else:
            raise Unparsed("the property '%s'" % name)

    # CSS Backgrounds 3 § 3.3: a border whose style is none or hidden is 0 wide.
    used = {}
    for side in WPT_SIDES:
        if styles[side] not in WPT_BORDER_STYLES:
            raise Unparsed("border-%s-style: %s" % (side, styles[side]))
        used[side] = 0.0 if styles[side] in ("none", "hidden") else wpt_border_width(widths[side])
        if used[side]:
            style.setdefault("border", {})[side] = point(used[side])
    return style, used


def wpt_features(style, features):
    display = style.get("display")
    if display in ("block", "flowRoot"):
        features.add("block")
    if display.startswith("table") or display.startswith("inlineTable"):
        features.add("table")
    if display in ("grid", "inlineGrid") or any(key.startswith("grid") for key in style):
        features.add("grid")
    if display.startswith("inline") and display not in ("inlineFlex", "inlineGrid"):
        features.add("inline")
    if "float" in style or "clear" in style:
        features.update(("float", "block"))
    if style.get("boxSizing") == "contentBox":
        features.add("box-sizing")
    if "scroll" in (style.get("overflowX"), style.get("overflowY")):
        features.add("overflow-scroll")
    if "writingMode" in style:
        features.add("vertical-writing-mode")


WPT_CHECKED = {
    "data-offset-x",
    "data-offset-y",
    "data-expected-width",
    "data-expected-height",
    "data-expected-margin-left",
    "data-expected-margin-right",
}


def wpt_node(element, rules, parent, features, offset_base=None, font=WPT_DEFAULT_FONT):
    """(node json, expected json) of one element and its subtree. `parent` is
    the parent's (style, used border, direction, whether it is positioned, the
    body's margins if it is the body, else None, and its writing mode). `offset_base` is where
    an offset is measured from when the parent is not the offsetParent: the
    nearest positioned ancestor's used border, or the body's margins."""
    parent_style, parent_border, parent_direction, parent_positioned, body_margins, parent_mode = parent
    if element.tag not in WPT_ELEMENTS:
        raise Unparsed("a <%s> element" % element.tag)
    wpt_attributes(element)
    declared = wpt_cascade(element, rules)
    direction = declared.get("direction", parent_direction)
    if direction not in ("ltr", "rtl"):
        raise Unparsed("direction: %s" % direction)
    mode = declared.get("writing-mode", parent_mode)
    if mode not in WPT_WRITING_MODES:
        raise Unparsed("writing-mode: %s" % mode)
    font = wpt_font(declared, font)
    measure = wpt_text_measure(element, font, mode) if element.text.strip() else None
    style, border = wpt_style(declared, direction, mode, WPT_ELEMENTS[element.tag])
    if element.tag == "br":
        if len(declared) > 0:
            raise Unparsed("a style on a <br>")
        measure = {"kind": "lineBreak"}
    elif parent_style["display"] in ("grid", "inlineGrid", "flex", "inlineFlex") \
            and style["display"].startswith("inline"):
        # CSS Display 3 § 2.7: an item of a flex or grid container is
        # block-level.
        style["display"] = {"inline": "block", "inlineBlock": "block"}.get(
            style["display"], style["display"][6:].lower()
        )
    if direction != parent_direction:
        style["direction"] = direction
    wpt_features(style, features)

    expected = {}

    def expect(side, number):
        if expected.setdefault(side, number) != number:
            raise Unparsed("two assertions put its %s edge at %g and at %g" % (side, expected[side], number))

    for attribute, value in element.attrs.items():
        if not attribute.startswith("data-") or attribute in ("data-description",):
            continue
        if attribute not in WPT_CHECKED:
            raise Unparsed("it asserts %s, which a layout box does not hold" % attribute)
        number = float(value)
        if attribute in ("data-offset-x", "data-offset-y"):
            # offsetLeft and offsetTop are taken from the offsetParent's
            # PADDING edge (CSSOM View § 7), and from the initial containing
            # block when that parent is the body; a case records a box from
            # its parent's BORDER edge. Only a parent that is the offsetParent
            # can be translated without laying anything else out.
            side = "left" if attribute == "data-offset-x" else "top"
            if body_margins is not None:
                number -= body_margins[side]
            elif parent_positioned:
                number += parent_border[side]
            elif offset_base is not None:
                # From an ancestor: `offsetLeft` / `offsetTop` are read as
                # the box's place in the frame of its nearest positioned
                # ancestor's border box, or of the root, which is the frame
                # LayoutConformanceTests keeps as it walks down.
                kind, edges = offset_base
                number += edges[side] if kind == "box" else -edges[side]
                expected["offset" + side.capitalize()] = number
                continue
            else:
                raise Unparsed("%s is measured from a box that is not its parent" % attribute)
            expect(side, number)
        elif attribute == "data-expected-width":
            expected["width"] = number
        elif attribute == "data-expected-height":
            expected["height"] = number
        elif attribute in ("data-expected-margin-left", "data-expected-margin-right"):
            # A block-level box's border box starts at its containing block's
            # content edge plus its used margin-left (CSS 2.1 § 10.3.3).
            side = attribute.rpartition("-")[2]
            if parent_mode != "horizontal-tb":
                raise Unparsed("a used margin in a vertical writing mode")
            if style.get("float") or style.get("position") in ("absolute", "fixed"):
                raise Unparsed("a used margin of a box that is not in flow")
            if side == "right" and (style.get("margin") or {}).get("right", point(0.0))["unit"] != UNIT_AUTO:
                # Only an auto margin-right is what is left of the line. Of
                # another, the browser gives back what was specified, wherever
                # the box is: there is nothing of the layout to compare.
                expected.setdefault("notCompared", []).append(attribute)
                continue
            padding = (parent_style.get("padding") or {}).get(side, point(0.0))
            if padding["unit"] != UNIT_POINT:
                raise Unparsed("a used margin inside a percentage padding")
            # `right` is from the parent's right border edge to the box's.
            expect(side, parent_border[side] + padding["value"] + number)

    node = {"style": style}
    if measure is not None:
        node["measure"] = measure
        features.add("text")
    kids = []
    expected_kids = []
    positioned = style.get("position", "static") != "static"
    if positioned:
        child_base = ("box", border)
    elif body_margins is not None:
        child_base = ("body", body_margins)
    else:
        child_base = offset_base
    for child in element.children:
        kid, kid_expected = wpt_node(
            child, rules, (style, border, direction, positioned, None, mode), features, child_base, font
        )
        kids.append(kid)
        expected_kids.append(kid_expected)
    if style["display"] not in ("grid", "inlineGrid", "flex", "inlineFlex"):
        wpt_inline_content(element, [kid["style"] for kid in kids], font)
    if kids:
        node["children"] = kids
        expected["children"] = expected_kids
    return node, expected


def convert_wpt_case(path, source):
    document = WptDocument()
    document.feed(source)
    document.close()
    for href in document.links:
        if href != "/fonts/ahem.css":
            raise Unparsed("the stylesheet %s, which is not read" % href)
    for script in document.scripts:
        if not WPT_SCRIPT_RE.match(" ".join(script.split())):
            raise Unparsed("a script that does more than check the layout")
    if document.body is None:
        raise Unparsed("no <body>")
    rules = wpt_rules(document.sheets)
    body = document.body
    if body.text.strip():
        raise Unparsed("text in the body")
    wpt_attributes(document.html)
    wpt_attributes(body)
    # The root element has no box of its own in a case: what is said of it has
    # to be what it is without.
    for name, value in wpt_cascade(document.html, rules).items():
        if name in WPT_PAINT_ONLY:
            continue
        if name in ("margin", "padding") and all(wpt_length(t, name)["value"] == 0 for t in value.split()):
            continue
        raise Unparsed("the root element's '%s'" % name)

    declared = wpt_cascade(body, rules)
    font = wpt_font(declared, WPT_DEFAULT_FONT)
    margins = {side: WPT_BODY_MARGIN for side in WPT_SIDES}
    for name, value in declared.items():
        if name in WPT_FONT_PROPERTIES:
            continue
        if name == "margin":
            margins = {s: wpt_body_margin(t) for s, t in wpt_box_sides(value).items()}
        elif name.startswith("margin-") and name[7:] in WPT_SIDES:
            margins[name[7:]] = wpt_body_margin(value)
        elif name in ("padding",) and all(wpt_length(t, name)["value"] == 0 for t in value.split()):
            continue
        elif name == "direction" and value.strip().lower() in ("ltr", "rtl"):
            continue
        elif name not in WPT_PAINT_ONLY:
            raise Unparsed("the body's '%s'" % name)

    direction = declared.get("direction", "ltr").strip().lower()
    features = {"block"}
    root_style = dict(WPT_DEFAULTS)
    root_style["width"] = point(WPT_VIEWPORT_WIDTH - margins["left"] - margins["right"])
    kids = []
    expected_kids = []
    for child in body.children:
        if wpt_is_prose(child, body, rules):
            continue
        kid, kid_expected = wpt_node(
            child, rules, (root_style, WPT_NO_BORDER, direction, False, margins, "horizontal-tb"), features, None, font
        )
        kids.append(kid)
        expected_kids.append(kid_expected)
    if not any(wpt_has_expectation(kid) for kid in expected_kids):
        raise Unparsed("no box in it carries an expectation")

    root = {"style": root_style, "children": kids}
    return {
        "name": os.path.splitext(path)[0].replace("/", "__"),
        "file": path,
        "direction": direction,
        "features": sorted(features),
        "viewport": {"width": WPT_VIEWPORT_WIDTH, "height": None},
        "root": root,
        "expected": {"children": expected_kids},
    }


def wpt_is_prose(element, body, rules):
    """Whether it is a <p> that says what the page should look like, which a
    case can do without: only text, above every checked box, and nothing
    checked but sizes, so that how high its lines are is in no answer."""
    if element.tag != "p" or element.children or element.attrs or wpt_cascade(element, rules):
        return False
    checked = [{name for name in one.attrs if name in WPT_CHECKED} for one in wpt_descendants(body)]
    above = checked[:next(k for k, one in enumerate(wpt_descendants(body)) if one is element)]
    return not any(above) and set().union(*checked) <= {"data-expected-width", "data-expected-height"}


def wpt_descendants(element):
    """The elements in one, in the order of the page."""
    return [one for child in element.children for one in (child, *wpt_descendants(child))]


def wpt_body_margin(text):
    length = wpt_length(text, "the body's margin")
    if length["unit"] != UNIT_POINT:
        raise Unparsed("the body's margin: %s" % text)
    return length["value"]


def wpt_has_expectation(expected):
    if any(key in expected for key in ("left", "right", "top", "width", "height", "offsetLeft", "offsetTop")):
        return True
    return any(wpt_has_expectation(kid) for kid in expected.get("children", []))


def fetch_wpt(spec, suite, cache_dir, use_cache):
    """WPT is far too big to download whole: each file of WPT_FILES is fetched
    from raw.githubusercontent.com at the pinned revision, and cached."""
    files = {}
    from_cache = True
    for path, sha256 in WPT_FILES.items():
        url = WPT_RAW.format(owner_repo=spec["owner_repo"], revision=spec["revision"], path=path)
        cache_path = os.path.join(cache_dir, "wpt-%s" % spec["revision"], *path.split("/"))
        files[path], cached = download.cached(url, cache_path, download.sha256(sha256), use_cache)
        from_cache = from_cache and cached
    url = WPT_RAW.format(owner_repo=spec["owner_repo"], revision=spec["revision"], path="…")
    return files, url, files_digest(files), from_cache


def convert_wpt(files):
    cases = []
    for path in sorted(files):
        cases.append(
            converted(
                lambda: convert_wpt_case(path, decode(files[path])),
                lambda note: unparsed_case(
                    os.path.splitext(path)[0].replace("/", "__"), path, "ltr", note, WPT_DEFAULTS
                ),
            )
        )
    return cases, len(files)


# ==============================================================================
# The suites, and the driver
# ==============================================================================

# `cases` and `unparsed` are how many come of the pinned revision: what is
# dropped, or no longer understood, is a count that moved.
SUITES = {
    "yoga": {
        "owner_repo": YOGA_OWNER_REPO,
        "revision": YOGA_REVISION,
        "sha256": YOGA_SHA256,
        "source": "https://github.com/" + YOGA_OWNER_REPO,
        "fetch": fetch_archive,
        # The generated gtest files.
        "keep": lambda p: p.startswith(YOGA_DIR) and p.endswith(".cpp"),
        "convert": convert_yoga,
        "cases": 1086,
        "unparsed": 0,
    },
    "taffy": {
        "owner_repo": TAFFY_OWNER_REPO,
        "revision": TAFFY_REVISION,
        "sha256": TAFFY_SHA256,
        "source": "https://github.com/" + TAFFY_OWNER_REPO,
        "fetch": fetch_archive,
        "keep": lambda p: p.startswith(TAFFY_DIR) and p.endswith(".xml"),
        "convert": convert_taffy,
        "cases": 6696,
        "unparsed": 0,
    },
    "wpt": {
        "owner_repo": WPT_OWNER_REPO,
        "revision": WPT_REVISION,
        "source": "https://github.com/" + WPT_OWNER_REPO,
        "fetch": fetch_wpt,
        "convert": convert_wpt,
        "cases": 30,
        "unparsed": 4,
    },
}


CASE_FILE_RE = re.compile(r"^\d+\.json$")


def write_json(path, document):
    data = json.dumps(document, indent=1, sort_keys=True, allow_nan=False) + "\n"
    download.replace(path, data.encode("utf-8"))


def write_split(suite, spec, cases, out_dir):
    """Write the split shape: one index plus one file per case.

    `index.json` is the machine entry point: a test runner reads it once, filters
    on `features` at listing time, and then reads only the cases it will run.
    Case files are numbered by position in the sorted order, so no name ever has
    to be sanitized into a path.
    """
    suite_dir = os.path.join(out_dir, suite)
    cases_dir = os.path.join(suite_dir, "cases")
    os.makedirs(cases_dir, exist_ok=True)

    # Without it there are no cases, whatever a stopped run leaves of them.
    index_path = os.path.join(suite_dir, "index.json")
    if os.path.exists(index_path):
        os.remove(index_path)

    entries = []
    for index, case in enumerate(cases):
        relative = "cases/%d.json" % index
        entries.append(
            {"name": case["name"], "features": case["features"], "file": relative}
        )
        write_json(os.path.join(cases_dir, "%d.json" % index), case)

    # Drop numbered case files a previous, longer run left behind, so the
    # directory never holds anything index.json does not name.
    stale = 0
    for name in os.listdir(cases_dir):
        if CASE_FILE_RE.match(name) and int(name[:-5]) >= len(cases):
            os.remove(os.path.join(cases_dir, name))
            stale += 1

    write_json(
        index_path,
        {
            "suite": suite,
            "source": spec["source"],
            "revision": spec["revision"],
            "generator": GENERATOR,
            "caseCount": len(cases),
            "cases": entries,
        },
    )
    return index_path, cases_dir, stale


def suite_problems(spec, cases):
    """What is wrong with a suite as a whole: other counts than its revision
    has, and names that are not one case's, by which the runner keeps them."""
    unparsed = sum(1 for case in cases if "unparsed" in case["features"])
    problems = []
    for what, found, wanted in (("cases", len(cases), spec["cases"]), ("unparsed cases", unparsed, spec["unparsed"])):
        if found != wanted:
            problems.append("%d %s, where the pinned revision has %d" % (found, what, wanted))
    files = {}
    for case in cases:
        files.setdefault(case["name"], []).append(case["file"])
    for name in sorted(files):
        if len(files[name]) > 1:
            problems.append("%d cases named %s: %s" % (len(files[name]), name, ", ".join(files[name])))
    return problems


def assertions_left_out(expected):
    """How many assertions of a case are not compared, over its boxes."""
    return len(expected.get("notCompared", [])) + sum(assertions_left_out(kid) for kid in expected.get("children", []))


def run_suite(suite, out_dir, cache_dir, use_cache):
    """Fetch, convert and write a suite; (how many cases, what is wrong)."""
    spec = SUITES[suite]
    files, url, digest, cached = spec["fetch"](spec, suite, cache_dir, use_cache)
    cases, file_count = spec["convert"](files)
    cases.sort(key=lambda case: case["name"])

    document = {
        "suite": suite,
        "source": spec["source"],
        "revision": spec["revision"],
        "generator": GENERATOR,
        "caseCount": len(cases),
        "cases": cases,
    }

    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, suite + ".json")
    write_json(out_path, document)
    index_path, cases_dir, stale = write_split(suite, spec, cases, out_dir)

    print("suite      %s" % suite)
    print("url        %s%s" % (url, " (cached)" if cached else ""))
    print("revision   %s" % spec["revision"])
    print("sha256     %s" % digest)
    print("sources    %d files" % file_count)
    print("cases      %d" % len(cases))
    unparsed = sum(1 for case in cases if "unparsed" in case["features"])
    if unparsed:
        print("unparsed   %d" % unparsed)
    left_out = sum(assertions_left_out(case.get("expected") or {}) for case in cases)
    if left_out:
        print("left out   %d assertions of cases that run (`notCompared`)" % left_out)
    print("combined   %s" % out_path)
    print("index      %s" % index_path)
    print("cases dir  %s (%d files%s)"
          % (cases_dir, len(cases), ", %d stale removed" % stale if stale else ""))
    problems = suite_problems(spec, cases)
    for problem in problems:
        print("error      %s" % problem)
    print()
    return len(cases), problems


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Fetch the layout conformance suites at pinned revisions and "
            "convert them to JSON: yoga and taffy, the generated tests those "
            "projects commit, and wpt, web-platform-tests' check-layout tests "
            "of floats and subgrids."
        ),
        epilog=(
            "The default of --out is in a folder .gitignore leaves out. Each suite is written twice: <out>/<suite>.json holds "
            "every case in one document, to read by hand, while "
            "<out>/<suite>/index.json plus <out>/<suite>/cases/<i>.json is the "
            "machine entry point, so a runner reads only the cases it runs. "
            "What is downloaded is cached under <out>/cache, keyed by revision, "
            "and compared with the SHA-256 pinned here each time it is read. "
            "Everything downloaded is untrusted data: it is read, never "
            "executed, and never committed."
        ),
    )
    parser.add_argument(
        "--out",
        default=os.path.join(BASE_DIR, "data", "layout"),
        metavar="DIR",
        help="where the JSON goes (default: %(default)s)",
    )
    parser.add_argument(
        "--suite",
        action="append",
        choices=sorted(SUITES),
        help="fetch only this suite; may be repeated (default: all of them)",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="download again, and replace what is cached",
    )
    args = parser.parse_args(argv)

    out_dir = os.path.abspath(args.out)
    cache_dir = os.path.normpath(os.path.join(out_dir, "cache"))

    total = 0
    wrong = []
    for suite in args.suite or sorted(SUITES):
        count, problems = run_suite(suite, out_dir, cache_dir, not args.no_cache)
        total += count
        wrong += ["%s: %s" % (suite, problem) for problem in problems]
    print("%d cases in all" % total)
    for problem in wrong:
        print(problem, file=sys.stderr)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
