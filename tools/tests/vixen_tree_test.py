"""tools/conformance/styling/VixenTree.cs: the elements it makes for a sheet's
selectors. Built alone, without Vixen."""

import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

SOURCE = pathlib.Path(__file__).resolve().parents[1] / "conformance" / "styling" / "VixenTree.cs"
PROJECT = f"""<Project Sdk="Microsoft.NET.Sdk">
    <PropertyGroup>
        <OutputType>Exe</OutputType>
        <TargetFramework>net11.0</TargetFramework>
        <ImplicitUsings>enable</ImplicitUsings>
        <Nullable>enable</Nullable>
    </PropertyGroup>
    <ItemGroup><Compile Include="{SOURCE}" /></ItemGroup>
</Project>
"""
MAIN = """
var tree = new TreeBuilder();
var unread = new List<string>();
foreach (var selector in Sheet.Selectors(File.ReadAllText(args[0]), unread)) {
    tree.Add(selector);
}
File.WriteAllLines(args[1], tree.Nodes.Select((node, index) => node.Line(index)));
File.WriteAllLines(args[2], unread);
"""
SHEET = """
segment { a: b }
segment:first-child { a: b }
shell > slot:nth-child(2) { a: b }
row:nth-child(even) { a: b }
.a ~ .b:nth-child(4):last-child { a: b }
c:not(:first-child) { a: b }
e:nth-last-child(-n + 2) { a: b }
.\\31 0 { a: b }
[title="a) b"] .z { a: b }
:is(.m .n, .o) { a: b }
.p { &:hover { a: b } color: red }
.ha:has(.hb:hover) { a: b }
.na:not(:has(.nb)) { a: b }
.wa:where(:not(:first-child)) { a: b }
.wb:where(:has(> .wc)) { a: b }
.ia:is(:nth-child(3)) { a: b }
[data-a="a\\"b"] { a: b }
[data-b="a|=b"] { a: b }
[data-c="a"i] { a: b }
[data-d |= a\\31 s] { a: b }
[data-e] { a: b }
[svg|f = 'g' s] { a: b }
@scope (.card) { .title { a: b } }
@keyframes k { from { a: b } }
"""


def has_sdk():
    if shutil.which("dotnet") is None:
        return False
    listed = subprocess.run(["dotnet", "--list-sdks"], capture_output=True, text=True).stdout
    return any(int(major) >= 11 for major in re.findall(r"(?m)^(\d+)\.", listed))


@unittest.skipUnless(has_sdk(), "the .NET 11 SDK is not installed")
class Tree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as name:
            folder = pathlib.Path(name)
            (folder / "tree.csproj").write_text(PROJECT, encoding="utf-8")
            (folder / "main.cs").write_text(MAIN, encoding="utf-8")
            (folder / "sheet.css").write_text(SHEET, encoding="utf-8")
            environment = {**os.environ, "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"}
            done = subprocess.run(
                ["dotnet", "run", "--project", str(folder / "tree.csproj"), "--", "sheet.css", "tree", "unread"],
                cwd=folder, env=environment, capture_output=True, text=True,
            )
            if done.returncode != 0:
                raise AssertionError(done.stdout + done.stderr)
            rows = [line.split("\t") for line in (folder / "tree").read_text(encoding="utf-8").splitlines()]
            cls.unread = (folder / "unread").read_text(encoding="utf-8").splitlines()
        cls.elements = [{"tag": row[2], "classes": row[4], "attributes": row[5], "parent": int(row[1]), "state": int(row[6])} for row in rows]
        for index, element in enumerate(cls.elements):
            siblings = [at for at, other in enumerate(cls.elements) if other["parent"] == element["parent"]]
            element["place"], element["of"] = siblings.index(index) + 1, len(siblings)

    def places(self, **wanted):
        return [(one["place"], one["of"]) for one in self.elements if all(one[key] == value for key, value in wanted.items())]

    def test_a_structural_pseudo_class_has_the_siblings_it_needs(self):
        self.assertIn((1, 1), self.places(tag="segment"))
        slots = [one for one in self.elements if one["tag"] == "slot"]
        self.assertEqual([(one["place"], self.elements[one["parent"]]["tag"]) for one in slots], [(2, "shell")])
        self.assertEqual(self.places(tag="row"), [(2, 2)])
        self.assertEqual(self.places(classes="b"), [(4, 4)])
        self.assertEqual(self.places(tag="c"), [(2, 2)])
        self.assertEqual(self.places(tag="e"), [(1, 1)])
        self.assertEqual(self.places(classes="ia"), [(3, 3)])

    def test_an_escape_a_string_and_a_list_are_read_whole(self):
        self.assertEqual(len(self.places(classes="10")), 1)
        self.assertEqual(len(self.places(attributes="title=a) b")), 1)
        self.assertEqual(len(self.places(classes="z")), 1)
        self.assertEqual(len(self.places(classes="o")), 1)

    def test_a_state_inside_has_is_built_both_ways(self):
        self.assertEqual([one["state"] for one in self.elements if one["classes"] == "hb"], [1, 0])

    def test_a_function_is_looked_for_where_it_is_of_the_element(self):
        self.assertEqual(self.places(classes="nb"), [])
        at = next(index for index, one in enumerate(self.elements) if one["classes"] == "na")
        self.assertNotIn(at, [one["parent"] for one in self.elements])
        self.assertEqual(self.places(classes="wa"), [(2, 2)])
        self.assertEqual([self.elements[one["parent"]]["classes"] for one in self.elements if one["classes"] == "wc"], ["wb"])

    def test_the_value_of_an_attribute_selector_is_read(self):
        found = [one["attributes"] for one in self.elements if one["attributes"].startswith(("data-", "svg"))]
        self.assertEqual(found, ['data-a=a"b', "data-b=a|=b", "data-c=a", "data-d=a1s", "data-e=", "svg|f=g"])

    def test_a_rule_that_is_not_read_is_given(self):
        self.assertEqual(self.unread, [".p { &:hover", "@scope (.card) { .title"])


if __name__ == "__main__":
    unittest.main()
