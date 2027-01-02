"""tools/terminal/record.py over stand-ins for the programs it records."""

import contextlib
import importlib.util
import io
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
RECORDINGS = ROOT / "tests" / "Terminal" / "recordings"

if os.name != "nt":
    # It drives a pseudo-terminal, which Windows' Python has no module for.
    SPEC = importlib.util.spec_from_file_location("record", ROOT / "tools" / "terminal" / "record.py")
    record = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(record)


@unittest.skipIf(os.name == "nt", "the script runs on Linux and macOS")
class Record(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)
        self.out = self.root / "out"
        self.out.mkdir()
        self.old = {"less.vt": b"old bytes", "less.screens": b"== 9 0 0 old\n", "VERSIONS": b"less.vt\told\nvim.vt\tother\n"}
        for name, data in self.old.items():
            (self.out / name).write_bytes(data)
        self.temporary = self.root / "tmp"
        self.temporary.mkdir()
        # Programs of its own, before those of the system.
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.program("tmux", "echo tmux 0.1")
        for patch in (mock.patch.object(record, "PATHS", f"{self.bin}:/usr/bin:/bin"), 
                      mock.patch.object(tempfile, "tempdir", str(self.temporary))):
            patch.start()
            self.addCleanup(patch.stop)

    def program(self, name, script):
        (self.bin / name).write_text(f"#!/bin/sh\n{script}\n")
        (self.bin / name).chmod(0o755)

    def session(self, script, steps, name="stand-in"):
        """Has `less` be a session of this program, typed at so."""
        self.program(name, f'if [ "$1" = --version ]; then echo {name} 1.2; echo more; exit; fi\n{script}')
        patch = mock.patch.dict(record.SESSIONS, {"less": ([name], steps)})
        patch.start()
        self.addCleanup(patch.stop)

    def main(self, *arguments):
        with mock.patch.object(sys, "argv", ["record.py", "--out", str(self.out), *arguments]), contextlib.redirect_stdout(io.StringIO()):
            record.main()

    def held(self):
        return {path.name: path.read_bytes() for path in self.out.iterdir()}

    def assertStopped(self, *said, arguments=("less",)):
        with self.assertRaises(SystemExit) as end:
            self.main(*arguments)
        for text in said:
            self.assertIn(text, str(end.exception))
        self.assertEqual(self.held(), self.old)
        self.assertEqual(list(self.temporary.iterdir()), [], "its folder is removed")

    def test_a_session_that_ends_early_changes_nothing(self):
        self.session("read a; echo bye", ["x\r", ("mark", "the end"), "never\r"])
        self.assertStopped("after 1 of 3 steps", "the mark 'the end'", "'never\\r'")

    def test_a_program_that_stays_after_its_last_step_changes_nothing(self):
        self.session("echo ready; read a; echo got $a; exec sleep 100", ["q\r", ("mark", "the end")])
        self.assertStopped("still there after its last step, 'q\\r'", "got q")

    def test_a_program_starts_in_a_terminal_of_the_size(self):
        self.session("stty size; read a", ["q\r"])
        self.assertIn(b"16 60", record.record("less")[0])

    def test_how_long_it_waits_is_what_it_is_set_to(self):
        ours, others = os.pipe()
        self.addCleanup(os.close, ours)
        self.addCleanup(os.close, others)
        began = time.monotonic()
        with mock.patch.object(record, "QUIET", 30), mock.patch.object(record, "MOST", 0.2), self.assertRaises(record.Restless):
            record.drain(ours, bytearray())
        with mock.patch.object(record, "QUIET", 0.01), mock.patch.object(record, "MOST", 30):
            self.assertTrue(record.drain(ours, bytearray()))
        self.assertLess(time.monotonic() - began, 20)

    def test_a_program_that_is_never_quiet_changes_nothing(self):
        self.session("echo ready; read a; while :; do echo x; sleep 0.05; done", ["q\r", ("mark", "settled"), "z"])
        with mock.patch.object(record, "MOST", 2):
            self.assertStopped("still writing 2 s after step 1 of 3, 'q\\r'")

    def test_a_program_that_writes_as_it_is_hung_up_or_does_not_go_is_not_waited_for(self):
        for trapped in ("echo bye; exit", ""):
            with self.subTest(trapped):
                self.session(f"trap '{trapped}' HUP; echo ready; read a; i=0; while [ $i -lt 300 ]; do sleep 0.2; i=$((i + 1)); done", ["q\r"])
                began = time.monotonic()
                self.assertStopped("still there after its last step")
                self.assertLess(time.monotonic() - began, 30)

    def test_what_htop_shows_is_no_child_of_the_script(self):
        number = record.orphan(["/bin/sleep", "600"], {"PATH": "/usr/bin:/bin"}, str(self.root))
        self.addCleanup(os.kill, number, signal.SIGKILL)
        parent = int(subprocess.run(["ps", "-o", "ppid=", "-p", str(number)], stdout=subprocess.PIPE, check=True).stdout)
        above = os.getpid()
        while above > 1:
            self.assertNotEqual(parent, above)
            above = int(subprocess.run(["ps", "-o", "ppid=", "-p", str(above)], stdout=subprocess.PIPE, check=True).stdout)

    def test_a_program_slow_to_end_has_ended(self):
        self.session("read a; sleep 0.5; echo bye", ["q\r"])
        written, marks = record.record("less")
        self.assertIn(b"bye", written)
        self.assertEqual(marks, [(len(written), "after it ended")])

    def test_screens_of_no_recording_or_a_short_one_change_nothing(self):
        for name, files, said in (
            ("no recording", {"less.screens": self.old["less.screens"]}, "less.vt is not there"),
            ("no screens", {"less.vt": self.old["less.vt"]}, "less.screens is not there"),
            ("a short one", {"less.vt": b"old", "less.screens": self.old["less.screens"]}, "less.vt has 3 bytes, and the mark 'old' is at 9"),
        ):
            with self.subTest(name), mock.patch.object(record, "screens", side_effect=AssertionError("it started")):
                for path in self.out.iterdir():
                    path.unlink()
                for file, data in files.items():
                    (self.out / file).write_bytes(data)
                self.old = files
                self.assertStopped(said, arguments=("--screens", "less"))
        self.out = self.root / "nowhere"
        with self.assertRaises(SystemExit):
            self.main("--screens", "less")
        self.assertFalse(self.out.exists())

    def test_a_program_that_is_not_there_is_named_before_anything_starts(self):
        for name, folder in (("no-such-program", self.bin), ("tmux", self.temporary)):
            with self.subTest(name), mock.patch.dict(record.SESSIONS, {"less": ([name], [])}), \
                    mock.patch.object(record, "PATHS", str(folder)), \
                    mock.patch.object(record, "record", side_effect=AssertionError("it started")):
                self.assertStopped(name + " is not in ")

    def test_what_a_session_runs_in_its_program_is_looked_for_too(self):
        for name in ("zsh", "less"):
            with self.subTest(name), mock.patch.object(record, "PATHS", str(self.bin)), mock.patch.object(record, "record", side_effect=AssertionError("it started")):
                self.assertStopped(name + " is not in ", arguments=("tmux",))
                self.program(name, "true")

    def test_help_names_the_folder_and_the_programs_it_takes_by_itself(self):
        said = io.StringIO()
        with mock.patch.object(sys, "argv", ["record.py", "--help"]), contextlib.redirect_stdout(said), self.assertRaises(SystemExit):
            record.main()
        said = "".join(said.getvalue().split())
        self.assertIn("thefoldertowrite,overtherecordingsthere(default:" + str(RECORDINGS).replace(" ", ""), said)
        self.assertIn("(default:all)", said)

    def test_a_session_there_is_not_is_told_with_those_there_are(self):
        said = io.StringIO()
        with contextlib.redirect_stderr(said), self.assertRaises(SystemExit) as end:
            self.main("emacs")
        self.assertEqual(end.exception.code, 2)
        self.assertIn("no session of 'emacs': there are shell, vim, less, htop, tmux", said.getvalue())

    def test_a_program_that_ends_at_once_is_reported_with_what_it_wrote(self):
        self.session("echo cannot open the thing; exit 3", ["x"])
        self.assertStopped("ended at once", "cannot open the thing")

    def test_a_child_that_cannot_start_leaves_the_parent_alone(self):
        with mock.patch.dict(record.SESSIONS, {"less": (["/nowhere/less"], ["x"])}), self.assertRaises(record.Ended) as end:
            record.record("less")
        self.assertIn("/nowhere/less: No such file or directory", str(end.exception))

    def test_the_files_are_put_in_place_together(self):
        self.session("read a; echo $a", ["x\r"])
        with mock.patch.object(record, "screens", side_effect=FileNotFoundError("tmux")):
            with self.assertRaises(FileNotFoundError):
                self.main("less")
        self.assertEqual(self.held(), self.old)
        self.assertEqual(list(self.temporary.iterdir()), [])
        with mock.patch.object(record, "screens", lambda path, marks: f"{pathlib.Path(path).read_bytes()!r} {marks}"):
            self.main("less")
        held = self.held()
        self.assertEqual(sorted(held), sorted(self.old))
        self.assertIn(repr(held["less.vt"]), held["less.screens"].decode())
        self.assertEqual(held["VERSIONS"].decode(), "less.screens\ttmux 0.1\nless.vt\tstand-in 1.2\nvim.vt\tother\n")

    def test_a_tmux_that_ends_or_makes_no_screen_changes_nothing(self):
        for there, said in (("exit 1", "tmux ended before it had made the screen 'old'"), ("exit 0", "tmux has not made the screen 'old' in 0.3 s")):
            with self.subTest(there), mock.patch.object(record, "SCREEN_MADE", 0.3):
                self.program("tmux", f'case "$*" in *has-session*) {there};; esac; echo tmux 0.1')
                self.assertStopped(said, arguments=("--screens", "less"))

    def test_the_screens_alone_leave_the_recording_and_its_version(self):
        with mock.patch.object(record, "screens", lambda path, marks: f"{marks}"):
            self.main("--screens", "less")
        self.assertEqual(self.held(), {
            "less.vt": b"old bytes", "less.screens": b"[(9, 'old')]", "VERSIONS": b"less.screens\ttmux 0.1\nless.vt\told\nvim.vt\tother\n",
        })

    def test_a_path_may_hold_any_character(self):
        folder = self.root / "it's a \"$folder\""
        folder.mkdir()
        (folder / "a.vt").write_bytes(b"recorded bytes")
        (folder / "go").touch()
        line = record.shown(str(folder / "a.vt"), 8, str(folder / "ready"), str(folder / "go"))
        done = subprocess.run(["sh", "-c", line], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
        self.assertEqual(done.stdout, b"recorded")
        self.assertTrue((folder / "ready").exists())

    def test_the_socket_of_tmux_has_a_path_the_system_takes(self):
        deep = self.root / ("d" * 90)
        deep.mkdir()
        with mock.patch.object(tempfile, "tempdir", str(deep)):
            made = record.temporary()
        os.rmdir(made)
        self.assertLessEqual(len(os.path.realpath(made) + f"/tmux-{os.getuid()}/anbu-oracle"), record.SOCKET_PATH)


class Committed(unittest.TestCase):
    def test_every_recording_says_what_made_it(self):
        rows = [line.split("\t") for line in (RECORDINGS / "VERSIONS").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([row[0] for row in rows], sorted(path.name for path in RECORDINGS.iterdir() if path.name != "VERSIONS"))
        self.assertTrue(all(len(row) == 2 and row[1] for row in rows))


if __name__ == "__main__":
    unittest.main()
