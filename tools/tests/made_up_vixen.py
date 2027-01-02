"""A made-up Vixen checkout and a stand-in for `dotnet`, for the tests of the
collect.sh scripts: nothing of Vixen is read or built."""

import os
import subprocess

# The sheets that styling/collect.sh names.
SHEETS = {
    "Core/Vixen.Ui.Controls/ControlTheme.vcss": "a { color: red }\n",
    "Core/Vixen.Ui.Controls.Advanced/AdvancedTheme.vcss": "",
    "Editor/Vixen.Editor.Ui/Theming/EditorTheme.vcss": "",
    "Samples/02-HelloUi/Theme/shell.vcss": "",
    "Samples/14-Mmo/Mmo.Ui/Theme/hud.vcss": "",
}
FILES = {
    "Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt": "# pairs\n",
    "Core/Vixen.Ui/Vixen.Ui.csproj": "",
    "Core/Vixen.Ui.Styling.Utilities/Vixen.Ui.Styling.Utilities.csproj": "",
    **SHEETS,
    "Editor/Vixen.Editor.Ui/Theming/vixen.ui.vcss": "@theme {}\n",
    "Editor/Vixen.Editor.Ui/A.csproj": "Vixen.Editor.Ui.Styling.targets\n",
    "Editor/Vixen.Editor.Ui/a.vxml": "<box />\n",
}

# `build` fails where a path of the project is not there from the project's
# own folder, as MSBuild reads it, or where MADE_UP_FAILURE is set. A program
# writes what the script goes on to read, where its arguments say.
DOTNET = """#!/bin/sh
case $1 in
    --list-sdks) echo "${MADE_UP_SDK:-11.0.100} [/made/up]" ;;
    build)
        [ -z "${MADE_UP_FAILURE:-}" ] || exit 1
        cd "$(dirname "$2")" || exit 1
        sed -n 's/.*Include="\\([^"]*\\)".*/\\1/p' "$(basename "$2")" | while read -r file; do
            [ -f "$file" ] || { echo "MSB9008: $file does not exist" >&2; exit 1; }
        done ;;
    */VixenCascade.dll) echo a > "$3/INDEX"; : > "$3/UNMATCHED"; echo "1 case" ;;
    */VixenUtilities.dll) for name in CANDIDATES RULES SURFACE; do printf 'a\\trule\\t\\n' > "$5/$name"; done ;;
esac
"""


def environment(home, tools):
    """An environment of a test's own, with a folder before the PATH and one
    for its home: git reads no settings of the user's, and no repository of
    the caller's."""
    return {
        "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}", "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@example.com", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@example.com",
    }


def make(root):
    """The checkout's folder and the environment to run a script in."""
    vixen = root / "vixen"
    for path, text in FILES.items():
        (vixen / path).parent.mkdir(parents=True, exist_ok=True)
        (vixen / path).write_text(text)
    tools = root / "bin"
    tools.mkdir()
    (tools / "dotnet").write_text(DOTNET)
    (tools / "dotnet").chmod(0o755)
    own = environment(root, tools)
    for arguments in (["init", "--quiet"], ["add", "--all"], ["commit", "--quiet", "--message", "files"]):
        subprocess.run(["git", "-C", str(vixen), *arguments], env=own, check=True)
    return vixen, own
