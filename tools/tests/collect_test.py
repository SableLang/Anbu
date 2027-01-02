"""The collect.sh scripts of tools/conformance, run over small git
repositories. The two that build a program of Vixen's are given a `dotnet`
that writes what the program would."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree
from unittest import mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import made_up_vixen  # noqa: E402

CONFORMANCE = pathlib.Path(__file__).resolve().parents[1] / "conformance"

# Called as 'dotnet build …' and as 'dotnet <program> <arguments>'.
DOTNET = """\
#!/bin/sh
case $1 in
    --list-sdks) echo "11.0.100 [/made/up]" ;;
    build)
        [ -z "${DOTNET_KEEPS:-}" ] || cp "$2" "$DOTNET_KEEPS"
        exit "${DOTNET_FAILS:-0}" ;;
    *VixenCascade.dll)
        out=$3
        shift 3
        printf '%s\\n' "$@" > "$out/INDEX"
        echo "$# cases" ;;
    *VixenUtilities.dll)
        cp "$3" "$5/CANDIDATES"
        cp "$4" "$5/SURFACE"
        printf 'flex\\trule\\t\\n' > "$5/RULES" ;;
esac
"""

TREE = {
    "markup": {"a/One.vxml": "@component One\n<p/>\n@code {\n@using no\n}\n"},
    "styling": {
        "Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt": "# pairs\na\tb\tc\n",
        "Core/Vixen.Ui/Vixen.Ui.csproj": "<Project/>",
        "a/one.vcss": "p { }\n",
        **made_up_vixen.SHEETS,
    },
    "utilities": {
        "Editor/Vixen.Editor.Ui/Theming/vixen.ui.vcss": "@theme { }\n",
        "Core/Vixen.Ui.Styling.Utilities/Vixen.Ui.Styling.Utilities.csproj": "<Project/>",
        "Editor/Vixen.Editor.Ui/One.cs": "// one\n",
        "Editor/Vixen.Editor.Ui/obj/Made.cs": "// made\n",
        "Editor/My Part/My Part.csproj": "Vixen.Editor.Ui.Styling.targets",
        "Editor/My Part/Two.vxml": "<p/>\n",
        "Editor/All.targets": '<VixenStyleSafelist Include="flex; grid;"/>\n',
    },
}

# What each collects a file of the tree as, and one it can be given more of.
KINDS = {
    "markup": ("documents", ".vxml", ".axml"),
    "styling": ("sheets", ".vcss", ".acss"),
    "utilities": ("sources", ".vcss", ".vcss"),
}


@unittest.skipIf(sys.platform == "win32", "shell scripts, run on a developer's machine")
class CollectTest(unittest.TestCase):
    def setUp(self):
        made = tempfile.TemporaryDirectory()
        self.addCleanup(made.cleanup)
        self.root = pathlib.Path(made.name).resolve()
        (self.root / "bin").mkdir()
        dotnet = self.root / "bin" / "dotnet"
        dotnet.write_text(DOTNET, encoding="utf-8")
        dotnet.chmod(0o755)
        # Its own, and nothing of the caller's: a hook of git's has a GIT_DIR,
        # which is the developer's repository (#4781).
        self.environment = made_up_vixen.environment(self.root, self.root / "bin")

    def git(self, folder, *arguments):
        subprocess.run(["git", "-C", str(folder), *arguments], env=self.environment, check=True, capture_output=True)

    def commit(self, folder, files):
        for name, text in files.items():
            file = folder / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text, encoding="utf-8")
        self.git(folder, "add", "-A")
        self.git(folder, "commit", "-q", "--allow-empty", "-m", "files")

    def checkout(self, kind, more=None):
        folder = self.root / f"vixen-{kind}"
        folder.mkdir()
        self.git(folder, "init", "-q")
        self.commit(folder, {**TREE[kind], **(more or {})})
        return folder

    def run_script(self, kind, *arguments, **settings):
        environment = {**self.environment, **settings}
        script = CONFORMANCE / kind / "collect.sh"
        return subprocess.run(
            ["sh", str(script), *map(str, arguments)],
            capture_output=True, text=True, encoding="utf-8", cwd=self.root, env=environment)

    def collect(self, kind, vixen, out, **settings):
        return self.run_script(kind, "--vixen", vixen, "--out", out, **settings)

    def collected(self, kind, vixen, out, **settings):
        """`collect`, which is to work: with what the script said where not."""
        done = self.collect(kind, vixen, out, **settings)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done

    def left(self):
        """The folders a run makes beside its output, and is to take away."""
        return [found.name for found in self.root.glob(".collect.*")]

    def test_collects_and_collects_again_over_its_own(self):
        for kind in TREE:
            with self.subTest(kind):
                vixen, out = self.checkout(kind), self.root / "data" / kind
                for _ in range(2):
                    done = self.collect(kind, vixen, out)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertTrue((out / "REVISION").is_file())
                    self.assertEqual([found.name for found in out.parent.glob(".collect.*")], [])

    def test_the_repository_of_a_hook_is_not_its_own(self):
        theirs = self.root / "theirs"
        theirs.mkdir()
        self.git(theirs, "init", "-q")
        with mock.patch.dict(os.environ, {"GIT_DIR": str(theirs / ".git"), "GIT_WORK_TREE": str(theirs)}):
            self.setUp()
            done = self.collect("markup", self.checkout("markup"), self.root / "out")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(list((theirs / ".git" / "refs" / "heads").iterdir()), [], "nothing was committed there")

    def test_what_is_collected(self):
        out = self.root / "out"
        self.collected("markup", self.checkout("markup"), out)
        self.assertEqual((out / "MANIFEST").read_text(encoding="utf-8"), "a/One.vxml\tdocuments/a%One.axml\n")
        self.assertEqual((out / "CENSUS").read_text(encoding="utf-8").splitlines()[1], "documents/a%One.axml\t1\t0\t0\t0\t0\t0")
        out = self.root / "sheets"
        self.collected("styling", self.checkout("styling"), out)
        self.assertIn("a%one=a%one.acss", (out / "INDEX").read_text(encoding="utf-8").splitlines())
        out = self.root / "classes"
        self.collected("utilities", self.checkout("utilities"), out)
        files = [line.split("\t")[0] for line in (out / "FILES").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(files, [
            "Editor/My Part/Two.vxml", "Editor/Vixen.Editor.Ui/One.cs", "Editor/Vixen.Editor.Ui/Theming/vixen.ui.vcss"])
        self.assertEqual((out / "SAFELIST").read_text(encoding="utf-8"), "flex\ngrid\n")

    def test_a_class_of_the_safelist_is_kept_whole(self):
        # A file of a name that a shell would take the second class for.
        (self.root / "a:p-4").write_text("", encoding="utf-8")
        out = self.root / "classes"
        targets = '<VixenStyleSafelist Include="grid-cols-[1fr,2fr];*:p-4"/>\n<VixenStyleSafelist Include="[&amp;&gt;*]:p-2"/>\n'
        self.collected("utilities", self.checkout("utilities", {"Editor/All.targets": targets}), out)
        for name in ("SAFELIST", "SURFACE"):
            self.assertEqual((out / name).read_text(encoding="utf-8"), "*:p-4\n[&>*]:p-2\ngrid-cols-[1fr,2fr]\n")

    def test_a_folder_it_did_not_make_is_refused(self):
        for kind in TREE:
            with self.subTest(kind):
                vixen, mine = self.checkout(kind), self.root / f"mine-{kind}"
                mine.mkdir()
                (mine / "notes.txt").write_text("precious", encoding="utf-8")
                done = self.collect(kind, vixen, mine)
                self.assertEqual(done.returncode, 1)
                self.assertIn("did not make", done.stderr)
                self.assertEqual([found.name for found in mine.iterdir()], ["notes.txt"])
                # Nor one that another script made.
                (mine / "REVISION").write_text("1", encoding="utf-8")
                self.assertEqual(self.collect(kind, vixen, mine).returncode, 1)
                self.assertTrue((mine / "notes.txt").is_file())

    def test_an_empty_folder_and_a_link_are_written_to(self):
        vixen = self.checkout("markup")
        (self.root / "empty").mkdir()
        (self.root / "link").symlink_to(self.root / "empty")
        self.assertEqual(self.collect("markup", vixen, self.root / "link").returncode, 0)
        self.assertTrue((self.root / "link").is_symlink())
        self.assertTrue((self.root / "empty" / "CENSUS").is_file())

    def test_a_file_in_the_folder_s_place_is_refused(self):
        (self.root / "file").write_text("precious", encoding="utf-8")
        done = self.collect("markup", self.checkout("markup"), self.root / "file")
        self.assertEqual(done.returncode, 1)
        self.assertEqual((self.root / "file").read_text(encoding="utf-8"), "precious")

    def test_a_run_that_fails_leaves_the_data_from_before(self):
        for kind in TREE:
            with self.subTest(kind):
                vixen, out = self.checkout(kind), self.root / f"out-{kind}"
                self.assertEqual(self.collect(kind, vixen, out).returncode, 0)
                before = sorted((found.name, found.stat().st_mtime_ns) for found in out.rglob("*"))
                if kind == "markup":
                    self.git(vixen, "rm", "-q", "-r", ".")
                    self.commit(vixen, {"other": ""})
                    done = self.collect(kind, vixen, out)
                    self.assertIn("tracks no .vxml files", done.stderr)
                else:
                    done = self.collect(kind, vixen, out, DOTNET_FAILS="1")
                self.assertNotEqual(done.returncode, 0)
                self.assertEqual(sorted((found.name, found.stat().st_mtime_ns) for found in out.rglob("*")), before)
                self.assertEqual(self.left(), [])

    def test_names_with_a_space_and_outside_ascii(self):
        for kind in TREE:
            with self.subTest(kind):
                folder, written, read = KINDS[kind]
                under = "Editor/Vixen.Editor.Ui" if kind == "utilities" else "d"
                vixen = self.checkout(kind, {f"{under}/with space{written}": "", f"{under}/Größe{written}": ""})
                out = self.root / f"out-{kind}"
                done = self.collect(kind, vixen, out)
                self.assertEqual(done.returncode, 0, done.stderr)
                found = [file.name for file in (out / folder).iterdir()]
                flat = under.replace("/", "%")
                self.assertIn(f"{flat}%with space{read}", found)
                self.assertIn(f"{flat}%Größe{read}", found)

    def test_the_project_of_a_checkout_with_an_ampersand_is_xml(self):
        for kind, reference in (("styling", "Vixen.Ui.csproj"), ("utilities", "Vixen.Ui.Styling.Utilities.csproj")):
            with self.subTest(kind):
                vixen = self.checkout(kind).rename(self.root / f"R&D <{kind}> 5%")
                kept = self.root / f"{kind}.csproj"
                self.collected(kind, vixen, self.root / f"out-{kind}", DOTNET_KEEPS=str(kept))
                project = xml.etree.ElementTree.parse(kept)
                found = [one.get("Include") for one in project.iter("ProjectReference")]
                self.assertEqual(len(found), 1)
                self.assertTrue(found[0].startswith(str(vixen).replace("%", "%25") + "/") and found[0].endswith("/" + reference), found)
                self.assertTrue(all(pathlib.Path(one.get("Include")).is_file() for one in project.iter("Compile")))

    def test_a_sheet_a_stack_is_made_of_is_looked_for_first(self):
        vixen, kept = self.checkout("styling"), self.root / "built.csproj"
        for sheet in made_up_vixen.SHEETS:
            with self.subTest(sheet):
                self.git(vixen, "rm", "-q", sheet)
                self.git(vixen, "commit", "-q", "-m", "without")
                done = self.collect("styling", vixen, self.root / "out", DOTNET_KEEPS=str(kept))
                self.assertEqual(done.returncode, 1)
                self.assertIn(f"{sheet} is missing, so", done.stderr)
                self.assertFalse(kept.exists() or (self.root / "out").exists())
                self.commit(vixen, {sheet: made_up_vixen.SHEETS[sheet]})

    def test_a_name_no_list_can_hold_is_refused(self):
        done = self.collect("markup", self.checkout("markup", {"d/a\tb.vxml": ""}), self.root / "out")
        self.assertEqual(done.returncode, 1)
        self.assertIn("cannot be put in a list", done.stderr)

    def test_a_worktree_is_a_checkout_and_a_folder_in_one_is_not(self):
        for kind in TREE:
            with self.subTest(kind):
                vixen, tree = self.checkout(kind), self.root / f"tree-{kind}"
                self.git(vixen, "worktree", "add", "-q", str(tree))
                done = self.collect(kind, tree, self.root / f"out-{kind}")
                self.assertEqual(done.returncode, 0, done.stderr)
                inside = next(found for found in vixen.iterdir() if found.is_dir() and found.name != ".git")
                for other in (inside, self.root / "bin", self.root / "none"):
                    self.assertIn("no Vixen checkout", self.collect(kind, other, self.root / "other").stderr)

    def test_what_is_collected_is_what_the_revision_holds(self):
        vixen, out = self.checkout("markup"), self.root / "out"
        (vixen / "a" / "One.vxml").write_text("edited", encoding="utf-8")
        self.collected("markup", vixen, out)
        self.assertEqual((out / "documents" / "a%One.axml").read_text(encoding="utf-8"), TREE["markup"]["a/One.vxml"])
        # A program built from the checkout is built from the edited files.
        vixen = self.checkout("styling")
        (vixen / "a" / "one.vcss").write_text("edited", encoding="utf-8")
        self.collected("styling", vixen, self.root / "sheets")
        self.assertEqual((self.root / "sheets" / "sheets" / "a%one.acss").read_text(encoding="utf-8"), "p { }\n")
        self.assertIn("changes that are not committed", (self.root / "sheets" / "REVISION").read_text(encoding="utf-8"))
        # And from one that is not added, but for what git ignores.
        self.git(vixen, "checkout", "-q", ".")
        (vixen / ".git" / "info" / "exclude").write_text("obj/\n", encoding="utf-8")
        for name, noted in [("a/obj/Made.cs", False), ("a/New.cs", True)]:
            (vixen / name).parent.mkdir(exist_ok=True)
            (vixen / name).write_text("", encoding="utf-8")
            self.assertEqual(self.collect("styling", vixen, self.root / "sheets").returncode, 0)
            self.assertEqual("changes that are not committed" in (self.root / "sheets" / "REVISION").read_text(encoding="utf-8"), noted, name)

    def test_the_help_is_the_comment_and_no_code(self):
        for kind in TREE:
            with self.subTest(kind):
                lines = self.run_script(kind, "--help").stdout.splitlines()
                self.assertTrue(lines[0].startswith("Collects"))
                self.assertIn("--vixen DIR", lines[-1])

    def test_an_option_it_does_not_have_and_one_with_no_value(self):
        for arguments in (["--nope"], ["--out"], ["--vixen", ""]):
            self.assertEqual(self.run_script("markup", *arguments).returncode, 2)


# What each of the two that build Vixen writes.
WRITTEN = {
    "styling": ["CombinatorPairs.txt", "INDEX", "MANIFEST", "REVISION", "UNMATCHED", "sheets"],
    "utilities": ["CANDIDATES", "FILES", "REVISION", "RULES", "SAFELIST", "SURFACE", "THEME.acss", "sources"],
}


@unittest.skipIf(os.name == "nt", "the scripts are shell scripts, run on Linux and macOS")
@unittest.skipIf(shutil.which("git") is None, "git is not installed")
class BuildingScriptsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve()
        self.vixen, self.environment = made_up_vixen.make(self.root)
        self.out = self.root / "data" / "out"

    def collect(self, area, vixen="vixen", **environment):
        """Runs a script from the folder above the checkout."""
        return subprocess.run(
            ["sh", str(CONFORMANCE / area / "collect.sh"), "--vixen", str(vixen), "--out", "data/out"],
            cwd=self.root, env={**self.environment, **environment}, capture_output=True, text=True, encoding="utf-8",
        )

    def test_a_relative_checkout_is_collected(self):
        for area, names in WRITTEN.items():
            with self.subTest(area):
                shutil.rmtree(self.out, ignore_errors=True)
                done = self.collect(area)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(sorted(path.name for path in self.out.iterdir()), names)
                self.assertEqual(list(self.out.parent.iterdir()), [self.out])

    def test_folders_of_the_same_name_in_the_cdpath_are_not_taken(self):
        other = self.root / "other"
        for name in ("vixen", "data/out", "data"):
            (other / name).mkdir(parents=True, exist_ok=True)
        self.out.mkdir(parents=True)
        for path in (".", str(other)):
            for area, names in WRITTEN.items():
                with self.subTest(area, path=path):
                    shutil.rmtree(self.out)
                    self.out.mkdir()
                    done = self.collect(area, CDPATH=path)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(sorted(path.name for path in self.out.iterdir()), names)

    def test_a_run_that_fails_leaves_what_was_there(self):
        # What a script takes for a folder of its own, of either script.
        old = ["CANDIDATES", "CombinatorPairs.txt", "REVISION"]
        self.out.mkdir(parents=True)
        for name in old:
            (self.out / name).write_text("old\n")
        # A PATH of the tools the scripts need and no `dotnet`.
        bare = self.root / "bare"
        bare.mkdir()
        for tool in ("sh", "git", "dirname", "basename", "grep", "sed"):
            (bare / tool).symlink_to(shutil.which(tool))
        for environment, said in (
            ({"PATH": str(bare)}, "dotnet is not installed"),
            ({"MADE_UP_SDK": "10.0.100"}, "no .NET 11 SDK"),
            ({"MADE_UP_FAILURE": "1"}, ""),
        ):
            for area in WRITTEN:
                with self.subTest(area, **environment):
                    done = self.collect(area, **environment)
                    self.assertNotEqual(done.returncode, 0)
                    self.assertIn(said, done.stderr)
                    self.assertEqual({path.name: path.read_text() for path in self.out.iterdir()}, dict.fromkeys(old, "old\n"))
                    self.assertEqual(list(self.out.parent.iterdir()), [self.out])

    def test_the_help_names_what_is_written(self):
        done = subprocess.run(["sh", str(CONFORMANCE / "utilities" / "collect.sh"), "--help"], capture_output=True, text=True, encoding="utf-8")
        for name in WRITTEN["utilities"]:
            self.assertRegex(done.stdout, rf"(?m)^  {name}\b")


if __name__ == "__main__":
    unittest.main()
