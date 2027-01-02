#!/usr/bin/env python3
"""US spelling in every name, message, comment, document, test and file name.

    python -I -X utf8 tools/spelling/us.py --check [path ...]
    python -I -X utf8 tools/spelling/us.py --write [path ...]
    python -I -X utf8 tools/spelling/us.py --names [path ...]

--check lists the British spellings that are left, a file's name among them,
and exits 1 if there is one. --write respells the files where they are, and
renames those whose names have one ('git mv', where git tracks them). --names
lists the renames alone, the old path and the new one with a tab between.
Without paths, every file git tracks or does not ignore; a path is a file or
a folder, of the working directory's repository or of any other one, but all
of them of the same.

It comes from Sable's repository (Rikarin/Sable, tools/spelling/us.py), whose
changes are to be carried over: Anbu's own are EXCEPTIONS and the words that
say so.

What a file becomes depends on its path and its own text alone, and doing it
twice changes nothing more: two branches that are both respelled still merge.
Binary files, and those that are not UTF-8, keep their bytes; line endings
stay as they are.

A word is found inside a name too ('isCancelled', 'colour_count',
'SABLE_OPTIMISED'), and keeps its case. EXCEPTIONS lists all that stays, with
the reasons; the words that are right in US spelling as they are (below) are
not in the map.

Right in both, so in no list here:
- -ise that is no suffix: advertise, exercise, precise, promise, raise,
  supervise, surprise, likewise, clockwise, and the like.
- 'analyses', the plural of 'analysis' (PHRASES has the verb).
- 'cancellation' and 'cancellable', which keep two l's beside 'canceled'.
- afterwards, backwards, forwards and towards, which US writers use as well
  as the forms without the s; 'burnt' before a noun (burnt sienna); 'dialogue'; a 'disc' that is round or optical.
"""

import argparse
import concurrent.futures
import fnmatch
import functools
import itertools
import os
import re
import subprocess
import sys

# ---- What stays ------------------------------------------------------------

# (where, what, why): 'where' is a glob of paths, or several with blanks
# between ('*' crosses folders); 'what' a regular expression of the text that
# stays there (its case counts), or None for the whole of a file's text. A
# file's name is respelled all the same, unless 'what' finds it.
EXCEPTIONS = [
    # This tool and its tests, which are about British words.
    ("tools/spelling/*", None, "the words themselves"),

    # Names from outside.
    ("*", r"(?i)\b(?:dark|darkslate|dim|light|lightslate|slate)grey\b", "CSS's and SVG's colors"),
    ("generators/AcssPropertyTable.sb tools/conformance/layout/fetch.py", r"\bgrey\b", "CSS's color, in the table of them"),
    ("*", r"\b(?:aria-)?labelledby\b", "ARIA's attribute, by which the accessible tree is written too"),
    (".github/*", r"\bcancelled\(\)", "GitHub Actions' function"),
    ("src/Markup/ElementTypes.sb", r"\bContextualises\b", "a name of Vixen's"),
    ("src/Symbols/MaterialDesignIcons.tsv", None, "the icons' names and aliases, as their release has them"),

    # Where the other spelling is what is shown: an option, a property or a
    # value that there is not.
    ("src/CommandLine/AnbuCommand.sb src/Previews/PreviewCommand.sb tests/CommandLine/AnbuCommandTests.sb"
     " tests/Previews/PreviewCommandTests.sb tests/Previews/PreviewRequestTests.sb", r"--colour\b", "an option there is not"),
    ("generators/tests/sheet-mistakes/* generators/tests/style-mistakes/* tests/CommandLine/CheckCommandTests.sb"
     " tests/Styling/StyleSheetLoaderTests.sb", r"\bcolour: blue\b", "a property there is not"),
    ("tests/CommandLine/LanguageServerTests.sb", r"\bcolour: red\b", "a property there is not"),
    ("tests/Testing/TestSelectionTests.sb", r"""(?<=["'])colour(?=["'])""", "a property there is not"),
    ("tests/Charts/ChartTypesTests.sb", r"(?<=<Series )colour\b", "an attribute there is not"),
    ("src/Markup/DescribingElement.sb", r"\bcolour(?==\\|' is not a property)", "an attribute there is not"),
    ("tests/CurrentColorTests.sb", r"\bcurrentcolour\b", "a value there is not"),
]

# ---- The words -------------------------------------------------------------

# Verbs in -ise (and -isation, -iser, -isable ...), by what comes before it.
ISE = """
acclimat actual aggrand agon alphabet american amort analog anonym antagon apolog arbor aromat astronom atom author automat axiomat bacter
bapt bidiagonal binar bowdler brutal canal canon canonical capital caramel categor categorical cauter character circular civil collectiv
colon color commerc commercial commod commodit compartmental computer concept conceptual conditional container contextual criminal critic
crystall custom decentral decimal deinitial democrat demon denormal deodor deput dequant deserial devirtual diagonal digit dimensional
discret disorgan dogmat dramat econom editorial elasticit emphas energ enumer epitom equal etern eulog euphem evangel extern external factor
familiar fantas fertil feudal final fluid formal fossil fraction fratern functional galvan general generic geometr german glamor global
gluten granular harmon hierarch homogen horizontal hospital human hybrid hypnot hypothes ideal identical idol immobil immort immortal immun
incentiv incremental indemn individual industrial infantil initial inlin institutional intern internal international ital item jeopard
kernel legal legitim lexical liberal linear liquid local macadam magnet mainstream marginal material mathemat maxim mechan memo memor mesmer
metabol metall method microminiatur mineral miniatur minim mobil modern modular moistur monet monomorph monopol moral motor mytholog
national natural neutral nominal normal notar novel object operational optim organ orthogonal orthonormal ostrac overemphas oxid parallel
parameter parametr parenthes partial particular pasteur patron pedestrian penal permut personal pessim philosoph plagiar plural polar
polemic polit polymer polynomial popular positional prespecial pressur priorit privat professional proportional proposit proselyt pseudonym
psycholog public pulver quant radical random raster rational real recogn reconceptual refactor regional regular relational renormal reorgan
reorthogonal residual revital revolution ritual robot roman routin sanit satir scalar scandal schemat scrutin sector securit sensational
sensit sentimental sequential serial sexual signal singular skeleton social solemn solubil special spiritual stabil standard steril stigmat
structur styl subsid summar symbol symmetr sympath synchron synonym synthes system systemat tabular tantal templat temporal tenant tensor
terror tetrahedral textur theor thread token total trademark traditional traumat triangular trivial tyrann union unitar univers unparenthes
unspecial urban util valor vandal vapor vector verbal vertical victim virtual visual vocal volatil vulcan vulgar weapon western winter
""".split()

YSE = "anal catal dial electrol hydrol paral psychoanal pyrol autol".split()

# Verbs whose last l is doubled before -ed, -ing and -er.
DOUBLED = """
apparel barrel bevel bushel cancel carol cavil channel chisel counsel cudgel dial dishevel
duel enamel equal flannel fuel funnel gambol gravel grovel imperil initial jewel kennel label laurel level
libel marshal marvel medal model panel parcel pedal pencil pummel quarrel ravel revel rival shovel
shrivel signal snivel spiral stencil swivel symbol tassel tinsel total towel trammel travel trial
tunnel victual yodel
""".split()

OUR = """
arbour ardour armour behaviour candour clamour colour demeanour enamour endeavour favour fervour
flavour harbour honour humour labour misbehaviour neighbour odour parlour rancour rigour rumour
saviour savour splendour succour tumour valour vapour vigour
""".split()

# Whole words that are already right despite a match in INSIDE.
KEEP = {"exchequer", "exchequers", "greyhound", "greyhounds"}

# Found anywhere in a word.
INSIDE = {
    "aluminium": "aluminum",
    "analogue": "analog",
    "artefact": "artifact",
    "catalogued": "cataloged",
    "cataloguing": "cataloging",
    "catalogue": "catalog",
    "centred": "centered",
    "centring": "centering",
    "centre": "center",
    "counsellor": "counselor",
    "chequer": "checker",  # Anbu's
    "cheque": "check",
    "defence": "defense",
    "draught": "draft",
    "encyclopaedi": "encyclopedi",
    "focussed": "focused",
    "focusses": "focuses",
    "focussing": "focusing",
    "greyed": "grayed",
    "grey": "gray",
    "jewellery": "jewelry",
    "judgement": "judgment",
    "acknowledgement": "acknowledgment",
    "licence": "license",
    "manoeuvred": "maneuvered",
    "manoeuvrer": "maneuverer",
    "manoeuvre": "maneuver",
    "manoeuvr": "maneuver",
    "marvellous": "marvelous",
    "mould": "mold",
    "offence": "offense",
    "plough": "plow",
    "practis": "practic",
    "pretence": "pretense",
    "pyjama": "pajama",
    "sceptic": "skeptic",
    "woollen": "woolen",
}

# Words of their own, not found inside others.
WHOLE = {
    "ageing": "aging",
    "amongst": "among",
    "anticlockwise": "counterclockwise",
    "appal": "appall",
    "calibre": "caliber",
    "cosy": "cozy",
    "distil": "distill", "distils": "distills",
    "dreamt": "dreamed",
    "enrol": "enroll", "enrols": "enrolls", "enrolment": "enrollment", "enrolments": "enrollments",
    "fibre": "fiber", "fibres": "fibers",
    "fulfil": "fulfill", "fulfils": "fulfills", "fulfilment": "fulfillment",
    "furore": "furor",
    "instalment": "installment", "instalments": "installments",
    "instil": "instill", "instils": "instills",
    "kerb": "curb", "kerbs": "curbs",
    "leant": "leaned",
    "learnt": "learned", "unlearnt": "unlearned",
    "litre": "liter", "litres": "liters", "millilitre": "milliliter", "millilitres": "milliliters",
    "maths": "math",
    "meagre": "meager",
    "mitre": "miter", "mitres": "miters", "mitred": "mitered",  # Anbu's
    "moveable": "movable", "unmoveable": "unmovable",
    "nought": "zero", "noughts": "zeros",  # Anbu's: "naught" is as rare
    "ochre": "ocher",
    "orientated": "oriented",
    "programme": "program", "programmes": "programs",
    "sabre": "saber",
    "sceptre": "scepter",
    "skilful": "skillful", "skilfully": "skillfully", "unskilful": "unskillful",
    "sizeable": "sizable",
    "sombre": "somber",
    "speciality": "specialty", "specialities": "specialties",
    "spelt": "spelled", "misspelt": "misspelled", "respelt": "respelled",  # Anbu's: the last
    "spilt": "spilled",
    "spoilt": "spoiled",
    "storey": "story", "storeys": "stories",
    "theatre": "theater", "theatres": "theaters",
    "tyre": "tire", "tyres": "tires",
    "useable": "usable", "unuseable": "unusable",
    "whilst": "while",
    "wilful": "willful", "wilfully": "willfully",
}
for prefix in ["", "centi", "deci", "kilo", "micro", "milli", "nano"]:
    WHOLE[prefix + "metre"] = prefix + "meter"
    WHOLE[prefix + "metres"] = prefix + "meters"

# What takes the words round it to tell.
# Between two of them: blanks, or the end of a line and the marks of a comment.
GAP = r"(?:[ \t]+|[ \t]*\r?\n[ \t]*(?:(?://[/!]?|\*|#+)[ \t]*)?)"
PHRASES = [
    (re.compile(r"\b((?:[Cc]ompiler|[Ii]t|[Pp]arser|[Pp]ass|[Ss]erver|[Tt]hat|[Ww]hich)" + GAP + r"analy)s(es" + GAP
                + r"(?:a|all|an|each|every|its|the|these|this|what|your)\b)"), r"\1z\2"),
    (re.compile(r"\b([Pp])er [Cc]ent\b"), r"\1ercent"),
]

for word in OUR:
    INSIDE[word] = word[:-2] + "r"
for word in DOUBLED:
    for ending in ["led", "ling", "ler"]:
        INSIDE[word + ending] = word + ending[1:]

ISE_IN = re.compile(r"(" + "|".join(sorted(ISE, key=len, reverse=True)) + r")is(?=e|ing|abl|abilit|ation)")
YSE_IN = re.compile(r"(" + "|".join(YSE) + r")ys(?=e(?!s)|ing|abl|abilit)")
INSIDE_IN = re.compile("|".join(sorted(INSIDE, key=len, reverse=True)))

# ---- Respelling ------------------------------------------------------------

# A word of a name: 'is' and 'Cancelled' of 'isCancelled', 'SIMD' and
# 'Vectorised' of 'SIMDVectorised'.
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")


@functools.lru_cache(maxsize=None)
def respelled_word(word):
    """The word in US spelling, or none where it is."""
    lower = word.lower()
    if lower in KEEP:
        return None
    made = WHOLE.get(lower)
    if made is None:
        made = INSIDE_IN.sub(lambda m: INSIDE[m[0]], lower)
        made = ISE_IN.sub(r"\1iz", made)
        made = YSE_IN.sub(r"\1yz", made)
    if made == lower:
        return None
    if word == lower:
        return made
    return made.upper() if word == word.upper() and len(word) > 1 else made[0].upper() + made[1:]


def staying(path, text):
    """The spans of the text EXCEPTIONS keep, or none for all of it."""
    spans = []
    for pattern, reason in exceptions_of(path):
        if pattern is None:
            return None
        spans += [m.span() for m in pattern.finditer(text)]
    return spans


@functools.lru_cache(maxsize=None)
def exceptions_of(path):
    return [(pattern, reason) for globs, pattern, reason in COMPILED if any(g.match(path) for g in globs)]


COMPILED = [([re.compile(fnmatch.translate(glob)) for glob in where.split()], None if what is None else re.compile(what), why) for where, what, why in EXCEPTIONS]


def changes(text, spans):
    """Every place to respell: (start, end, new), in order, none in a span."""
    found = []

    # Nearly every file has none: ask its distinct words first.
    if any(respelled_word(w) or respelled_word(w[1:]) for w in set(WORD.findall(text))):
        for m in WORD.finditer(text):
            # An escape's letter is no part of its word: "\ncancelled".
            letter = 1 if m.start() > 0 and text[m.start() - 1] == "\\" and m[0][0] in "nrt" else 0
            made = respelled_word(m[0][letter:])
            if made is not None:
                found.append((m.start() + letter, m.end(), made))

    for pattern, new in PHRASES:
        found += [(m.start(), m.end(), m.expand(new)) for m in pattern.finditer(text)]

    if spans:
        found = [c for c in found if not any(c[0] < end and start < c[1] for start, end in spans)]
    return sorted(found)


def apply(text, made):
    parts, at = [], 0
    for start, end, new in made:
        if start >= at:
            parts += [text[at:start], new]
            at = end
    return "".join(parts) + text[at:]


def respelled_text(path, text):
    """A file's text in US spelling."""
    spans = staying(path, text)
    return text if spans is None else apply(text, changes(text, spans))


def respelled_bytes(path, data):
    """A file's bytes in US spelling: as they are where they are no text."""
    if b"\0" in data:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    made = respelled_text(path, text)
    return data if made == text else made.encode("utf-8")


def respelled_name(path):
    """A file's path in US spelling. What keeps a file's text does not keep
    its name."""
    spans = [m.span() for pattern, _ in exceptions_of(path) if pattern is not None for m in pattern.finditer(path)]
    return path if path.startswith("tools/spelling/") else apply(path, changes(path, spans))


# ---- The files -------------------------------------------------------------


def git(*arguments, where="."):
    done = subprocess.run(["git", "-C", where, *arguments], stdout=subprocess.PIPE, check=True)
    return done.stdout.decode("utf-8", "surrogateescape")


def refuse(message):
    """Ends the program for a mistake in its arguments, as argparse does."""
    print(f"us.py: {message}", file=sys.stderr)
    raise SystemExit(2)


@functools.lru_cache(maxsize=None)
def top_of(folder):
    done = subprocess.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    return done.stdout.decode("utf-8", "surrogateescape").rstrip("\n") if done.returncode == 0 else None


def repository(path):
    """The top folder of the repository a path is in, or none."""
    path = resolved(path)
    return top_of(path if os.path.isdir(path) else os.path.dirname(path))


def resolved(path):
    """A path with the links in its folders followed, and its own where it is
    a folder's: as git gives the repository's."""
    path = os.path.abspath(path)
    if os.path.isdir(path):
        return os.path.realpath(path)
    return os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))


def listed(paths):
    """The files git tracks or does not ignore, of these paths or all."""
    names = git("--literal-pathspecs", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--full-name", "--", *paths).split("\0")
    return sorted({n for n in names if n and (os.path.isfile(n) or os.path.islink(n))})


def refuse_clashes(pairs):
    """Ends the program where two files would have one name."""
    taken = {}
    for old, new in pairs:
        if new in taken or os.path.lexists(new) and new.lower() != old.lower():
            raise SystemExit(f"us.py: {old} would become {new}, which there is already")
        taken[new] = old


def rename(pairs):
    tracked = set(git("ls-files", "-z").split("\0"))
    for old, new in pairs:
        os.makedirs(os.path.dirname(new) or ".", exist_ok=True)
        if old in tracked:
            git("mv", "--", old, new)
        else:
            os.rename(old, new)
        if os.path.dirname(old):
            # And each above it, up to one that holds something.
            try:
                os.removedirs(os.path.dirname(old))
            except OSError:
                pass


def visit(path, write):
    """Respells a file where it is, or, not to write, only lists what is to
    be: (whether it changes, the lines to print)."""
    with open(path, "rb") as file:
        data = file.read()
    made = respelled_bytes(path, data)
    if made == data:
        return False, []
    if write:
        with open(path, "wb") as file:
            file.write(made)
        return True, []
    text = data.decode("utf-8")
    return True, [f"{path}:{text.count(chr(10), 0, start) + 1}: '{text[start:end]}' is '{new}' in US spelling"
                  for start, end, new in changes(text, staying(path, text))]


def visit_all(files, write):
    """visit for each file, in their order; several processes where there
    are many, as most of the time is opening them."""
    if len(files) < 200:
        return [visit(f, write) for f in files]
    with concurrent.futures.ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        return list(pool.map(visit, files, itertools.repeat(write), chunksize=50))


def main():
    parser = argparse.ArgumentParser(description="US spelling (the module's doc says what it does)")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--check", action="store_true", help="list the British spellings left; exit 1 if there is one")
    what.add_argument("--write", action="store_true", help="respell the files, and rename them")
    what.add_argument("--names", action="store_true", help="list the files to rename")
    parser.add_argument("paths", nargs="*")
    arguments = parser.parse_args()

    for path in arguments.paths:
        if not os.path.lexists(path):
            refuse(f"there is no file or folder {path}")

    # From here on, paths are the repository's.
    top = None
    for path in arguments.paths or ["."]:
        own = repository(path)
        if own is None:
            refuse(f"{path} is in no repository")
        if top is not None and own != top:
            refuse(f"{path} is of another repository than {arguments.paths[0]}")
        top = own
    paths = [os.path.relpath(resolved(p), top).replace(os.sep, "/") for p in arguments.paths]
    os.chdir(top)
    files = listed(paths)
    for given, path in zip(arguments.paths, paths):
        if path != "." and not any(f == path or f.startswith(path + "/") for f in files):
            print(f"us.py: {given} has no file that git tracks or does not ignore", file=sys.stderr)
    names = [(f, respelled_name(f)) for f in files]
    names = [(old, new) for old, new in names if old != new]
    if arguments.names:
        for old, new in names:
            print(f"{old}\t{new}")
        return 0

    if arguments.write:
        refuse_clashes(names)
    # A link's text is that of what it goes to.
    visited = visit_all([f for f in files if not os.path.islink(f)], arguments.write)
    lines = [line for _, lines in visited for line in lines]
    for line in lines:
        print(line)

    if arguments.write:
        rename(names)
        print(f"{sum(changed for changed, _ in visited)} files respelled, {len(names)} renamed")
        return 0
    for old, new in names:
        print(f"{old}: the file is '{new}' in US spelling")
    if lines or names:
        print(f"{len(lines)} words and {len(names)} file names left (tools/spelling/us.py --write; EXCEPTIONS there lists what stays)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
