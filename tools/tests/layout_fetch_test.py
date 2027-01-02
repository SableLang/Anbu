"""What tools/conformance/layout/fetch.py reads of a test, and what it refuses:
made-up tests, a few lines each."""

import contextlib
import importlib.util
import inspect
import io
import json
import os
import re
import tarfile
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location("layout_fetch", os.path.join(HERE, "..", "conformance", "layout", "fetch.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)

YOGA_BODY = """  YGConfigRef config = YGConfigNew();

  YGNodeRef root = YGNodeNewWithConfig(config);
  YGNodeStyleSetWidth(root, 100);
%s  YGNodeCalculateLayout(root, YGUndefined, YGUndefined, YGDirectionLTR);

  ASSERT_FLOAT_EQ(0, YGNodeLayoutGetLeft(root));
  ASSERT_FLOAT_EQ(0, YGNodeLayoutGetTop(root));
  ASSERT_FLOAT_EQ(100, YGNodeLayoutGetWidth(root));
  ASSERT_FLOAT_EQ(0, YGNodeLayoutGetHeight(root));

  YGNodeFreeRecursive(root);

  YGConfigFree(config);
}
"""


def yoga(*heads, more=""):
    text = "\n".join(head + "\n" + YOGA_BODY % more for head in heads)
    return fetch.convert_yoga({"tests/generated/a.cpp": text.encode()})[0]


def notes(cases):
    return {case["name"]: case.get("note") for case in cases}


class Yoga(unittest.TestCase):
    def test_every_test_is_a_case_however_it_starts(self):
        found = notes(yoga(
            "TEST(YogaTest, one) {",
            "TEST_F(YogaTest, two) {",
            "TEST(OtherTest, three) {",
            "TEST(\n    YogaTest,\n    four) {",
            "TYPED_TEST(YogaTest, five) {",
            "TEST(YogaTest, six) {",
        ))
        self.assertEqual(sorted(found), ["five", "four", "one", "six", "three", "two"])
        self.assertEqual([name for name in found if found[name] is None], ["one", "six"])
        self.assertIn("TEST_F(YogaTest, two)", found["two"])

    def test_line_ends_of_windows_are_line_ends(self):
        text = ("TEST(YogaTest, one) {\n" + YOGA_BODY % "").replace("\n", "\r\n")
        self.assertEqual(notes(fetch.convert_yoga({"a.cpp": text.encode()})[0]), {"one": None})

    def test_a_test_with_no_end_does_not_take_the_next_with_it(self):
        text = "TEST(YogaTest, one) {\n  YGConfigRef config = YGConfigNew();\nTEST(YogaTest, two) {\n" + YOGA_BODY % ""
        self.assertEqual(notes(fetch.convert_yoga({"a.cpp": text.encode()})[0]), {"one": "a test with no end", "two": None})

    def test_an_unknown_setter_is_said(self):
        case = yoga("TEST(YogaTest, one) {", more="  YGNodeStyleSetGlow(root, 1);\n")[0]
        self.assertEqual(case["features"], ["unparsed"])
        self.assertIn("YGNodeStyleSetGlow", case["note"])

    def test_flex_is_not_beside_the_growth_it_stands_for(self):
        style = yoga("TEST(YogaTest, one) {", more="  YGNodeStyleSetFlex(root, 1);\n")[0]["root"]["style"]
        self.assertEqual(style["flex"], 1.0)
        self.assertNotIn("flexGrow", style)
        self.assertNotIn("flexShrink", style)
        style = yoga("TEST(YogaTest, one) {", more="  YGNodeStyleSetFlex(root, 1);\n  YGNodeStyleSetFlexGrow(root, 2);\n")[0]["root"]["style"]
        self.assertEqual(style["flexGrow"], 2.0)


    def test_a_tree_that_is_changed_after_its_layout_is_refused(self):
        again = (
            "  YGNodeCalculateLayout(root, YGUndefined, YGUndefined, YGDirectionRTL);\n"
            "%s  ASSERT_FLOAT_EQ(0, YGNodeLayoutGetLeft(root));\n"
        )
        for line, refused in (("", False), ("  YGNodeStyleSetWidth(root, 50);\n", True), ("  YGNodeRef other = YGNodeNewWithConfig(config);\n", True)):
            with self.subTest(line):
                case = yoga("TEST(YogaTest, one) {", more=again % line)[0]
                self.assertEqual("changed after a layout" in case.get("note", ""), refused, case.get("note"))


def taffy(markup, viewport="", expected='<node x="0" y="0" width="1" height="1"/>', path="tests/xml/grid/a.xml"):
    text = '<test name="t"><viewport %s/><input>%s</input><expectations>%s</expectations></test>' % (viewport, markup, expected)
    return fetch.convert_taffy({path: text.encode()})[0][0]


def nested(depth):
    return '<node x="0" y="0" width="1" height="1">' * depth + "</node>" * depth


class Taffy(unittest.TestCase):
    def test_a_direction_is_written_where_it_is_not_the_parents(self):
        case = taffy('<div direction="ltr"><div direction="rtl"><div direction="ltr"><div direction="ltr"/></div></div></div>', expected=nested(4))
        said = []
        node = case["root"]
        while node is not None:
            said.append(node["style"].get("direction"))
            node = node.get("children", [None])[0]
        self.assertEqual(said, [None, "rtl", "ltr", None])

    def test_a_writing_mode_of_a_box_with_no_text_is_refused(self):
        self.assertIn("writing-mode", taffy('<div writing-mode="vertical-lr"/>')["note"])
        self.assertIn("writing-mode", taffy('<div writing-mode="vertical-lr"><div/></div>', expected=nested(2))["note"])
        self.assertIn("writing-mode", taffy('<div writing-mode="sideways-lr">HH</div>')["note"])
        self.assertEqual(taffy('<div writing-mode="vertical-lr">HH</div>')["root"]["measure"]["writingMode"], "vertical")
        self.assertNotIn("note", taffy('<div writing-mode="horizontal-tb"/>'))

    def test_a_min_content_viewport_is_refused(self):
        self.assertIn("viewport", taffy("<div/>", viewport='width="min-content"')["note"])
        self.assertIsNone(taffy("<div/>", viewport='width="max-content"')["viewport"]["width"])

    def test_what_nothing_reads_is_refused(self):
        self.assertIn("heigth", taffy("<div/>", viewport='heigth="100px"')["note"])
        node = '<node x="0" y="0" width="1" height="1" %s>%s</node>'
        self.assertIn("depth", taffy("<div/>", expected=node % ('depth="1"', ""))["note"])
        self.assertIn("text in <node>", taffy("<div/>", expected=node % ("", "a"))["note"])
        every = " ".join('%s="1"' % name for name in sorted(fetch.TAFFY_EXPECTED_IGNORED))
        self.assertNotIn("note", taffy("<div/>", expected=node % (every, "")))
        self.assertIn("text in <input>", taffy("a<div/>")["note"])
        self.assertIn("starts no entity", taffy("<div>a &nope b</div>")["note"])
        self.assertIn("starts no entity", taffy("<div>a & b</div>")["note"])
        text = '<test name="t" %s><viewport/><input><div/></input>%s<expectations><node x="0" y="0" width="1" height="1"/></expectations></test>'
        for attribute, more, why in (('use-rounding="true"', "", None), ('speed="1"', "", "speed"), ("", "<notes/>", "<notes>"), ("", "a", "text in <test>")):
            case = fetch.convert_taffy({"tests/xml/grid/a.xml": (text % (attribute, more)).encode()})[0][0]
            self.assertEqual(case.get("note") is None, why is None, case.get("note"))
            self.assertIn(why or "", case.get("note", ""))

    def test_normal_stays_normal(self):
        style = taffy('<div align-self="normal" justify-self="normal" justify-items="normal"/>')["root"]["style"]
        self.assertEqual([style["alignSelf"], style["justifySelf"], style["justifyItems"]], ["normal"] * 3)

    def test_a_number_that_is_none_is_refused(self):
        self.assertEqual(taffy('<div width="nanpx"/>')["features"], ["unparsed"])


def page(markup, style="", head=""):
    text = "<!DOCTYPE html><style>%s</style>%s%s" % (style, head, markup)
    return fetch.convert_wpt({"css/a.html": text.encode()})[0][0]


BOX = '<div data-expected-width="10"></div>'


class Pages(unittest.TestCase):
    def refused(self, case, why):
        self.assertEqual(case["features"], ["unparsed"], case)
        self.assertIn(why, case["note"])

    def first(self, *arguments, **named):
        case = page(*arguments, **named)
        self.assertNotIn("note", case, case.get("note"))
        return case["root"]["children"][0]

    def test_a_page_it_knows_is_read(self):
        self.first(BOX)
        self.first('<body onload="checkLayout(\'.a\')"><div title="x" class="a" data-expected-width="10"></div>')

    def test_an_attribute_it_does_not_know_refuses_the_page(self):
        self.refused(page('<div dir="rtl" data-expected-width="10"></div>'), "'dir' of a <div>")
        self.refused(page('<body dir="rtl">' + BOX), "'dir' of a <body>")
        self.refused(page('<html dir="rtl"><body>' + BOX), "'dir' of a <html>")
        self.refused(page('<div hidden data-expected-width="10"></div>'), "'hidden'")
        self.refused(page('<body onload="grow()">' + BOX), "'onload'")

    def test_the_root_element_is_one(self):
        self.refused(page(BOX, "html { direction: rtl; font-size: 10px }"), "root element's 'direction'")
        self.refused(page(BOX, "html { font-size: 10px }"), "root element's 'font-size'")
        self.first(BOX, "html, body { margin: 0; padding: 0; background: green }")
        self.assertEqual(self.first(BOX, "html > body > div { width: 50px }")["style"]["width"], fetch.point(50))
        self.assertEqual(self.first(BOX, "body:nth-child(2) > div { width: 50px }")["style"]["width"], fetch.point(50))

    def test_the_direction_of_the_body_is_the_page_s(self):
        for written, direction in (("rtl", "rtl"), ("LTR", "ltr")):
            case = page(BOX, "body { direction: %s }" % written)
            self.assertEqual(case["direction"], direction, case.get("note"))
            self.assertNotIn("note", case)
        self.assertEqual(page(BOX)["direction"], "ltr")
        self.refused(page(BOX, "body { direction: inherit }"), "the body's 'direction'")

    def test_a_type_selector_ignores_case(self):
        self.assertEqual(self.first(BOX, "DIV { width: 50px }")["style"]["width"], fetch.point(50))

    def test_a_prefixed_property_is_not_passed_over(self):
        self.refused(page(BOX, "div { -webkit-writing-mode: vertical-rl }"), "-webkit-writing-mode")

    def test_a_body_margin_is_in_pixels(self):
        self.refused(page(BOX, "body { margin: 5% }"), "5%")
        self.refused(page(BOX, "body { margin-left: 5% }"), "5%")

    def test_a_normal_gap_puts_one_before_it_back(self):
        style = self.first(BOX, "div { gap: 10px; row-gap: normal }")["style"]
        self.assertEqual(style["gap"], {"column": fetch.point(10)})

    def test_a_script_may_only_check_the_layout(self):
        self.refused(page("<body>" + BOX + "<script>document.body.style.width = '5px'; checkLayout('.a');</script>"), "a script")
        self.refused(page(BOX, head='<script src="other.js"></script>'), "other.js")
        self.first(BOX + "<script>document.fonts.ready.then(() => checkLayout('.a'));</script>")

    def test_a_script_is_a_sibling(self):
        kids = page("<body><script></script>" + BOX + BOX, "div:nth-child(2) { width: 50px }")["root"]["children"]
        self.assertEqual(["width" in kid["style"] for kid in kids], [True, False])

    def test_a_percentage_line_height_is_inherited_as_its_length(self):
        text = '<div style="font: 20px/100% Ahem"><div style="font-size: 10px" data-expected-width="10">X</div></div>'
        self.refused(page(text), "line-height: 20px")
        self.first('<div style="font: 20px/100% Ahem" data-expected-width="10">X</div>')

    def test_a_border_width_is_any_length_and_not_a_color(self):
        self.assertEqual(self.first('<div style="border: 1rem solid" data-expected-width="10"></div>')["style"]["border"]["left"], fetch.point(16))
        self.assertEqual(self.first('<div style="border: solid rgb(1, 2, 3) 2px" data-expected-width="10"></div>')["style"]["border"]["left"], fetch.point(2))
        self.refused(page('<div style="border: 1em solid" data-expected-width="10"></div>'), "border-width")
        self.refused(page('<div style="border: calc(1px + 1px) solid" data-expected-width="10"></div>'), "border")

    def checked(self, markup):
        """What is expected of the first box in the first."""
        case = page('<div style="width: 90px; padding: 5px; border: 1px solid">%s</div>' % markup)
        self.assertNotIn("note", case, case.get("note"))
        return case["expected"]["children"][0]["children"][0]

    def test_an_auto_right_margin_is_the_boxs_right_edge(self):
        # From the parent's right border edge: 1 of border, 5 of padding.
        self.assertEqual(
            self.checked('<div style="margin: auto" data-expected-margin-left="15" data-expected-margin-right="35"></div>'),
            {"left": 21.0, "right": 41.0},
        )
        self.assertEqual(self.checked('<div style="margin-right: auto" data-expected-margin-right="7"></div>'), {"right": 13.0})

    def test_a_right_margin_that_is_given_back_is_said_to_be_left_out(self):
        expected = self.checked('<div style="margin-left: auto" data-expected-width="10" data-expected-margin-right="0"></div>')
        self.assertEqual(expected, {"width": 10.0, "notCompared": ["data-expected-margin-right"]})
        self.assertEqual(fetch.assertions_left_out({"children": [expected, {"children": [expected]}]}), 2)
        self.refused(page('<div data-expected-margin-right="0"></div>'), "no box in it carries an expectation")

    def test_a_right_margin_out_of_flow_is_refused(self):
        self.refused(page('<div style="float: left; margin-right: auto" data-expected-margin-right="0"></div>'), "not in flow")

    def test_prose_above_what_is_checked_is_left_out(self):
        self.assertEqual(len(page("<p>There is a square below.</p>" + BOX)["root"]["children"]), 1)
        self.assertEqual(self.first("<p>One.</p>" + BOX, "div:nth-child(2) { width: 50px }")["style"]["width"], fetch.point(50))
        for refused in (
            BOX + "<p>below</p>",
            "<p>One <b>word</b></p>" + BOX,
            '<p class="a">One.</p>' + BOX,
            '<p>One.</p><div data-offset-y="10"></div>',
            "<div><p>One.</p></div>" + BOX,
        ):
            self.refused(page(refused), "a <")
        self.refused(page("<p>One.</p>" + BOX, "p { float: left }"), "a <p> element")

    def test_what_a_browser_reads_otherwise_is_refused_or_read_so(self):
        box = '<div data-expected-width="5"></div>'
        outer = '<div style="border: 5px solid"><div style="border: %s" data-expected-width="5"></div></div>'
        for border in ("inherit", "5px solid foo"):
            self.refused(page(outer % border), "border: " + border)
        self.assertNotIn("note", page(outer % "5px solid RebeccaPurple"))
        # A '/' that closes nothing, and text and a box before the body.
        nested = page('<div style="width:50px"/>' + box + "</div>")
        self.assertEqual([len(one.get("children", [])) for one in (nested["root"], nested["root"]["children"][0])], [1, 1])
        for before, why in (("Hello", "text in the body"), ('<div style="height:9px"></div>', None)):
            source = "<!DOCTYPE html><title>a b</title>%s<body>%s</body>" % (before, box)
            case = fetch.convert_wpt({"css/a.html": source.encode()})[0][0]
            self.assertEqual(case.get("note"), why)
            self.assertEqual(len(case["root"].get("children", [])), 0 if why else 2)

    def test_a_grid_template_of_one_value_is_none(self):
        box = '<div style="display: grid; grid-template-columns: 10px; grid-template: %s" data-expected-width="5"></div>'
        self.assertNotIn("gridTemplateColumns", self.first(box % "none")["style"])
        self.refused(page(box % "20px"), "grid-template: 20px")

    def test_two_assertions_of_one_edge_agree(self):
        box = '<div style="position: relative"><div style="width: 5px" data-offset-x="%d" data-expected-margin-left="3"></div></div>'
        self.assertNotIn("note", page(box % 3))
        self.refused(page(box % 99), "left edge")

    def test_a_table_is_read(self):
        case = page('<div style="display: table; max-width: 50%" data-expected-width="50"></div>')
        self.assertEqual((case["root"]["children"][0]["style"]["display"], "table" in case["features"]), ("table", True))

    def test_an_error_of_any_kind_is_one_cases(self):
        files = {"css/%s.html" % name: text.encode() for name, text in {
            "ratio": '<div style="aspect-ratio: 1 / 0" data-expected-width="10"></div>',
            "nan": '<div style="width: nanpx" data-expected-width="10"></div>',
            "deep": "<div>" * 1200 + BOX,
            "sound": BOX,
        }.items()}
        found = notes(fetch.convert_wpt(files)[0])
        self.assertEqual([name for name in sorted(found) if found[name] is None], ["css__sound"])
        self.assertEqual(len(found), 4)


class Suites(unittest.TestCase):
    def archive(self, text):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            member = tarfile.TarInfo("yoga/tests/generated/a.cpp")
            member.size = len(text)
            archive.addfile(member, io.BytesIO(text))
        return data.getvalue()

    def run_yoga(self, text, cached=None, answer=AssertionError("no network"), arguments=(), **counts):
        """The exit status, what was said and how many cases were written, of
        a run over one made-up file, which is the pinned one. `cached` is what
        is in the cache in its place, `answer` what a download gives."""
        with tempfile.TemporaryDirectory() as place:
            out = os.path.join(place, "out")
            os.makedirs(os.path.join(out, "cache"))
            path = os.path.join(out, "cache", "yoga-%s.tar.gz" % fetch.YOGA_REVISION)
            with open(path, "wb") as file:
                file.write(self.archive(text) if cached is None else cached)
            said = io.StringIO()
            pinned = fetch.files_digest({"tests/generated/a.cpp": text})
            with mock.patch.dict(fetch.SUITES["yoga"], {"sha256": pinned, **counts}), \
                    mock.patch.object(fetch.download, "read", side_effect=[answer]), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(said):
                try:
                    status = fetch.main(["--suite", "yoga", "--out", out, *arguments])
                except SystemExit as end:
                    self.assertFalse(os.path.exists(os.path.join(out, "yoga")))
                    return end.code, said.getvalue(), os.path.exists(path)
            with open(path, "rb") as file:
                self.assertEqual(fetch.files_digest(fetch.read_members(file.read(), lambda _: True)), pinned)
            with open(os.path.join(out, "yoga", "index.json"), encoding="utf-8") as handle:
                return status, said.getvalue(), json.load(handle)["caseCount"]

    def test_the_help_and_the_readme_name_every_suite_and_what_is_expected(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said), mock.patch("sys.argv", ["fetch.py", "--help"]), self.assertRaises(SystemExit):
            fetch.main()
        described = said.getvalue().split("options:")[0].split("optional arguments:")[0]
        described = described[described.index("Fetch"):]
        with open(os.path.join(HERE, "..", "conformance", "layout", "README.md"), encoding="utf-8") as file:
            readme = file.read()
        for suite in fetch.SUITES:
            self.assertRegex(described, r"\b%s\b" % suite)
            self.assertIn("| `%s` |" % suite, readme)
        # What `wpt_node` writes into `expected`: by name, or by a side.
        contract = readme[readme.index("- **`expected`**"):readme.index("### A node")]
        written = set(re.findall(r'expected(?:\.setdefault\(|\[)"(\w+)"[\],]', inspect.getsource(fetch.wpt_node))) - {"offset", "children"}
        self.assertLessEqual({"width", "height", "notCompared"}, written)
        for key in written | {"left", "top", "right", "offsetLeft", "offsetTop"}:
            self.assertIn("`%s`" % key, contract)

    def test_a_damaged_archive_in_the_cache_is_downloaded_again(self):
        text = ("TEST(YogaTest, one) {\n" + YOGA_BODY % "").encode()
        whole = self.archive(text)
        for bad, why in ((whole[:200], "a damaged archive"), (b"nothing", "a damaged archive"), (self.archive(b"another"), "SHA-256")):
            status, said, written = self.run_yoga(text, cached=bad, answer=whole, cases=1, unparsed=0)
            self.assertEqual((status, written), (0, 1))
            self.assertIn("yoga-%s.tar.gz: the cached copy is not what is pinned" % fetch.YOGA_REVISION, said)
            self.assertIn(why, said)
            self.assertEqual(self.run_yoga(text, cached=bad, answer=whole, arguments=["--no-cache"], cases=1, unparsed=0), (0, "", 1))

    def test_a_download_that_is_not_the_pinned_one_ends_the_run(self):
        ended, _, kept = self.run_yoga(b"one", cached=b"nothing", answer=self.archive(b"another"))
        self.assertIn("codeload.github.com/facebook/yoga", ended)
        self.assertIn("what was downloaded is not what is pinned: SHA-256", ended)
        self.assertFalse(kept)

    def test_a_page_that_is_not_the_pinned_one_is_named(self):
        path = "css/css-ruby/br-clear-all-000.html"
        with tempfile.TemporaryDirectory() as place, mock.patch.dict(fetch.WPT_FILES, {path: "0" * 64}, clear=True), \
                mock.patch.object(fetch.download, "read", return_value=b"<p>"), self.assertRaises(SystemExit) as end:
            fetch.main(["--suite", "wpt", "--out", place])
        self.assertIn(path + ": what was downloaded is not what is pinned", str(end.exception))

    def test_other_counts_than_the_revisions_are_an_error(self):
        text = ("TEST(YogaTest, one) {\n" + YOGA_BODY % "").encode()
        self.assertEqual(self.run_yoga(text, cases=1, unparsed=0), (0, "", 1))
        status, said, written = self.run_yoga(text)
        self.assertEqual((status, written), (1, 1))
        self.assertIn("1 cases, where the pinned revision has 1086", said)
        status, said, _ = self.run_yoga(text.replace(b"TEST(", b"TEST_F("), cases=1, unparsed=0)
        self.assertEqual(status, 1)
        self.assertIn("1 unparsed cases, where the pinned revision has 0", said)

    def test_a_name_of_two_cases_is_an_error(self):
        files = {}
        for path in ("tests/xml/grid/a/x.xml", "tests/xml/grid/b/x.xml", "tests/xml/block/x.xml"):
            files[path] = b'<test name="x"><viewport/><input><div/></input><expectations><node x="0" y="0" width="1" height="1"/></expectations></test>'
        cases, _ = fetch.convert_taffy(files)
        problems = fetch.suite_problems({"cases": 3, "unparsed": 0}, cases)
        self.assertEqual(problems, ["2 cases named x#grid: tests/xml/grid/a/x.xml, tests/xml/grid/b/x.xml"])

    def test_a_run_that_is_stopped_leaves_no_index(self):
        spec = {"source": "s", "revision": "r"}
        cases = [{"name": "case%d" % k, "features": []} for k in range(4)]
        with tempfile.TemporaryDirectory() as place:
            index = fetch.write_split("yoga", spec, cases, place)[0]
            self.assertTrue(os.path.isfile(index))
            written, write_json = [], fetch.write_json

            def stopped(path, document):
                written.append(path)
                if len(written) == 3:
                    raise KeyboardInterrupt
                write_json(path, document)

            with mock.patch.object(fetch, "write_json", stopped), self.assertRaises(KeyboardInterrupt):
                fetch.write_split("yoga", spec, cases, place)
            self.assertFalse(os.path.exists(index))

    def test_what_is_written_is_json(self):
        with tempfile.TemporaryDirectory() as place, self.assertRaises(ValueError):
            fetch.write_json(os.path.join(place, "a.json"), {"width": float("nan")})


if __name__ == "__main__":
    unittest.main()
