#!/usr/bin/env python3
"""Fetch and convert the Yoga and Taffy layout conformance suites.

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

Run it from anywhere; paths are resolved against this script, not the cwd:

    python3 -I tools/conformance/layout/fetch.py
    python3 -I tools/conformance/layout/fetch.py --out /some/dir
    python3 -I tools/conformance/layout/fetch.py --suite yoga

Everything downloaded is untrusted data. It is read, never executed: the
tarballs are opened in memory, member paths are validated (no absolute paths, no
"..", regular files only), and nothing from them is imported or run. The data
lands in a gitignored path and is never committed.

Python 3 standard library only.

--------------------------------------------------------------------------------
The `features` tokens this script emits
--------------------------------------------------------------------------------
`features` names everything a case needs that is NOT flexbox. Flexbox, absolute
positioning, writing direction (ltr/rtl), gaps, min/max, margins, padding,
borders and aspect ratio are all in scope and are never marked.

    "grid"                   CSS Grid: display:grid, or any grid-* property
    "block"                  CSS block layout: display:block or display:flow-root
    "float"                  float / clear
    "text"                   a leaf sized by the harness measure function
    "baseline"               a measured (text) leaf is an item of a container
                             using baseline alignment, so the harness must
                             report a baseline for it
    "display-contents"       display:contents
    "box-sizing"             box-sizing:content-box (both suites default to
                             border-box)
    "scrollbar"              a non-zero scrollbar width that takes up space
    "overflow-scroll"        overflow:scroll on either axis
    "contain"                the `contain` property (Taffy only)
    "text-align"             the `text-align` property (Taffy only, block layout)
    "vertical-writing-mode"  writing-mode:vertical-* (Taffy only)
    "flex-balance"           flex-wrap:balance / flex-line-count, from CSS
                             Flexbox Level 2 (Taffy only)
    "no-rounding"            the suite asserts unrounded layout for this case
    "unparsed"               the parser could not fully understand the case; it
                             is kept, with a "note" saying what defeated it, and
                             with whatever was understood left out

--------------------------------------------------------------------------------
Raising the pinned revisions
--------------------------------------------------------------------------------
Pick the new commit, put its FULL sha in YOGA_REVISION / TAFFY_REVISION below,
re-run this script, and say in the commit message why the revision was raised and
how the case counts moved. Nothing else needs changing unless the suites change
shape -- if they do, the parser will say so by marking cases "unparsed" rather
than dropping them.
"""

import argparse
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import urllib.request

# --- The pinned revisions -----------------------------------------------------
# A full commit sha each. See "Raising the pinned revisions" above.

YOGA_OWNER_REPO = "facebook/yoga"
YOGA_REVISION = "3a201ff472877df6558e05a1719edd273c2373e7"

TAFFY_OWNER_REPO = "DioxusLabs/taffy"
TAFFY_REVISION = "497de49c200daee81a18ce627bec98d5340ae57a"

GENERATOR = "tools/conformance/layout/fetch.py"

# `tools/conformance/`: the directory a relative --out is resolved against.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODELOAD = "https://codeload.github.com/{owner_repo}/tar.gz/{revision}"

# A generic client name: never anything about the user or their project.
USER_AGENT = "anbu-conformance-fetch/1 (python-urllib)"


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


def fetch_tarball(url, cache_path, use_cache):
    """Return the tarball's bytes, from the cache when it is there."""
    if use_cache and os.path.exists(cache_path):
        with open(cache_path, "rb") as handle:
            return handle.read(), True
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request) as response:  # noqa: S310 (https only)
        data = response.read()
    if use_cache:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        tmp = cache_path + ".part"
        with open(tmp, "wb") as handle:
            handle.write(data)
        os.replace(tmp, cache_path)
    return data, False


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


# The parser is strict on purpose: when a suite changes shape, a case is kept and
# marked "unparsed" with a note rather than dropped or crashing the run.
PARSE_ERRORS = (Unparsed, ValueError, KeyError, IndexError, TypeError)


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
#   yoga/style/Style.h:930-948   (the member initialisers)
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
    """Yield (name, body_lines) for each TEST(YogaTest, ...) in a file."""
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        match = YOGA_TEST_RE.match(lines[index])
        if match is None:
            index += 1
            continue
        body = []
        index += 1
        while index < len(lines) and lines[index] != "}":
            body.append(lines[index])
            index += 1
        index += 1
        yield match.group(1), body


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
        for name, body in yoga_split_test(text):
            try:
                root, blocks = yoga_parse_test(body)
            except PARSE_ERRORS as error:
                cases.append(
                    unparsed_case(name, path, "ltr", str(error), YOGA_DEFAULTS)
                )
                continue

            seen = set()
            for _root_name, direction, viewport, layouts in blocks:
                case_name = name if direction == "ltr" else name + "#rtl"
                while case_name in seen:
                    case_name += "'"
                seen.add(case_name)
                try:
                    case = {
                        "name": case_name,
                        "file": path,
                        "direction": direction,
                        "features": sorted(yoga_features(root)),
                        "viewport": viewport,
                        "root": yoga_node_json(root, YOGA_DEFAULTS),
                        "expected": yoga_expected_json(root, layouts),
                    }
                except PARSE_ERRORS as error:
                    case = unparsed_case(
                        case_name, path, direction, str(error), YOGA_DEFAULTS
                    )
                    case["viewport"] = viewport
                cases.append(case)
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


def taffy_viewport_axis(text):
    value = text.strip()
    # max-content is Taffy's "undefined / shrink to fit" available space.
    if value in ("max-content", "min-content", "auto"):
        return None
    if value.endswith("px"):
        return float(value[:-2])
    raise Unparsed("could not read the viewport size %r" % value)


def taffy_style(attrs, case_direction):
    style = dict(TAFFY_DEFAULTS)
    used = set(TAFFY_HANDLED_ELSEWHERE)

    for attr, key in TAFFY_ALWAYS:
        used.add(attr)
        if attr in attrs:
            style[key] = camel(attrs[attr])
    # Taffy's align-self / justify-self are Option<AlignSelf>; "auto" and an
    # absent attribute are the same "inherit from the container" state.
    if style.get("alignSelf") == "normal":
        style["alignSelf"] = "auto"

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
            value = camel(attrs[attr])
            style[key] = "auto" if value == "normal" else value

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

    # `direction` is set on every node by the generator; it is written only when
    # it differs from the case's own direction, which is the default.
    if attrs.get("direction", case_direction) != case_direction:
        style["direction"] = attrs["direction"]

    unknown = sorted(set(attrs) - used)
    if unknown:
        raise Unparsed("unknown attributes %s" % ", ".join(unknown))
    return style


def taffy_node_json(element, case_direction, features):
    if element.name not in ("div", "text"):
        raise Unparsed("unknown input element <%s>" % element.name)
    style = taffy_style(element.attrs, case_direction)
    out = {"style": style}

    children = taffy_child_elements(element)
    if children:
        if element.text.strip():
            raise Unparsed("an element with both text and child elements")
        out["children"] = [
            taffy_node_json(child, case_direction, features) for child in children
        ]
    else:
        text = element.text.strip()
        if text:
            # Every non-empty leaf is given the Ahem text measure function;
            # the writing mode defaults to horizontal.
            mode = element.attrs.get("writing-mode", "horizontal-tb")
            vertical = "vertical" in mode
            out["measure"] = {
                "kind": "text",
                "text": text,
                "writingMode": "vertical" if vertical else "horizontal",
            }
            features.add("text")
            if vertical:
                features.add("vertical-writing-mode")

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
        try:
            case = convert_taffy_case(path, decode(files[path]))
        except PARSE_ERRORS as error:
            case = unparsed_case(
                os.path.splitext(os.path.basename(path))[0],
                path,
                "rtl" if path.endswith("_rtl.xml") else "ltr",
                str(error),
                TAFFY_DEFAULTS,
            )
        cases.append(case)

    # Taffy's names repeat across the test groups; make the duplicates unique by
    # the group they come from, deterministically.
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
# The suites, and the driver
# ==============================================================================

SUITES = {
    "yoga": {
        "owner_repo": YOGA_OWNER_REPO,
        "revision": YOGA_REVISION,
        "source": "https://github.com/" + YOGA_OWNER_REPO,
        # The generated gtest files, plus the measure function they install.
        "keep": lambda p: p.startswith(YOGA_DIR) and p.endswith(".cpp"),
        "convert": convert_yoga,
    },
    "taffy": {
        "owner_repo": TAFFY_OWNER_REPO,
        "revision": TAFFY_REVISION,
        "source": "https://github.com/" + TAFFY_OWNER_REPO,
        "keep": lambda p: p.startswith(TAFFY_DIR) and p.endswith(".xml"),
        "convert": convert_taffy,
    },
}


CASE_FILE_RE = re.compile(r"^\d+\.json$")


def write_json(path, document):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=1, sort_keys=True)
        handle.write("\n")


def write_split(suite, spec, cases, out_dir):
    """Write the split shape: one index plus one file per case.

    `index.json` is the machine entry point: a test runner reads it once, filters
    on `features` at listing time, and then reads only the cases it will run.
    Case files are numbered by position in the sorted order, so no name ever has
    to be sanitised into a path.
    """
    suite_dir = os.path.join(out_dir, suite)
    cases_dir = os.path.join(suite_dir, "cases")
    os.makedirs(cases_dir, exist_ok=True)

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

    index_path = os.path.join(suite_dir, "index.json")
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


def run_suite(suite, out_dir, cache_dir, use_cache):
    spec = SUITES[suite]
    url = CODELOAD.format(owner_repo=spec["owner_repo"], revision=spec["revision"])
    cache_path = os.path.join(cache_dir, "%s-%s.tar.gz" % (suite, spec["revision"]))

    data, cached = fetch_tarball(url, cache_path, use_cache)
    files = read_members(data, spec["keep"])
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
    print("sha256     %s" % hashlib.sha256(data).hexdigest())
    print("sources    %d files" % file_count)
    print("cases      %d" % len(cases))
    unparsed = sum(1 for case in cases if "unparsed" in case["features"])
    if unparsed:
        print("unparsed   %d" % unparsed)
    print("combined   %s" % out_path)
    print("index      %s" % index_path)
    print("cases dir  %s (%d files%s)"
          % (cases_dir, len(cases), ", %d stale removed" % stale if stale else ""))
    print()
    return len(cases)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Fetch the Yoga and Taffy layout conformance suites at pinned "
            "revisions and convert their committed generated tests to JSON."
        ),
        epilog=(
            "A relative --out is resolved against tools/conformance/, so the "
            "default lands in tools/conformance/data/layout, which .gitignore "
            "leaves out. Each suite is written twice: <out>/<suite>.json holds "
            "every case in one document, to read by hand, while "
            "<out>/<suite>/index.json plus <out>/<suite>/cases/<i>.json is the "
            "machine entry point, so a runner reads only the cases it runs. "
            "The tarballs are cached under <out>/../cache keyed by revision. "
            "Everything downloaded is untrusted data: it is read, never "
            "executed, and never committed."
        ),
    )
    parser.add_argument(
        "--out",
        default=os.path.join("data", "layout"),
        metavar="DIR",
        help=(
            "where the JSON goes; a relative path is resolved against "
            "tools/conformance/ (default: data/layout)"
        ),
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
        help="download even when a cached tarball for the revision is there",
    )
    args = parser.parse_args(argv)

    out_dir = args.out
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(BASE_DIR, out_dir)
    out_dir = os.path.normpath(out_dir)
    cache_dir = os.path.normpath(os.path.join(out_dir, os.pardir, "cache"))

    total = 0
    for suite in args.suite or sorted(SUITES):
        total += run_suite(suite, out_dir, cache_dir, not args.no_cache)
    print("%d cases in all" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
