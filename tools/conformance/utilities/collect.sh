#!/bin/sh
# Collects the census of every utility class Vixen's editor uses, and what
# Vixen's own generator makes of each one, so that Anbu.Styling.Utilities can
# be held against it class by class.
#
# ⚠ The census is Vixen's build step, replayed. The editor's utility sheet is
# not one sheet: each assembly that takes part runs Vixen.StyleGen over its
# own sources against the editor's shared '@theme'
# (Editor/Vixen.Editor.Ui/Theming/vixen.ui.vcss). An assembly takes part when
# it imports Vixen.Editor.Ui.Styling.targets, or — Vixen.Editor.Ui itself —
# when it holds the theme. This finds them the same way, scans each one's
# '.cs', '.vxml' and '.vcss' as the build does (a '.vcss' with
# ScanStyleSheet), adds the targets' safelist, and runs Vixen's
# UtilityGenerator over every candidate, one at a time.
#
# What it writes into --out:
#
#   FILES       the scanned files, as `vixen-path<TAB>local-path`; the files
#               themselves are copied under sources/, so Anbu's scanner reads
#               the very bytes Vixen's did
#   sources/    those copies, each path with its `/` as `%`
#   THEME.acss  the editor's '@theme' sheet
#   SAFELIST    the safelist items, one a line
#   CANDIDATES  every candidate Vixen's scanner found, ordinal order
#   RULES       `candidate<TAB>kind<TAB>detail` per candidate: kind is
#               `rule`, `unrecognized`, `value` or `variant` (VixenUtilities.cs)
#   SURFACE     what Vixen's generator makes of a probe of every family and
#               variant under the default theme, as rows of RULES
#   REVISION    the Vixen commit, and whether the checkout has changes to it
#
# Vixen is a checkout on this machine, not a download. The files are what
# its HEAD holds; the generator is built from the checkout's source with
# `dotnet build`: that is the one program this runs, and it is Vixen's own.
# Nothing is committed — tools/conformance/data is left out of git.
#
# It needs git and the .NET 11 SDK (`dotnet`), and nothing already collected is
# touched before all of it has worked. The build leaves `obj` folders in the
# checkout, beside the projects it builds, which Vixen's .gitignore covers.
#
# Usage: tools/conformance/utilities/collect.sh [--out DIR] [--vixen DIR]
#
#   --out DIR    where to put it (default tools/conformance/data/utilities)
#   --vixen DIR  the Vixen checkout (default $VIXEN_ROOT, else ~/Projects/Vixen)
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$here/../vixen.sh"

out=$(CDPATH= cd -- "$here/../../.." && pwd)/tools/conformance/data/utilities
vixen=${VIXEN_ROOT:-$HOME/Projects/Vixen}
read_options "$@"
require_checkout
require_dotnet

theme=Editor/Vixen.Editor.Ui/Theming/vixen.ui.vcss
utilities=Core/Vixen.Ui.Styling.Utilities/Vixen.Ui.Styling.Utilities.csproj
for required in "$theme" "$utilities"; do
    git -C "$vixen" cat-file -e "HEAD:$required" 2>/dev/null ||
        say_no "$vixen/$required is missing, so this is not the Vixen the census reads"
done
collect_into CANDIDATES
list_tracked

# The assemblies that take part, as git defines the tree.
{
    echo Editor/Vixen.Editor.Ui
    git -C "$vixen" -c core.quotePath=false grep -l 'Vixen.Editor.Ui.Styling.targets' HEAD -- 'Editor/*.csproj' |
        sed 's/^HEAD://; s|/[^/]*$||'
} | LC_ALL=C sort -u > "$hold/projects"

mkdir "$new/sources"
: > "$new/FILES"
: > "$hold/files.list"
count=0
while IFS= read -r project; do
    # Through the environment: 'awk -v' reads a '\' as an escape.
    project=$project/ awk \
        'index($0, ENVIRON["project"]) == 1 && /\.(cs|vxml|vcss)$/ && !/\/(obj|bin)\//' \
        "$hold/tracked" > "$hold/scanned"
    while IFS= read -r file; do
        local=sources/$(flat "$file")
        copy "$file" "$new/$local"
        printf '%s\t%s\n' "$file" "$local" >> "$new/FILES"
        printf '%s\n' "$new/$local" >> "$hold/files.list"
        count=$((count + 1))
    done < "$hold/scanned"
done < "$hold/projects"

copy "$theme" "$new/THEME.acss"
# One 'Include' may hold several, with a ';' between them, and is XML.
git -C "$vixen" grep -h -o 'VixenStyleSafelist Include="[^"]*"' HEAD -- 'Editor/*.targets' |
    sed 's/.*Include="\([^"]*\)"/\1/; s/&lt;/</g; s/&gt;/>/g; s/&quot;/"/g; s/&apos;/'"'"'/g; s/&amp;/\&/g' |
    tr ';' '\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//; /^$/d' | LC_ALL=C sort -u > "$new/SAFELIST"

# The driver: a console program over Vixen's generator, built from source.
driver=$hold/driver
mkdir "$driver"
cat > "$driver/VixenUtilities.csproj" <<PROJECT
<Project Sdk="Microsoft.NET.Sdk">
    <PropertyGroup>
        <OutputType>Exe</OutputType>
        <TargetFramework>net11.0</TargetFramework>
        <ImplicitUsings>enable</ImplicitUsings>
        <Nullable>enable</Nullable>
    </PropertyGroup>
    <ItemGroup>
        <Compile Include="$here/VixenUtilities.cs" />
        <ProjectReference Include="$vixen/$utilities" />
    </ItemGroup>
</Project>
PROJECT
dotnet build "$driver/VixenUtilities.csproj" -c Release -nologo -v quiet -o "$driver/bin" >&2
dotnet "$driver/bin/VixenUtilities.dll" "$new/THEME.acss" "$hold/files.list" \
    "$new/SAFELIST" "$new"
built_revision > "$new/REVISION"
finish

echo "collect.sh: Vixen at $(cat "$out/REVISION")"
echo "collect.sh: $(wc -l < "$hold/projects" | tr -d ' ') assemblies, $count files, into $out/sources"
echo "collect.sh: $(wc -l < "$out/CANDIDATES" | tr -d ' ') candidates, $(grep -c '	rule	' "$out/RULES") of them a rule"
