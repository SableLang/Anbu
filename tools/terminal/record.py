#!/usr/bin/env python3
"""Record sessions of real programs for TerminalScreen's tests (#550).

    python3 -I tools/terminal/record.py [shell vim less htop tmux]
    python3 -I tools/terminal/record.py --out /some/dir vim
    python3 -I tools/terminal/record.py --screens [vim ...]

Each program is run in a pseudo-terminal of 60 columns by 16 rows under
TERM=xterm-256color, typed at as SESSIONS below says, and what it writes is
kept byte for byte. What it writes, under <out> (default
tests/Terminal/recordings):

    <name>.vt        the bytes the program wrote
    <name>.screens   the screens those bytes make at the places SESSIONS
                     marks, as text: for each,
                       == <bytes fed> <cursor row> <cursor column> <what>
                     and then 16 lines, the rows, their trailing blanks off
    VERSIONS         for each of these files, what made it: the version the
                     recorded program gives of itself, and of the tmux that
                     made the screens

The screens are tmux's, not Anbu's: the bytes up to each mark are written to
a pane of the same size and read back with capture-pane, so that the tests
compare two terminals that share no code. --screens makes only them again,
from the recordings there are. A recording and its screens are put in place
together, once both are made; a program that is not there, that ends at once or
that ends before its last step stops the script, and what was there stays.

Nothing of whoever runs it is recorded: a program has an environment of its
own with none of the caller's variables, a home and a working directory made
for it under a temporary directory and removed after, no start-up files, and
a prompt with no name in it. htop is shown one process, a sleep started here,
by its number and command, with no meters and no user column; tmux has a
server and a socket of its own, which is all that is killed, and no host name
in its status line. Even so, READ A RECORDING IN FULL BEFORE COMMITTING IT.

A session's bytes differ a little from one run to the next (process numbers,
how a program cuts its writes), so a new recording is a change to read, not
to expect. Needs zsh, vim, less, htop and tmux; Python 3's standard library
only.
"""

import argparse
import fcntl
import os
import pty
import select
import shlex
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

COLUMNS, ROWS = 60, 16
# How long a program is quiet, in seconds, once it has done what was asked,
# and once it has started.
QUIET = 0.5
STARTED = 1.0
# How long it may write without being so.
MOST = 15.0
# And how long tmux may take to make a screen.
SCREEN_MADE = 60
# The longest path a socket may have: 104 bytes on macOS and 108 on Linux,
# with the zero that ends it.
SOCKET_PATH = 103
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATHS = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

# What the programs are shown.
POEM = "".join(f"line {n:2}: {text}\n" for n, text in enumerate(
    ["the quick brown fox", "jumps over", "the lazy dog", "", "日本語 and é", "a tab\there"]
    + [f"filler number {n}" for n in range(7, 41)], 1))
CODE = '#include <stdio.h>\n\nint main(void) {\n\t// say it\n\tprintf("hello %d\\n", 42);\n\treturn 0;\n}\n'

HTOPRC = """htop_version=3.4.1
config_reader_min_version=3
fields=0 2 1
hide_kernel_threads=1
hide_userland_threads=1
shadow_other_users=0
show_program_path=1
header_margin=1
enable_mouse=1
delay=1000
header_layout=two_50_50
column_meters_0=Blank
column_meter_modes_0=2
column_meters_1=Blank
column_meter_modes_1=2
tree_view=0
sort_key=0
sort_direction=1
screen:Main=PID STATE Command
.sort_key=PID
.tree_view=0
"""

TMUXCONF = """set -g status-right ''
set -g default-command 'zsh -f'
set -g default-terminal 'tmux-256color'
set -g automatic-rename off
set -g set-titles off
set -g escape-time 0
"""

# A session: the command, and what is done to it. A string is typed, and
# what it brings waited for; ("mark", what) marks the screen as it is.
SESSIONS = {
    "shell": (["zsh", "-f"], [
        "ls -1F\r",
        "echo one two three | tr ' ' '\\n'\r",
        ("mark", "a listing and a pipe"),
        "print -P '%F{green}green%f %B%F{208}bold orange%f%b %U%Kunderlined%k%u'\r",
        "echo 日本語 e\u0301 done\r",
        "echo a line long enough that it is wrapped by the shell",
        " at the right edge",
        ("mark", "a wrapped command being typed"),
        "\x01", "\x0b", "ech", "\t", "echo corrected\x1b[D\x1b[D\x7f\x7f",
        ("mark", "the command edited"),
        "\x15for n in 1 2 3 4 5 6 7 8 9; do echo row $n; done\r",
        ("mark", "scrolled"),
        "clear\r",
        ("mark", "cleared"),
        "exit\r",
    ]),
    "vim": (["vim", "-u", "NONE", "-i", "NONE", "-N", "-n", "--cmd", "set ruler showcmd ttimeout ttimeoutlen=10", "hello.c"], [
        ("mark", "the file opened"),
        ":syntax on\r", ":set number hlsearch\r",
        ("mark", "colored and numbered"),
        "/printf\r",
        "o\tputs(\"new\");\x1b",
        ("mark", "a line put in"),
        "ggdd",
        ("mark", "the first line deleted"),
        ":vsplit poem.txt\r", "\x04",
        ("mark", "two windows, one scrolled"),
        "ix\x1b", "V", "jj",
        ("mark", "lines selected"),
        "\x1b:qa!\r",
    ]),
    "less": (["less", "poem.txt"], [
        ("mark", "the first page"),
        "jjj",
        ("mark", "three lines on"),
        "k",
        ("mark", "one back"),
        "/filler number 2\r",
        ("mark", "a match shown"),
        "G",
        ("mark", "the end"),
        "g",
        ("mark", "the start again"),
        "q",
    ]),
    "htop": (["htop", "-p", "{sleep}"], [
        ("mark", "one process"),
        "\x1bOR", "slee",
        ("mark", "a search found"),
        "\x1b",
        "t",
        ("mark", "as a tree"),
        "q",
    ]),
    "tmux": (["tmux", "-u", "-L", "anbu-record", "-f", "tmux.conf", "new-session"], [
        "echo left; ls\r",
        ("mark", "one pane"),
        "\x02%",
        "echo right\r",
        ("mark", "two panes"),
        "\x02\"",
        "for n in 1 2 3 4 5 6 7 8; do echo row $n; done\r",
        ("mark", "three panes, one scrolled"),
        "\x02o", "less poem.txt\r",
        ("mark", "a program in a pane"),
        "\x02[", "\x1b[A\x1b[A",
        ("mark", "copy mode"),
        "q", "q",
        "\x02d",
    ]),
}

# What a session runs beside its own program.
ALSO = {"tmux": ["zsh", "less"]}

# What each program is asked for its version, whose first line is kept.
VERSION_OPTIONS = {"tmux": "-V"}


class Ended(Exception):
    """A program that ended before all was typed at it."""


class Restless(Exception):
    """A program that went on writing."""


def temporary():
    # A folder of the script's own, near enough to the root that tmux's
    # socket in it has a path the system takes.
    folder = os.path.realpath(tempfile.gettempdir())
    socket = os.path.join(folder, "anbu-12345678", f"tmux-{os.getuid()}", "anbu-oracle")
    return tempfile.mkdtemp(prefix="anbu-", dir=folder if len(os.fsencode(socket)) <= SOCKET_PATH else "/tmp")


def found(program):
    # Where a program is, on the path the sessions have; it ends the script
    # where there is none.
    place = shutil.which(program, path=PATHS)
    if place is None:
        sys.exit(f"{program} is not in {PATHS}: nothing was recorded")
    return place


def version(program):
    # The first line of what a program says of its version.
    done = subprocess.run([found(program), VERSION_OPTIONS.get(program, "--version")], env={"PATH": PATHS, "LC_ALL": "C"},
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    lines = done.stdout.decode("utf-8", errors="replace").strip().splitlines()
    return lines[0].strip() if done.returncode == 0 and lines else "unknown"


def environment(home):
    # What a program is given, and all it is given.
    return {
        "TERM": "xterm-256color", "HOME": home, "ZDOTDIR": home, "TMPDIR": home, "TMUX_TMPDIR": home,
        "PATH": PATHS, "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8", "SHELL": "/bin/zsh",
        "PS1": "$ ", "PROMPT": "$ ", "HTOPRC": os.path.join(home, "htoprc"),
        "LESSHISTFILE": "-", "CLICOLOR": "1", "COLUMNS": str(COLUMNS), "LINES": str(ROWS),
    }


def furnish(home):
    # The files the programs are shown, in the directory they run in.
    work = os.path.join(home, "work")
    os.makedirs(os.path.join(work, "bin"))
    for name, text in [("poem.txt", POEM), ("hello.c", CODE), ("tmux.conf", TMUXCONF)]:
        with open(os.path.join(work, name), "w", encoding="utf-8") as file:
            file.write(text)
    with open(os.path.join(home, "htoprc"), "w", encoding="utf-8") as file:
        file.write(HTOPRC)
    return work


def drain(fd, written, quiet=None):
    # What the program writes until it has been quiet for a while; whether
    # it is still there. `Restless` where it is never quiet.
    quiet = QUIET if quiet is None else quiet
    began = time.monotonic()
    last = began
    while time.monotonic() - began < MOST:
        ready, _, _ = select.select([fd], [], [], 0.05)
        if ready:
            try:
                data = os.read(fd, 65536)
            except OSError:
                return False
            if not data:
                return False
            written += data
            last = time.monotonic()
        elif time.monotonic() - last > quiet:
            return True
    raise Restless


def orphan(command, env, folder):
    # Starts a program whose parent is gone, so that a tree of processes does
    # not show who runs this; its number.
    line = shlex.join(command) + " >/dev/null 2>&1 & echo $!"
    return int(subprocess.run(["/bin/sh", "-c", line], env=env, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, check=True).stdout)


def reap(child, most=2.0):
    # Waits for a program that was hung up, and kills one that does not go.
    until = time.monotonic() + most
    while os.waitpid(child, os.WNOHANG) == (0, 0):
        if time.monotonic() > until:
            os.kill(child, signal.SIGKILL)
            os.waitpid(child, 0)
            return
        time.sleep(0.02)


def record(name):
    # A session's bytes, and the places marked in them; `Ended` where the
    # program did not take all of it.
    command, steps = SESSIONS[name]
    home = temporary()
    sleeping = None
    child = None
    written = bytearray()
    marks = []
    env = environment(home)
    asked = "it started"
    try:
        work = furnish(home)
        if name == "htop":
            sleeping = orphan(["/bin/sleep", "600"], env, work)
            command = [part.replace("{sleep}", str(sleeping)) for part in command]
        child, fd = pty.fork()
        if child == 0:
            # Whatever fails here, the child never runs the parent's code.
            try:
                fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLUMNS, 0, 0))
                os.chdir(work)
                os.execvpe(command[0], command, env)
            except OSError as error:
                os.write(2, f"{command[0]}: {error.strerror}".encode("utf-8"))
            finally:
                os._exit(127)
        there = drain(fd, written, quiet=STARTED)
        if not there:
            raise Ended(f"{command[0]} ended at once, having written:\n{written.decode('utf-8', errors='replace')}")
        for index, step in enumerate(steps):
            if isinstance(step, tuple):
                marks.append((len(written), step[1]))
                continue
            left = steps[index + 1:]
            asked = f"step {index + 1} of {len(steps)}, {step!r}"
            try:
                os.write(fd, step.encode("utf-8"))
            except OSError:
                left = steps[index:]
            there = drain(fd, written)
            if not there and left:
                raise Ended(f"{command[0]} ended after {index + 1} of {len(steps)} steps; what was left: "
                            + ", ".join(f"the mark '{step[1]}'" if isinstance(step, tuple) else repr(step) for step in left))
        # One that is slow to go is given a while more.
        if there and drain(fd, written, quiet=QUIET * 5):
            last = next((repr(step) for step in reversed(steps) if not isinstance(step, tuple)), "no step")
            raise Ended(f"{command[0]} is still there after its last step, {last}, having written at the end:\n"
                        + written[-400:].decode("utf-8", errors="replace"))
        marks.append((len(written), "after it ended"))
    except Restless:
        raise Ended(f"{command[0]} was still writing {MOST:g} s after {asked}") from None
    finally:
        if child:
            try:
                os.kill(child, signal.SIGHUP)
            except ProcessLookupError:
                pass
            # Output nobody reads holds a program that is ending on macOS.
            os.close(fd)
            reap(child)
        if name == "tmux":
            subprocess.run(["tmux", "-L", "anbu-record", "kill-server"], env=env, stderr=subprocess.DEVNULL)
        if sleeping:
            os.kill(sleeping, signal.SIGKILL)
        shutil.rmtree(home, ignore_errors=True)
    return bytes(written), marks


def shown(path, at, ready, go):
    # The line for `sh` that writes a recording's first bytes once it is
    # told to, and says when it has.
    path, ready, go = (shlex.quote(name) for name in (path, ready, go))
    return f"while [ ! -e {go} ]; do sleep 0.05; done; stty raw -echo; head -c {at} {path}; touch {ready}"


def screens(path, marks):
    # The screens tmux makes of a recording's bytes up to each mark.
    home = temporary()
    env = environment(home)
    tmux = ["tmux", "-u", "-L", "anbu-oracle", "-f", "/dev/null"]
    made = []
    try:
        for at, what in marks:
            # `sleep` holds the pane, whose terminal translates and echoes
            # nothing; the size is the screen's, with no status line.
            ready, go = os.path.join(home, "ready"), os.path.join(home, "go")
            subprocess.run([*tmux, "new-session", "-d", "-x", str(COLUMNS), "-y", str(ROWS), "sh", "-c",
                            shown(path, at, ready, go) + "; sleep 60"], env=env, check=True)
            subprocess.run([*tmux, "set", "-g", "status", "off"], env=env, check=True)
            subprocess.run([*tmux, "resize-window", "-x", str(COLUMNS), "-y", str(ROWS)], env=env, check=True)
            open(go, "w").close()
            until = time.monotonic() + SCREEN_MADE
            while not os.path.exists(ready):
                if subprocess.run([*tmux, "has-session"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
                    sys.exit(f"tmux ended before it had made the screen '{what}'")
                if time.monotonic() > until:
                    sys.exit(f"tmux has not made the screen '{what}' in {SCREEN_MADE} s")
                time.sleep(0.05)
            time.sleep(0.3)
            text = subprocess.run([*tmux, "capture-pane", "-p"], env=env, check=True, capture_output=True).stdout.decode()
            place = subprocess.run([*tmux, "display-message", "-p", "#{cursor_y} #{cursor_x}"], env=env, check=True, capture_output=True).stdout.decode().strip()
            rows = [row.rstrip() for row in text.split("\n")[:ROWS]]
            rows += [""] * (ROWS - len(rows))
            made.append(f"== {at} {place} {what}\n" + "\n".join(rows) + "\n")
            subprocess.run([*tmux, "kill-server"], env=env)
            os.remove(ready)
            os.remove(go)
            time.sleep(0.1)
    finally:
        subprocess.run([*tmux, "kill-server"], env=env, stderr=subprocess.DEVNULL)
        shutil.rmtree(home, ignore_errors=True)
    return "".join(made)


def marks_in(path):
    # The places a recording's screens name.
    marks = []
    with open(path, encoding="utf-8") as file:
        for line in file:
            if line.startswith("== "):
                _, at, _, _, what = line.rstrip("\n").split(" ", 4)
                marks.append((int(at), what))
    return marks


def check_recording(path):
    # Ends the script where there are no screens to make again of a recording.
    for ending in (".vt", ".screens"):
        if not os.path.isfile(path + ending):
            sys.exit(f"{path}{ending} is not there: --screens makes the screens again of a recording there is")
    size = os.path.getsize(path + ".vt")
    for at, what in marks_in(path + ".screens"):
        if at > size:
            sys.exit(f"{path}.vt has {size} bytes, and the mark '{what}' is at {at}: the recording is not the one its screens are of")


def versions_in(folder):
    # What VERSIONS says of each file, by its name.
    path = os.path.join(folder, "VERSIONS")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as file:
        return dict(line.rstrip("\n").split("\t", 1) for line in file)


def put(folder, files):
    # Writes files, by their names, all beside their places before the first
    # of them takes its own.
    for name, data in files.items():
        with open(os.path.join(folder, name + ".part"), "wb") as file:
            file.write(data)
    for name in files:
        os.replace(os.path.join(folder, name + ".part"), os.path.join(folder, name))


def main():
    reader = argparse.ArgumentParser(description="Record sessions of real programs for TerminalScreen's tests.")
    reader.add_argument("names", nargs="*", metavar="program", help="which to record: " + ", ".join(SESSIONS) + " (default: all)")
    reader.add_argument("--out", default=os.path.join(ROOT, "tests", "Terminal", "recordings"),
                        help="the folder to write, over the recordings there (default: %(default)s)")
    reader.add_argument("--screens", action="store_true", help="only the screens again, of the recordings there are")
    asked = reader.parse_args()
    names = asked.names or list(SESSIONS)
    for name in names:
        if name not in SESSIONS:
            reader.error(f"no session of '{name}': there are {', '.join(SESSIONS)}")
    for program in ["tmux"] + ([] if asked.screens else [program for name in names for program in (SESSIONS[name][0][0], *ALSO.get(name, []))]):
        found(program)
    folder = os.path.abspath(asked.out)
    if asked.screens:
        for name in names:
            check_recording(os.path.join(folder, name))
    else:
        os.makedirs(folder, exist_ok=True)
    oracle = version("tmux")
    for name in names:
        path = os.path.join(folder, name)
        versions = versions_in(folder)
        files = {}
        if asked.screens:
            marks = marks_in(path + ".screens")
            text = screens(path + ".vt", marks)
        else:
            try:
                written, marks = record(name)
            except Ended as why:
                sys.exit(f"{name}: {why}\nthe recording that was there is as it was")
            # tmux reads them from a file, which is not in place yet.
            home = temporary()
            try:
                put(home, {name + ".vt": written})
                text = screens(os.path.join(home, name + ".vt"), marks)
            finally:
                shutil.rmtree(home, ignore_errors=True)
            files[name + ".vt"] = written
            versions[name + ".vt"] = version(SESSIONS[name][0][0])
        files[name + ".screens"] = text.encode("utf-8")
        versions[name + ".screens"] = oracle
        files["VERSIONS"] = "".join(f"{file}\t{versions[file]}\n" for file in sorted(versions)).encode("utf-8")
        put(folder, files)
        print(f"{name}: {os.path.getsize(path + '.vt')} bytes, {len(marks)} screens")


if __name__ == "__main__":
    main()
