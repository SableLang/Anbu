"""The nightly workflow runs every test module that reads a suite it fetches,
and starts when one changes."""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "conformance.yml"

# Read from a Vixen checkout on a developer's machine: no job can fetch them.
LOCAL = {"markup", "styling", "utilities"}
AREA = re.compile(r"tools/conformance/data/([a-z]+)")


def jobs(text):
    """Each job's own lines, by its name."""
    parts = re.split(r"(?m)^  ([a-z]+):\n", text.split("\njobs:\n", 1)[1])
    return dict(zip(parts[1::2], parts[2::2]))


def commands(job):
    """The lines of a job that are not comments."""
    return "\n".join(line for line in job.splitlines() if not line.lstrip().startswith("#"))


def readers():
    """(area, module, path) of each test file that names a suite's data in
    code, and not in a comment alone."""
    found = set()
    for file in sorted((ROOT / "tests").rglob("*.sb")):
        for line in file.read_text(encoding="utf-8").splitlines():
            if not line.lstrip().startswith("//"):
                for area in AREA.findall(line):
                    found.add((area, file.stem, file.relative_to(ROOT).as_posix()))
    return sorted(found)


class ConformanceWorkflow(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.jobs = {name: commands(job) for name, job in jobs(self.text).items()}

    def test_a_job_runs_every_module_that_reads_what_it_fetches(self):
        missing = []
        for area, module, path in readers():
            if area in LOCAL:
                continue
            runs = [
                name for name, job in self.jobs.items()
                if f"tools/conformance/{area}/fetch." in job and re.search(rf"\b{module}\b", job.split("sable test", 1)[-1])
            ]
            if not runs:
                missing.append(f"{module} reads data/{area}")
        self.assertEqual(missing, [], "no job of conformance.yml that fetches it runs it")

    def test_the_workflow_starts_when_one_of_them_changes(self):
        paths = self.text.split("\njobs:\n", 1)[0]
        missing = [path for area, _, path in readers() if area not in LOCAL and f'"{path}"' not in paths]
        self.assertEqual(missing, [])

    def test_the_readers_are_found(self):
        self.assertEqual({area for area, _, _ in readers()} - LOCAL, {"css", "layout", "markdown", "scales", "shaping", "tailwind", "text"})


if __name__ == "__main__":
    unittest.main()
