#!/bin/sh
# Collects every stylesheet of Vixen's editor and tests, and the census ExCSS
# gave Vixen of them, so that Anbu's parser can be held against what ExCSS
# produced over the same sheets.
#
# ⚠ The census is the comparison, and it is ExCSS's rather than a count:
# Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt holds every `A > B` between
# two compounds that each name a type, read out of ExCSS's compiled selector
# table, with the sheet each pair was first seen in. 112 rows over 9 sheets.
# `AcssParserTests` computes the same set from Anbu's trees and holds it
# against that file exactly, in both directions. A count would agree with
# four different parsers; a set agrees with one.
#
# ⚠ The extension is renamed. Vixen's `.vcss` is Anbu's `.acss`, so the
# sheets are copied under the new extension and MANIFEST maps each to the
# path the census records it under.
#
# ⚠ And then what Vixen's cascade *resolves* from them. VixenCascade.cs,
# beside this script, is built against the checkout's Vixen.Ui and run over
# every sheet on its own and over three stacks of them as Vixen installs them
# (the editor's themes, and each sample's sheet over the controls' theme). It
# makes a document from each case's own selectors, styles it with Vixen's
# UiDocument, and writes the tree and every element's resolved style under
# cases/, listed in INDEX, and in UNMATCHED the selectors that match nothing
# in it, which are therefore not compared. `CascadeConformanceTests` builds the same trees in
# Anbu and compares them element by element and property by property; what
# is known to differ is enumerated in tests/Styling/VixenCascadeDifferences.txt.
#
# Vixen is a checkout on this machine, not a download: nothing here fetches
# anything. The one program this runs is Vixen's own code at the revision
# recorded, built from source with `dotnet build` and driven by the harness
# beside this script. The collected sheets are still data, read and never
# executed, and nothing is committed — tools/conformance/data is left out of
# git.
#
# It needs git and the .NET 11 SDK (`dotnet`), and nothing already collected is
# touched before all of it has worked. The build leaves `obj` folders in the
# checkout, beside the projects it builds, which Vixen's .gitignore covers.
#
# Usage: tools/conformance/styling/collect.sh [--out DIR] [--vixen DIR]
#
#   --out DIR    where to put it (default tools/conformance/data/styling)
#   --vixen DIR  the Vixen checkout (default $VIXEN_ROOT, else ~/Projects/Vixen)
set -eu

out=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)/tools/conformance/data/styling
vixen=${VIXEN_ROOT:-$HOME/Projects/Vixen}

while [ $# -gt 0 ]; do
    case $1 in
        --out) out=${2?--out needs a directory}; shift 2 ;;
        --vixen) vixen=${2?--vixen needs a directory}; shift 2 ;;
        -h|--help) sed -n '2,/^set -eu$/{/^#/p;}' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "collect.sh: '$1' is not an option; --help says what is" >&2; exit 2 ;;
    esac
done

if [ ! -d "$vixen/.git" ]; then
    echo "collect.sh: no Vixen checkout at $vixen — pass --vixen or set VIXEN_ROOT" >&2
    exit 1
fi

# From here on it is a whole path: MSBuild reads one of a project from the
# project's own folder.
vixen=$(CDPATH= cd -- "$vixen" && pwd)

# Looked for before what was collected last is touched.
if ! command -v dotnet > /dev/null; then
    echo "collect.sh: dotnet is not installed: Vixen is built with the .NET 11 SDK" >&2
    exit 1
fi
if ! dotnet --list-sdks | grep -Eq '^(1[1-9]|[2-9][0-9])\.'; then
    echo "collect.sh: this dotnet has no .NET 11 SDK, which Vixen is built with" >&2
    exit 1
fi

census=Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt
ui=Core/Vixen.Ui/Vixen.Ui.csproj
for required in "$census" "$ui"; do
    if [ ! -f "$vixen/$required" ]; then
        echo "collect.sh: $vixen/$required is missing, so there is nothing to compare against" >&2
        exit 1
    fi
done
here=$(cd "$(dirname "$0")" && pwd)

final=$out
# All of it is made beside the place it goes to, which is replaced at the end:
# a build that fails leaves what was collected last as it was.
mkdir -p "$(dirname "$final")"
final=$(CDPATH= cd -- "$(dirname "$final")" && pwd)/$(basename "$final")
out=$final.part
trap 'rm -rf "$out"' EXIT
trap 'exit 130' INT TERM HUP
rm -rf "$out"
mkdir -p "$out/sheets"
cp "$vixen/$census" "$out/CombinatorPairs.txt"

# As git defines the tree, not as the disk holds it: a .claude/worktrees
# checkout is arbitrary other work and the census never read one.
sheets=$(git -C "$vixen" ls-files '*.vcss' | LC_ALL=C sort)
if [ -z "$sheets" ]; then
    echo "collect.sh: $vixen tracks no .vcss files" >&2
    exit 1
fi

count=0
lines=0
: > "$out/MANIFEST.tmp"
for sheet in $sheets; do
    target=$out/sheets/$(echo "${sheet%.vcss}.acss" | tr '/' '%')
    cp "$vixen/$sheet" "$target"
    printf '%s\t%s\n' "$sheet" "${target#"$out"/}" >> "$out/MANIFEST.tmp"
    count=$((count + 1))
    lines=$((lines + $(wc -l < "$target" | tr -d ' ')))
done
mv "$out/MANIFEST.tmp" "$out/MANIFEST"

revision=$(git -C "$vixen" rev-parse HEAD)
printf '%s\n' "$revision" > "$out/REVISION"

# The cascade: every sheet alone, as a user-agent sheet (how Vixen's themes
# install themselves), then the stacks.
local_of() {
    awk -F '\t' -v sheet="$1" '$1 == sheet { sub(/^sheets\//, "", $2); print $2 }' "$out/MANIFEST"
}
cases=""
for sheet in $sheets; do
    local=$(local_of "$sheet")
    cases="$cases ${local%.acss}=$local"
done
controls=$(local_of Core/Vixen.Ui.Controls/ControlTheme.vcss)
editor="$controls,$(local_of Core/Vixen.Ui.Controls.Advanced/AdvancedTheme.vcss),$(local_of Editor/Vixen.Editor.Ui/Theming/EditorTheme.vcss)"
for sheet in $sheets; do
    case $sheet in
        Editor/Vixen.Editor.Ui/Theming/EditorTheme.vcss) ;;
        Editor/*Theme.vcss) editor="$editor,$(local_of "$sheet")" ;;
    esac
done
cases="$cases stack-editor=$editor"
cases="$cases stack-hello=$controls,$(local_of Samples/02-HelloUi/Theme/shell.vcss)@Author"
cases="$cases stack-mmo=$controls,$(local_of Samples/14-Mmo/Mmo.Ui/Theme/hud.vcss)@Author"

mkdir -p "$out/driver"
cat > "$out/driver/VixenCascade.csproj" <<PROJECT
<Project Sdk="Microsoft.NET.Sdk">
    <PropertyGroup>
        <OutputType>Exe</OutputType>
        <TargetFramework>net11.0</TargetFramework>
        <ImplicitUsings>enable</ImplicitUsings>
        <Nullable>enable</Nullable>
    </PropertyGroup>
    <ItemGroup>
        <Compile Include="$here/VixenCascade.cs" />
        <Compile Include="$here/VixenTree.cs" />
        <ProjectReference Include="$vixen/$ui" />
    </ItemGroup>
</Project>
PROJECT
dotnet build "$out/driver/VixenCascade.csproj" -c Release -nologo -v quiet -o "$out/driver/bin" >&2
# shellcheck disable=SC2086
summary=$(dotnet "$out/driver/bin/VixenCascade.dll" "$out/sheets" "$out" $cases)
rm -rf "$out/driver"

rm -rf "$final"
mv "$out" "$final"
trap - EXIT
out=$final

rows=$(grep -vc '^#' "$out/CombinatorPairs.txt" || true)
echo "collect.sh: Vixen at $revision"
echo "collect.sh: $count stylesheets, $lines lines, into $out/sheets"
echo "collect.sh: the ExCSS census has $rows rows, in $out/CombinatorPairs.txt"
echo "collect.sh: wrote $out/MANIFEST"
echo "collect.sh: Vixen's cascade over $summary, in $out/cases"
echo "collect.sh: what of them is not compared, and why, in $out/UNMATCHED"
