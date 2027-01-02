"""tools/bench/report.py, run over small results, logs and targets."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "bench" / "report.py"


def bench(name, instructions=1000, allocations=0, size=0, median=1e6):
    return {"name": name, "median": median, "instructions": instructions, "allocations": allocations, "allocatedBytes": size, "retains": 0}


def result_line(name):
    return f"bench {name} ... 1.35 ms ± 0.02 ms (median 1.35 ms, 30 × 4 iterations), allocations 0 (0 B)"


KNOWN = '[[known-failure]]\nbench = "K.k"\nreason = "r"\nissue = "#1"\n'


@unittest.skipIf(sys.version_info < (3, 11), "the script needs the TOML of Python 3.11")
class BenchReportTest(unittest.TestCase):
    def report(self, results, log=(), status=0, baseline=None, targets="", more=()):
        """The report's exit status and text. Results are benchmarks, or the
        text of a file; none for no file."""
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            arguments = ["--status", str(status), "--markdown", str(root / "sum.md"), *more]
            for name, given in (("results", results), ("baseline", baseline)):
                if given is not None:
                    text = given if isinstance(given, str) else json.dumps({"benchmarks": given})
                    (root / name).write_text(text, encoding="utf-8")
                if given is not None or name == "results":
                    arguments += [f"--{name}", str(root / name)]
            (root / "log").write_text("\n".join(log), encoding="utf-8")
            (root / "targets").write_text(targets, encoding="utf-8")
            done = subprocess.run(
                [sys.executable, "-I", "-X", "utf8=0", str(SCRIPT), *arguments, "--log", str(root / "log"), "--targets", str(root / "targets")],
                capture_output=True, text=True, encoding="utf-8", env={**os.environ, "LC_ALL": "C"},
            )
            self.assertEqual(done.stderr, "")
            self.assertEqual((root / "sum.md").read_text(encoding="utf-8"), done.stdout)
            return done.returncode, done.stdout

    # ---- What failed -------------------------------------------------------

    def test_a_known_failure_hides_no_other(self):
        status, text = self.report(
            [bench("A.a")], status=1, targets=KNOWN,
            log=["bench K.k ... computed '1', and then '2'", "bench B.b ... not there", 'bench C.c(1, "x y") ... FAILED (exit status 139)', result_line("A.a")],
        )
        self.assertEqual(status, 1)
        self.assertIn("- `B.b` failed: `bench B.b ... not there`", text)
        self.assertIn('- `C.c(1, "x y")` failed', text)
        self.assertIn("- ⚠ `K.k` failed, as known", text)

    def test_a_known_failure_alone_does_not_fail_the_run(self):
        status, text = self.report([bench("A.a")], status=1, targets=KNOWN, log=["bench K.k ... computed '1", "2', and then '3'", result_line("A.a")])
        self.assertEqual(status, 0, text)

    def test_a_line_in_no_known_form_and_a_status_no_benchmark_gives_fail_the_run(self):
        status, text = self.report([bench("A.a")], status=1, targets=KNOWN, log=["bench K.k ... FAILED (exit status 1)", "bench B.b(1, 2) ... went away"])
        self.assertEqual(status, 1)
        self.assertIn("- `B.b(1, 2)` did not end in a result", text)
        status, text = self.report([bench("A.a")], status=2, targets=KNOWN, log=["bench K.k ... FAILED (exit status 1)"])
        self.assertEqual(status, 1)
        self.assertIn("exited with 2, and no benchmark says why", text)

    def test_a_benchmark_that_failed_with_no_numbers_has_a_row(self):
        log = ["bench B.b ... FAILED (exit status 139)", "bench K.k ... FAILED (exit status 139)", "bench N.n ... FAILED (exit status 139)"]
        _, text = self.report([bench("A.a")], status=1, targets=KNOWN, log=log, baseline=[bench("A.a"), bench("B.b"), bench("G.g"), bench("K.k")])
        self.assertIn("| `B.b` ❌ failed |", text)
        self.assertIn("| `G.g` (gone since master) |", text)
        self.assertIn("| `K.k` ⚠ known failure |", text)
        self.assertIn("| `N.n` ❌ failed |", text)

    def test_a_bar_in_a_name_ends_no_cell(self):
        name = 'C.c("a|b")'
        _, text = self.report([bench(name)], log=[result_line(name), 'bench C.c("d|e") ... not there'], targets="[[target]]\nbench = 'C.c(\"a|b\")'\nallocations = 0\nms = 2\n")
        self.assertEqual(text.count('| `C.c("a\\|b")` |'), 3)
        self.assertIn('| `C.c("d\\|e")` ❌ failed |', text)

    def test_each_job_has_its_row_and_its_failure(self):
        _, text = self.report(
            [{**bench("A.a"), "job": "fast"}, {**bench("A.a", instructions=2000), "job": "slow"}], status=1,
            log=[result_line("A.a [fast]"), result_line("A.a [slow]"), "bench B.b [fast] ... not there", result_line("B.b [slow]")],
        )
        self.assertIn("| `A.a [fast]` | 1,000 |", text)
        self.assertIn("| `A.a [slow]` | 2,000 |", text)
        self.assertIn("| `B.b [fast]` ❌ failed |", text)

    def test_dots_in_a_name_or_a_value_part_no_line(self):
        good, bad, other = 'C.c("x ... y")', 'C.c("z ... y")', "C.d"
        _, text = self.report(
            [bench(good)], status=1, log=[result_line(good), f"bench {bad} ... FAILED (exit status 134)", f"bench {other} ... computed 'a ... b', and then 'c'"],
        )
        self.assertIn(f"- `{bad}` failed:", text)
        self.assertIn(f"- `{other}` failed:", text)
        self.assertNotIn("did not end in a result", text)
        self.assertIn(f"| `{good}` | 1,000 |", text)

    def test_a_line_not_read_is_told_as_such_of_a_known_failure_too(self):
        status, text = self.report([bench("K.k"), bench("A.a")], status=1, targets=KNOWN, log=["bench K.k ... went away", "bench B.b ... went away"])
        self.assertEqual(status, 1)
        self.assertIn("| `K.k` ❌ line not read | 1,000 |", text)
        self.assertIn("| `B.b` ❌ line not read |", text)
        self.assertIn("- ❌ `K.k`: its line could not be read", text)
        self.assertNotIn("did not fail in this run", text)

    # ---- The targets -------------------------------------------------------

    def test_targets_not_checked_are_not_said_to_be_met(self):
        targets = '[[target]]\nbench = "A.a"\ninstructions = 1\nallocations = 0\n'
        status, text = self.report([bench("A.a", instructions=None)], targets=targets, log=[result_line("A.a")])
        self.assertEqual(status, 0)
        self.assertIn("✓ No target missed: 1 met, and 1 could not be checked on this runner.", text)
        self.assertNotIn("Every target met", text)

    def test_a_target_of_a_benchmark_that_failed_is_no_second_problem(self):
        target = '[[target]]\nbench = "%s"\nallocations = 0\n'
        status, text = self.report([bench("A.a")], status=1, targets=KNOWN + target % "K.k", log=["bench K.k ... FAILED (exit status 134)"])
        self.assertEqual(status, 0, text)
        self.assertIn("| `K.k` | — | — | not measured: it failed | ⚠ |", text)
        status, text = self.report([bench("A.a")], status=1, targets=target % "B.b" + target % "C.c", log=["bench B.b ... FAILED (exit status 134)"])
        self.assertEqual(status, 1)
        self.assertIn("| `B.b` | — | — | not measured: it failed | ❌ |", text)
        self.assertNotIn("`B.b` has a target", text)
        self.assertIn("- `C.c` has a target but was not measured", text)

    def test_a_mistake_in_the_targets_fails_the_run_and_is_named(self):
        good = '[[target]]\nbench = "A.a"\nallocations = 0\n'
        cases = {
            "a misspelled limit": ('[[target]]\nbench = "A.a"\nallocation = 0\n', ["target 1 (`A.a`): `allocation` is not one of", "it has no limit"]),
            "a misspelled table": (good.replace("target", "targets"), ["there is no table `targets`"]),
            "a table that is no list": (good.replace("[[target]]", "[target]"), ["`target` is a list of tables"]),
            "no bench": ("[[target]]\nallocations = 0\n" + good, ["target 1: it names no `bench`"]),
            "a limit that is text": ('[[target]]\nbench = "A.a"\nallocations = "0"\n', ["(`A.a`): `allocations` is a number from 0 up, and not '0'"]),
            "a syntax error": ("[[target]\n", ["cannot be read, so no target was checked", "line 1"]),
            "a known failure": ('[[known-failure]]\nbench = "K.k"\nissues = "#1"\n' + good, ["known-failure 1 (`K.k`): `issues` is not one of"]),
        }
        for name, (targets, said) in cases.items():
            with self.subTest(name):
                status, text = self.report([bench("A.a")], targets=targets, log=[result_line("A.a")])
                self.assertEqual(status, 1, text)
                wrong = text.partition("### ❌ What fails this run")[2]
                for words in said:
                    self.assertIn(words, wrong)
                self.assertIn("| `A.a` |", text.partition("### Targets")[0], "the rest is written")
        status, text = self.report([bench("A.a")], targets=good, log=[result_line("A.a")])
        self.assertEqual(status, 0, text)

    def test_the_targets_there_are_have_no_mistake(self):
        folder = SCRIPT.parents[2] / "benches"
        status, text = self.report([bench("A.a")], targets=(folder / "targets.toml").read_text(encoding="utf-8"), log=[result_line("A.a")])
        self.assertNotIn(", target ", text)
        self.assertNotIn("there is no table", text)

    # ---- Files that cannot be read -----------------------------------------

    def test_results_that_cannot_be_read_are_a_problem_and_the_log_is_still_read(self):
        for results in (None, "", '{"benchmarks": [{"name"', '{"benchmarks": [{"name": "A.a"}]}', "[]"):
            status, text = self.report(results, status=1, log=["bench B.b ... FAILED (exit status 139)"])
            self.assertEqual(status, 1)
            self.assertIn("wrote no results that can be read (exit status 1)", text)
            self.assertIn("- `B.b` failed", text)

    def test_an_empty_list_is_a_problem(self):
        for given in (0, 1):
            status, text = self.report([], status=given)
            self.assertEqual(status, 1)
            self.assertIn("measured no benchmark", text)

    def test_a_baseline_that_cannot_be_read_is_said_to_be_so(self):
        status, text = self.report([bench("A.a")], log=[result_line("A.a")], baseline='{"benchmarks": [{')
        self.assertEqual(status, 0)
        self.assertIn("The last master run's numbers cannot be read", text)
        self.assertIn("| `A.a` | 1,000 |", text)

    def test_the_time_is_named_by_what_was_measured(self):
        for metric, name in [("processor", "processor time"), ("wall", "wall-clock time")]:
            _, text = self.report(json.dumps({"metric": metric, "benchmarks": [bench("A.a")]}), log=[result_line("A.a")], targets='[[target]]\nbench = "A.a"\nms = 2\n')
            self.assertIn(f"| {name} (not compared) |", text)
            self.assertIn(f"| not checked: {name} on a shared runner |", text)

    def test_a_baseline_that_is_not_there_is_no_first_run(self):
        status, text = self.report([bench("A.a")], log=[result_line("A.a")], more=["--baseline", "nowhere/results.json"])
        self.assertEqual(status, 0)
        self.assertIn("The last master run's numbers cannot be read (there is no such file)", text)

    # ---- Numbers -----------------------------------------------------------

    def test_numbers_that_are_not_equal_are_not_printed_as_if_they_were(self):
        status, text = self.report(
            [bench("A.a", instructions=100.04, allocations=0.04, size=1_000_001, median=2.001e6)],
            baseline=[bench("A.a", instructions=100, allocations=0, size=1_000_000)],
            targets='[[target]]\nbench = "A.a"\nsource = "s"\ninstructions = 100\nallocations = 0\nms = 2.0\ncheck_time = true\n',
        )
        self.assertEqual(status, 1)
        self.assertIn("- `A.a` allocations: 0 → 0.04 (▲ from 0)", text)
        self.assertIn("- `A.a` bytes: 1,000,000 → 1,000,001 (▲ < 0.01%)", text)
        self.assertIn("- `A.a` instructions: 100.04, over its target of ≤ 100 (s)", text)
        self.assertIn("- `A.a` allocations: 0.04, over its target of ≤ 0 (s)", text)
        self.assertIn("- `A.a` ms: 2.001 ms, over its target of ≤ 2.000 ms (s)", text)

    def test_a_number_with_nothing_near_it_keeps_its_one_decimal(self):
        _, text = self.report([bench("A.a", instructions=1234.56)], baseline=[bench("A.a", instructions=1000)])
        self.assertIn("- `A.a` instructions: 1,000 → 1,234.6 (▲ +23.46%)", text)


if __name__ == "__main__":
    unittest.main()
