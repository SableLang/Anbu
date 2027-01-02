"""tools/bench/last_run.py, run over small lists of runs."""

import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "bench" / "last_run.py"


class LastRunTest(unittest.TestCase):
    def found(self, *runs):
        given = json.dumps([{"databaseId": number, "event": event} for number, event in runs])
        done = subprocess.run([sys.executable, "-I", str(SCRIPT)], input=given, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def test_a_pull_request_from_a_branch_called_master_is_passed_over(self):
        self.assertEqual(self.found((3, "pull_request"), (2, "schedule"), (1, "schedule")), "2")
        self.assertEqual(self.found((3, "pull_request"), (2, "pull_request_target"), (1, "workflow_dispatch")), "1")

    def test_with_no_run_of_master_there_is_nothing(self):
        self.assertEqual(self.found((3, "pull_request")), "")
        self.assertEqual(self.found(), "")


if __name__ == "__main__":
    unittest.main()
