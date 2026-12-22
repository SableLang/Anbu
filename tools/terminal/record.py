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

The screens are tmux's, not Anbu's: the bytes up to each mark are written to
a pane of the same size and read back with capture-pane, so that the tests
compare two terminals that share no code. --screens makes only them again,
from the recordings there are.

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
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

COLUMNS, ROWS = 60, 16
QUIET = 0.5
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
        ("mark", "coloured and numbered"),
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


def drain(fd, written, quiet=QUIET, most=15.0):
    # What the program writes until it has been quiet for a while; whether
    # it is still there.
    began = time.monotonic()
    last = began
    while time.monotonic() - began < most:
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
    return True


def record(name):
    # A session's bytes, and the places marked in them.
    command, steps = SESSIONS[name]
    home = tempfile.mkdtemp(prefix="anbu-", dir=os.environ.get("TMPDIR"))
    sleeping = None
    child = None
    written = bytearray()
    marks = []
    env = environment(home)
    try:
        work = furnish(home)
        if name == "htop":
            sleeping = subprocess.Popen(["/bin/sleep", "600"], env=env, cwd=work)
            command = [part.replace("{sleep}", str(sleeping.pid)) for part in command]
        child, fd = pty.fork()
        if child == 0:
            os.chdir(work)
            os.execvpe(command[0], command, env)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLUMNS, 0, 0))
        drain(fd, written, quiet=1.0)
        for step in steps:
            if isinstance(step, tuple):
                marks.append((len(written), step[1]))
                continue
            os.write(fd, step.encode("utf-8"))
            if not drain(fd, written):
                break
        marks.append((len(written), "after it ended"))
    finally:
        if child:
            try:
                os.kill(child, signal.SIGHUP)
            except ProcessLookupError:
                pass
            os.waitpid(child, 0)
        if name == "tmux":
            subprocess.run(["tmux", "-L", "anbu-record", "kill-server"], env=env, stderr=subprocess.DEVNULL)
        if sleeping:
            sleeping.kill()
            sleeping.wait()
        shutil.rmtree(home, ignore_errors=True)
    return bytes(written), marks


def screens(path, marks):
    # The screens tmux makes of a recording's bytes up to each mark.
    home = tempfile.mkdtemp(prefix="anbu-", dir=os.environ.get("TMPDIR"))
    env = environment(home)
    tmux = ["tmux", "-u", "-L", "anbu-oracle", "-f", "/dev/null"]
    made = []
    try:
        for at, what in marks:
            # `sleep` holds the pane, whose terminal translates and echoes
            # nothing; the size is the screen's, with no status line.
            ready = os.path.join(home, "ready")
            show = f"stty raw -echo; head -c {at} '{path}'; touch '{ready}'; sleep 60"
            subprocess.run([*tmux, "new-session", "-d", "-x", str(COLUMNS), "-y", str(ROWS), "sh", "-c",
                            f"while [ ! -e '{home}/go' ]; do sleep 0.05; done; {show}"], env=env, check=True)
            subprocess.run([*tmux, "set", "-g", "status", "off"], env=env, check=True)
            subprocess.run([*tmux, "resize-window", "-x", str(COLUMNS), "-y", str(ROWS)], env=env, check=True)
            open(os.path.join(home, "go"), "w").close()
            while not os.path.exists(ready):
                time.sleep(0.05)
            time.sleep(0.3)
            text = subprocess.run([*tmux, "capture-pane", "-p"], env=env, check=True, capture_output=True).stdout.decode()
            place = subprocess.run([*tmux, "display-message", "-p", "#{cursor_y} #{cursor_x}"], env=env, check=True, capture_output=True).stdout.decode().strip()
            rows = [row.rstrip() for row in text.split("\n")[:ROWS]]
            rows += [""] * (ROWS - len(rows))
            made.append(f"== {at} {place} {what}\n" + "\n".join(rows) + "\n")
            subprocess.run([*tmux, "kill-server"], env=env)
            os.remove(ready)
            os.remove(os.path.join(home, "go"))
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


def main():
    reader = argparse.ArgumentParser(description="Record sessions of real programs for TerminalScreen's tests.")
    reader.add_argument("names", nargs="*", metavar="program", help="which to record: " + ", ".join(SESSIONS))
    reader.add_argument("--out", default=os.path.join(ROOT, "tests", "Terminal", "recordings"))
    reader.add_argument("--screens", action="store_true", help="only the screens again, of the recordings there are")
    asked = reader.parse_args()
    for name in asked.names or SESSIONS:
        if name not in SESSIONS:
            sys.exit(f"no session of '{name}'")
        path = os.path.join(os.path.abspath(asked.out), name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if asked.screens:
            marks = marks_in(path + ".screens")
        else:
            written, marks = record(name)
            with open(path + ".vt", "wb") as file:
                file.write(written)
        text = screens(path + ".vt", marks)
        with open(path + ".screens", "w", encoding="utf-8") as file:
            file.write(text)
        print(f"{name}: {os.path.getsize(path + '.vt')} bytes, {len(marks)} screens")


if __name__ == "__main__":
    main()
