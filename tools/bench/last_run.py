#!/usr/bin/env python3
"""The run the benchmarks are compared with: of those 'gh run list --json
databaseId,event' gives on standard input, newest first, the id of the first
that is master's own, and nothing where there is none.

A pull request's is not, though a fork may call the branch it comes from
'master' and '--branch' goes by that name.
"""

import json
import sys

# What the workflow runs for on master itself (.github/workflows/benchmarks.yml).
OWN = ("schedule", "workflow_dispatch", "push")


def last_run(runs):
    return next((run["databaseId"] for run in runs if run["event"] in OWN), None)


if __name__ == "__main__":
    found = last_run(json.load(sys.stdin))
    if found is not None:
        print(found)
