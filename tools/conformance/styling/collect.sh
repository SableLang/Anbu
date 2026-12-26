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
# anything. The sheets are what its HEAD holds. The one program this runs is
# Vixen's own code as the checkout has it — REVISION says so where that is not
# the commit's — built from source with `dotnet build` and driven by the harness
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

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$here/../vixen.sh"

out=$(CDPATH= cd -- "$here/../../.." && pwd)/tools/conformance/data/styling
vixen=${VIXEN_ROOT:-$HOME/Projects/Vixen}
read_options "$@"
require_checkout
require_dotnet

census=Core/Vixen.Ui.Styling.Tests/CombinatorPairs.txt
ui=Core/Vixen.Ui/Vixen.Ui.csproj
for required in "$census" "$ui"; do
    git -C "$vixen" cat-file -e "HEAD:$required" 2>/dev/null ||
        say_no "$vixen/$required is missing, so there is nothing to compare against"
done
collect_into CombinatorPairs.txt
copy "$census" "$new/CombinatorPairs.txt"

# As git defines the tree, not as the disk holds it: a .claude/worktrees
# checkout is arbitrary other work and the census never read one.
list_tracked
sed -n '/\.vcss$/p' "$hold/tracked" > "$hold/sheets"
[ -s "$hold/sheets" ] || say_no "$vixen tracks no .vcss files"

# The name a sheet has among the collected ones.
local_of() {
    flat "${1%.vcss}.acss"
}

count=0
lines=0
mkdir "$new/sheets"
: > "$new/MANIFEST"
while IFS= read -r sheet; do
    target=sheets/$(local_of "$sheet")
    copy "$sheet" "$new/$target"
    printf '%s\t%s\n' "$sheet" "$target" >> "$new/MANIFEST"
    count=$((count + 1))
    lines=$((lines + $(wc -l < "$new/$target" | tr -d ' ')))
done < "$hold/sheets"
built_revision > "$new/REVISION"

# The cascade: every sheet alone, as a user-agent sheet (how Vixen's themes
# install themselves), then the stacks. The cases are this shell's arguments.
set --
controls=$(local_of Core/Vixen.Ui.Controls/ControlTheme.vcss)
editor="$controls,$(local_of Core/Vixen.Ui.Controls.Advanced/AdvancedTheme.vcss),$(local_of Editor/Vixen.Editor.Ui/Theming/EditorTheme.vcss)"
while IFS= read -r sheet; do
    local=$(local_of "$sheet")
    set -- "$@" "${local%.acss}=$local"
    case $sheet in
        Editor/Vixen.Editor.Ui/Theming/EditorTheme.vcss) ;;
        Editor/*Theme.vcss) editor="$editor,$local" ;;
    esac
done < "$hold/sheets"
set -- "$@" "stack-editor=$editor"
set -- "$@" "stack-hello=$controls,$(local_of Samples/02-HelloUi/Theme/shell.vcss)@Author"
set -- "$@" "stack-mmo=$controls,$(local_of Samples/14-Mmo/Mmo.Ui/Theme/hud.vcss)@Author"

driver=$hold/driver
mkdir "$driver"
cat > "$driver/VixenCascade.csproj" <<PROJECT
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
dotnet build "$driver/VixenCascade.csproj" -c Release -nologo -v quiet -o "$driver/bin" >&2
summary=$(dotnet "$driver/bin/VixenCascade.dll" "$new/sheets" "$new" "$@")
finish

rows=$(grep -vc '^#' "$out/CombinatorPairs.txt" || true)
echo "collect.sh: Vixen at $(cat "$out/REVISION")"
echo "collect.sh: $count stylesheets, $lines lines, into $out/sheets"
echo "collect.sh: the ExCSS census has $rows rows, in $out/CombinatorPairs.txt"
echo "collect.sh: wrote $out/MANIFEST"
echo "collect.sh: Vixen's cascade over $summary, in $out/cases"
echo "collect.sh: what of them is not compared, and why, in $out/UNMATCHED"
