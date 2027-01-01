#!/usr/bin/env python3
"""Fails when a type declared in another type's file is used from elsewhere,
or a public type has no test file or no example.

    python3 -I tools/check-type-files.py [ROOT]

AGENTS.md has three rules of a type's files, and this checks each.

**One public type per file, named after it.** A private type that
serves only the type of its file may stay in that file; the moment it is
used elsewhere it gets its own file. Checked is the second half: for every
top-level type in src/ that is not the one its file is named after, it looks
for the type's name in every other .sb file that can name it, comments and
strings left out (but not what a string interpolates), and lists each file
that does, with the line.

Which files can name it: none for a private type; for one that is not
public or package, those of its module and the tests, benches and fuzzers
that import it; for any other, every file that imports its module too. A
name after a '.', as an enum's case has, is no use, but for one after its
module's own name.

What it cannot see is a use that never names the type: another file passing
`.Class` where a function of the type's file takes the enum, or matching on
a property whose type it is. Those are found by reading, as #332 found
`StyleChangeKind`'s; the check keeps the named ones from coming back.

**One test file per type.** A public struct, class, actor, enum or union has a
`<Type>Tests.sb` with a test in it, in the folder of tests/ that mirrors the
type's of src/. A protocol is tested through the types that conform to it.

**An example on each type.** The doc comment of every public type, a
protocol's too, has a ```sable block.

Exit status 1 when anything breaks a rule, 0 when nothing does, 2 for a ROOT
with no src/ to check.
"""

import argparse
import pathlib
import re
import sys

sys.path.append(str(pathlib.Path(__file__).resolve().parent))

from sable_source import code_of

# At the start of a line, after what may be written before it on that line.
DECLARATION = re.compile(
    r"^(?:@[\w.]+(?:\((?:[^()\n]|\([^()\n]*\))*\))?[ \t]+)*"
    r"(?P<modifiers>(?:[a-z]+ )*)(?P<kind>struct|class|enum|protocol|alias|union|actor) (?P<name>[A-Z]\w*)",
    re.M,
)
MODULE = re.compile(r"^module ([\w.]+)", re.M)
# A module, and its other name or the list of what is taken from it.
IMPORT = re.compile(r"^(?:public )?import (\w+(?:\.\w+)*)(?:\s+as\s+(\w+)|\.\{([^}]*)\})?", re.M)
WORD = re.compile(r"\w+")

SEARCHED = ["src", "tests", "benches", "examples", "fuzz", "cli", "generators"]

# The folders whose files see what is internal to a module they import.
TESTING = ["tests", "benches", "fuzz"]


class Source:
    """A file: its text, its words, its module and what it imports, and its
    code once it is asked for."""

    def __init__(self, root, path):
        self.stem = path.stem
        self.name = path.relative_to(root).as_posix()
        self.folder = self.name.split("/")[0]
        self.text = path.read_text(encoding="utf-8")
        self.words = set(WORD.findall(self.text))
        module = MODULE.search(self.text)
        self.module = module.group(1) if module else ""
        # Of each module, what may be named with nothing before it, '*' for all,
        # and what its own name or another one may be before.
        self.imports = {}
        for name, other, listed in IMPORT.findall(self.text):
            taken, called = self.imports.setdefault(name, (set(), {name}))
            if other:
                called.add(other)
            elif listed:
                taken.update(item.split()[0] for item in listed.split(",") if item.strip())
            else:
                taken.add("*")
        self.held = None

    @property
    def code(self):
        if self.held is None:
            self.held = code_of(self.text)
        return self.held

    def line(self, at):
        return self.text.count("\n", 0, at) + 1

    def first_use(self, name, home):
        """Where the code names a type of another file, or none."""
        taken, called = self.imports.get(home.module, (set(), {home.module}))
        before = "|".join(rf"(?<={re.escape(module)}\.)" for module in sorted(called))
        # A '.' before it is a case's or a member's, and '..' a range's.
        if self.module == home.module or taken & {"*", name}:
            before += r"|(?<!(?<!\.)\.)"
        return re.search(rf"(?<!\w)(?:{before}){name}\b", self.code)

    def can_name(self, home, is_public):
        if self.module == home.module:
            return True
        return home.module in self.imports and (is_public or self.folder in TESTING)


def comment_before(text, at):
    """The lines right above a declaration, to the first blank one."""
    lines = []
    for line in reversed(text[:at].split("\n")[:-1]):
        if not line.strip():
            break
        lines.append(line)
    return "\n".join(reversed(lines))


def incomplete(files):
    """A line for each public type that has no test file or no example."""
    tests = {file.name for file in files if file.folder == "tests" and re.search(r"^@test\b", file.code, re.M)}
    found = []
    for home in files:
        if home.folder != "src":
            continue
        for declared in DECLARATION.finditer(home.code):
            name = declared["name"]
            if declared["kind"] == "alias" or not {"public", "open"} & set(declared["modifiers"].split()):
                continue
            place = f"{home.name}:{home.line(declared.start('name'))}: '{name}'"
            wanted = "/".join(["tests", *home.name.split("/")[1:-1], f"{name}Tests.sb"])
            if declared["kind"] != "protocol" and wanted not in tests:
                found.append(f"{place} has no tests: they go in {wanted}")
            if not re.search(r"^/// ?```sable\b", comment_before(home.text, declared.start()), re.M):
                found.append(f"{place} has no ```sable example in its doc comment")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("root", metavar="ROOT", nargs="?", default=".", help="the repository's root; the current folder where there is none")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if not (root / "src").is_dir():
        print(f"check-type-files.py: {root} has no src/ to check: run it from the repository's root, or name that", file=sys.stderr)
        return 2
    files = [
        Source(root, path)
        for folder in SEARCHED
        if (root / folder).is_dir()
        for path in sorted((root / folder).rglob("*.sb"))
        if "target" not in path.relative_to(root).parts
    ]

    failures = 0
    for home in files:
        if home.folder != "src":
            continue
        # Read as it is written first: few files declare a second type.
        if all(found["name"] == home.stem for found in DECLARATION.finditer(home.text)):
            continue
        for found in DECLARATION.finditer(home.code):
            name = found["name"]
            modifiers = found["modifiers"].split()
            if name == home.stem or "private" in modifiers or "fileprivate" in modifiers:
                continue
            is_public = "public" in modifiers or "package" in modifiers or "open" in modifiers
            users = []
            for file in files:
                if file is home or name not in file.words or not file.can_name(home, is_public):
                    continue
                if used := file.first_use(name, home):
                    users.append(f"{file.name}:{file.line(used.start())}")
            if users:
                failures += 1
                print(
                    f"{home.name}:{home.line(found.start('name'))}: '{name}' is used from "
                    f"{', '.join(users)}; give it a file of its own, {name}.sb"
                )

    if failures:
        print(f"{failures} type(s) declared in another type's file are used elsewhere")
    lacking = incomplete(files)
    if lacking:
        print("\n".join(lacking))
        print(f"{len(lacking)} finding(s) on the tests and examples of public types")
    return 1 if failures or lacking else 0


if __name__ == "__main__":
    sys.exit(main())
