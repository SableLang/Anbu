# What the three scripts that read a Vixen checkout share: markup/collect.sh,
# styling/collect.sh and utilities/collect.sh. Read with '.', never run.
#
# A script sets 'out' and 'vixen' to their defaults and then calls, in order:
#
#   read_options "$@"   --out, --vixen and --help
#   require_checkout    that 'vixen' is one, a git worktree of it as well
#   require_dotnet      for a script that builds Vixen
#   write_project FILE REFERENCE SOURCE...
#                       the project of a program over one of Vixen's
#   collect_into FILE   a new folder beside 'out' to write into, as 'new', and
#                       one for its own lists, as 'hold'. FILE is one that
#                       only this script writes: a folder that is there
#                       already is replaced only with that file and a REVISION
#                       in it, or with nothing in it
#   finish              'new' put in the place of 'out'
#
# Until 'finish' the data from before stays where it is, so a run that fails
# loses none of it.
#
# What is collected is what HEAD holds, and not what is on the disk: that is
# what REVISION names. 'list_tracked' and 'copy' read it.

say_no() {
    echo "collect.sh: $1" >&2
    exit "${2:-1}"
}

read_options() {
    while [ $# -gt 0 ]; do
        case $1 in
            --out | --vixen)
                [ -n "${2:-}" ] || say_no "$1 needs a directory" 2
                if [ "$1" = --out ]; then out=$2; else vixen=$2; fi
                shift 2
                ;;
            -h | --help)
                # The comment the script starts with, however long it is.
                awk 'NR == 1 { next } !/^#/ { exit } { sub(/^# ?/, ""); print }' "$0"
                exit 0
                ;;
            *) say_no "'$1' is not an option; --help says what is" 2 ;;
        esac
    done
}

# A checkout has a '.git' folder, and a worktree of it a '.git' file: git says
# which folder is the top of either.
require_checkout() {
    if ! inside=$(git -C "$vixen" rev-parse --show-prefix 2>/dev/null) || [ -n "$inside" ]; then
        say_no "no Vixen checkout at $vixen — pass --vixen or set VIXEN_ROOT"
    fi
    vixen=$(CDPATH= cd -- "$vixen" && pwd)
    revision=$(git -C "$vixen" rev-parse --verify --quiet HEAD) || say_no "$vixen has no commit"
}

# The SDK Vixen is built with, looked for before anything is written.
require_dotnet() {
    command -v dotnet > /dev/null || say_no "dotnet is not installed: Vixen is built with the .NET 11 SDK"
    dotnet --list-sdks | grep -Eq '^(1[1-9]|[2-9][0-9])\.' ||
        say_no "this dotnet has no .NET 11 SDK, which Vixen is built with"
}

# A path as an attribute of a project holds it: XML, in which MSBuild reads a
# '%', a '$', an '@' and a ';' of its own.
in_project() {
    printf '%s' "$1" | sed 's/%/%25/g; s/;/%3B/g; s/\$/%24/g; s/@/%40/g; s/&/\&amp;/g; s/</\&lt;/g; s/"/\&quot;/g'
}

write_project() {
    written=$1
    reference=$2
    shift 2
    {
        echo '<Project Sdk="Microsoft.NET.Sdk">'
        echo '    <PropertyGroup>'
        echo '        <OutputType>Exe</OutputType>'
        echo '        <TargetFramework>net11.0</TargetFramework>'
        echo '        <ImplicitUsings>enable</ImplicitUsings>'
        echo '        <Nullable>enable</Nullable>'
        echo '    </PropertyGroup>'
        echo '    <ItemGroup>'
        for source in "$@"; do
            printf '        <Compile Include="%s" />\n' "$(in_project "$source")"
        done
        printf '        <ProjectReference Include="%s" />\n' "$(in_project "$reference")"
        echo '    </ItemGroup>'
        echo '</Project>'
    } > "$written"
}

# The files HEAD holds, a line each, in 'hold/tracked'. git writes a name with
# a line break, a tab, a '"' or a '\' in quotes: no list here has room for one.
list_tracked() {
    git -C "$vixen" -c core.quotePath=false ls-tree -r --name-only HEAD > "$hold/unsorted"
    LC_ALL=C sort "$hold/unsorted" > "$hold/tracked"
    if grep '^"' "$hold/tracked" >&2; then
        say_no "$vixen has these names, which cannot be put in a list"
    fi
}

# A file as HEAD holds it.
copy() {
    git -C "$vixen" cat-file blob "HEAD:$1" > "$2"
}

# The name a file is collected under, in one folder.
flat() {
    printf '%s' "$1" | LC_ALL=C tr '/' '%'
}

# What REVISION says where a program built from the checkout was run: that is
# built from the files on the disk.
built_revision() {
    if [ -n "$(git --no-optional-locks -C "$vixen" status --porcelain --untracked-files=normal)" ]; then
        echo "$revision, and changes that are not committed"
    else
        echo "$revision"
    fi
}

collect_into() {
    parent=$(dirname "$out")
    mkdir -p "$parent"
    if [ -d "$out" ]; then
        # The folder itself, through a link and out of a '.'.
        out=$(CDPATH= cd -- "$out" && pwd -P)
        parent=$(dirname "$out")
        if [ -n "$(ls -A "$out")" ] && { [ ! -f "$out/REVISION" ] || [ ! -f "$out/$1" ]; }; then
            say_no "$out holds something this script did not make, and what it makes takes the folder's place: give --out a new folder"
        fi
    elif [ -e "$out" ] || [ -L "$out" ]; then
        say_no "$out is not a folder"
    else
        parent=$(CDPATH= cd -- "$parent" && pwd -P)
        out=$parent/$(basename "$out")
    fi

    hold=$(mktemp -d "$parent/.collect.XXXXXX")
    new=$hold/new
    trap put_back EXIT
    trap 'exit 130' HUP INT TERM
    mkdir "$new"
}

put_back() {
    if [ ! -e "$out" ] && [ -d "$hold/old" ]; then
        mv "$hold/old" "$out"
    fi
    rm -rf "$hold"
}

finish() {
    if [ -d "$out" ]; then
        mv "$out" "$hold/old"
    fi
    mv "$new" "$out"
}
