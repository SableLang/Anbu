"""tools/bench/report.py, run over small results, logs and targets."""

import json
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


class BenchReportTest(unittest.TestCase):
    def report(self, results, log=(), status=0, baseline=None, targets=""):
        """The report's exit status and text. Results are benchmarks, or the
        text of a file; none for no file."""
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            arguments = ["--status", str(status), "--markdown", str(root / "sum.md")]
            for name, given in (("results", results), ("baseline", baseline)):
                if given is not None:
                    text = given if isinstance(given, str) else json.dumps({"benchmarks": given})
                    (root / name).write_text(text, encoding="utf-8")
                if given is not None or name == "results":
                    arguments += [f"--{name}", str(root / name)]
            (root / "log").write_text("\n".join(log), encoding="utf-8")
            (root / "targets").write_text(targets, encoding="utf-8")
            done = subprocess.run(
                [sys.executable, "-I", "-X", "utf8", str(SCRIPT), *arguments, "--log", str(root / "log"), "--targets", str(root / "targets")],
                capture_output=True, text=True, encoding="utf-8",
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
