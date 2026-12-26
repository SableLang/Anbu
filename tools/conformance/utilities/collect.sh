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
#   THEME.acss  the editor's '@theme' sheet
#   SAFELIST    the safelist items, one a line
#   CANDIDATES  every candidate Vixen's scanner found, ordinal order
#   RULES       `candidate<TAB>kind<TAB>detail` per candidate: kind is
#               `rule`, `unrecognised`, `value` or `variant` (VixenUtilities.cs)
#   REVISION    the Vixen commit
#
# Vixen is a checkout on this machine, not a download, and its generator is
# built from that checkout's source with `dotnet build`: that is the one
# program this runs, and it is Vixen's own code at the revision recorded.
# Nothing is committed — tools/conformance/data is left out of git.
#
# Usage: tools/conformance/utilities/collect.sh [--out DIR] [--vixen DIR]
#
#   --out DIR    where to put it (default tools/conformance/data/utilities)
#   --vixen DIR  the Vixen checkout (default $VIXEN_ROOT, else ~/Projects/Vixen)
set -eu

out=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)/tools/conformance/data/utilities
vixen=${VIXEN_ROOT:-$HOME/Projects/Vixen}

while [ $# -gt 0 ]; do
    case $1 in
        --out) out=${2?--out needs a directory}; shift 2 ;;
        --vixen) vixen=${2?--vixen needs a directory}; shift 2 ;;
        -h|--help) sed -n '2,37p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "collect.sh: '$1' is not an option; --help says what is" >&2; exit 2 ;;
    esac
done

if [ ! -d "$vixen/.git" ]; then
    echo "collect.sh: no Vixen checkout at $vixen — pass --vixen or set VIXEN_ROOT" >&2
    exit 1
fi

theme=Editor/Vixen.Editor.Ui/Theming/vixen.ui.vcss
utilities=Core/Vixen.Ui.Styling.Utilities/Vixen.Ui.Styling.Utilities.csproj
for required in "$theme" "$utilities"; do
    if [ ! -f "$vixen/$required" ]; then
        echo "collect.sh: $vixen/$required is missing, so this is not the Vixen the census reads" >&2
        exit 1
    fi
done

here=$(cd "$(dirname "$0")" && pwd)
rm -rf "$out"
mkdir -p "$out/sources" "$out/driver"
out=$(cd "$out" && pwd)

# The assemblies that take part, as git defines the tree.
projects=$(
    {
        echo Editor/Vixen.Editor.Ui
        git -C "$vixen" grep -l 'Vixen.Editor.Ui.Styling.targets' -- 'Editor/*.csproj' | xargs -n1 dirname
    } | LC_ALL=C sort -u
)

: > "$out/FILES"
: > "$out/files.list"
count=0
for project in $projects; do
    for file in $(git -C "$vixen" ls-files -- "$project/*.cs" "$project/*.vxml" "$project/*.vcss" | LC_ALL=C sort); do
        case $file in
            */obj/*|*/bin/*) continue ;;
        esac
        local=sources/$(printf '%s' "$file" | tr '/' '%')
        cp "$vixen/$file" "$out/$local"
        printf '%s\t%s\n' "$file" "$local" >> "$out/FILES"
        printf '%s\n' "$out/$local" >> "$out/files.list"
        count=$((count + 1))
    done
done

cp "$vixen/$theme" "$out/THEME.acss"
safelist=$(git -C "$vixen" grep -h -o 'VixenStyleSafelist Include="[^"]*"' -- 'Editor/*.targets' |
    sed 's/.*Include="\([^"]*\)"/\1/' | LC_ALL=C sort -u)
printf '%s\n' $safelist > "$out/SAFELIST"

# The driver: a console program over Vixen's generator, built from source.
cat > "$out/driver/VixenUtilities.csproj" <<EOF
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
EOF
dotnet build "$out/driver/VixenUtilities.csproj" -c Release -nologo -v quiet -o "$out/driver/bin" >&2
dotnet "$out/driver/bin/VixenUtilities.dll" "$out/THEME.acss" "$out/files.list" \
    "$(printf '%s' "$safelist" | tr '\n' ',')" "$out"

revision=$(git -C "$vixen" rev-parse HEAD)
printf '%s\n' "$revision" > "$out/REVISION"
rm -rf "$out/driver" "$out/files.list"

echo "collect.sh: Vixen at $revision"
echo "collect.sh: $(echo "$projects" | wc -l | tr -d ' ') assemblies, $count files, into $out/sources"
echo "collect.sh: $(wc -l < "$out/CANDIDATES" | tr -d ' ') candidates, $(grep -c '	rule	' "$out/RULES") of them a rule"
