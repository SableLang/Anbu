#!/usr/bin/env python3
"""The benchmarks workflow's report: a run's numbers against the last master
run's, and against the targets in benches/targets.toml.

    python3 -I tools/bench/report.py --results FILE --log FILE --status N
                                     [--baseline FILE] [--targets FILE]
                                     [--markdown FILE]

--results is what 'sable bench --counters --json' wrote, --log what it
printed and --status its exit status. --baseline is the results file of the
last successful master run, if there is one: without it, the table has this
run's numbers alone. --markdown appends the report to a file, as for
$GITHUB_STEP_SUMMARY; it is printed either way.

What is compared, each an operation's: instructions, allocations, bytes and
retains. Allocations and bytes are the Sable heap's and the native ones
together, as Sable's own tools/bench/compare.py counts them. The processor
time is shown beside them but never compared: a shared runner's is too noisy
to hold a change to, and only the counts are. A count that grew is marked;
it does not fail the run, since this table is to be read, not obeyed.

What fails the run (exit status 1):
- a target in benches/targets.toml that a benchmark misses, or a benchmark a
  target names that was not measured. An instruction target on a runner that
  gives no instruction counter (some of GitHub's virtual machines have one,
  some do not) is reported as not checked, and does not fail the run;
- a benchmark that failed ('sable bench' printed "computed ..., and then
  ..." or "FAILED", or "did not call 'iterate'") and is not one of the
  targets file's known failures;
- 'sable bench' exiting with a failure that no benchmark accounts for (a
  build that failed, say), or writing no results.

A known failure that fails is reported as such, and does not fail the run;
one that did not fail is reported too, though some fail only now and then.

Standard library only: Anbu depends on nothing but the Sable toolchain.
"""

import argparse
import json
import pathlib
import re
import sys
import tomllib

# The counts compared, as the table heads them, and how each is read from a
# benchmark's JSON.
COUNTS = {
    "instructions": lambda b: b.get("instructions"),
    "allocations": lambda b: b["allocations"] + b.get("nativeAllocations", 0),
    "bytes": lambda b: b["allocatedBytes"] + b.get("nativeBytes", 0),
    "retains": lambda b: b["retains"],
}

# How far a count may move, in percent, and still be the same: an
# instruction count moves a little from one process to another (where the
# heap's pages fall, the loop's iterations), the others are exact.
NOISE = {"instructions": 0.5}

# What a target may limit: the counts, and the time, in milliseconds, which
# is checked only where a target says 'check_time = true'.
LIMITS = (*COUNTS, "ms")

FAILURE_LINES = (
    re.compile(r"^bench (?P<name>\S+?)(?: \[[^\]]*\])? \.\.\. computed '(?P<one>.*)', and then '(?P<another>.*)'$"),
    re.compile(r"^bench (?P<name>\S+?)(?: \[[^\]]*\])? \.\.\. did not call 'iterate'$"),
    re.compile(r"^(?:bench )?(?P<name>\S+?) \.\.\. FAILED"),
)


def load_results(path):
    """Each benchmark's JSON by its name, or None when there is no file."""
    try:
        text = pathlib.Path(path).read_text()
    except FileNotFoundError:
        return None
    return {b["name"]: b for b in json.loads(text)["benchmarks"]}


def failed_benchmarks(log):
    """What failed, by name: the line 'sable bench' printed of each."""
    failed = {}
    for line in log.splitlines():
        line = line.rstrip()
        for pattern in FAILURE_LINES:
            if m := pattern.match(line):
                failed.setdefault(m["name"], line)
                break
    return failed


def milliseconds(bench):
    return bench["median"] / 1e6


def count_text(value):
    if value is None:
        return "—"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.1f}"
    return f"{int(value):,}"


def time_text(ms):
    if ms >= 1:
        return f"{ms:,.2f} ms"
    if ms >= 0.001:
        return f"{ms * 1000:,.2f} µs"
    return f"{ms * 1e6:,.0f} ns"


def change_text(count, now, before):
    """How a count moved since the last master run: '' with nothing to compare.
    Within its noise, it is '≈'."""
    if now is None or before is None:
        return ""
    if now == before:
        return "="
    if before == 0:
        return "▲ from 0"
    percent = (now - before) / before * 100
    if abs(percent) <= NOISE.get(count, 0):
        return f"≈ {percent:+.2f}%"
    mark = "▲" if now > before else "▼"
    return f"{mark} {percent:+.2f}%"


def table(results, baseline, failed, known):
    compared = baseline is not None
    heads = ["Benchmark"]
    for count in COUNTS:
        heads.append(count)
        if compared:
            heads.append("Δ")
    heads.append("processor time (not compared)")
    lines = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    grown = []
    for name in sorted(results):
        bench = results[name]
        before = baseline.get(name) if compared else None
        label = f"`{name}`"
        if name in failed:
            label += " ⚠ known failure" if name in known else " ❌ failed"
        elif compared and before is None:
            label += " (new)"
        row = [label]
        for count, read in COUNTS.items():
            now = read(bench)
            row.append(count_text(now))
            if compared:
                change = change_text(count, now, read(before) if before else None)
                row.append(change)
                if change.startswith("▲"):
                    grown.append(f"`{name}` {count}: {count_text(read(before))} → {count_text(now)} ({change})")
        row.append(time_text(milliseconds(bench)))
        lines.append("| " + " | ".join(row) + " |")
    if compared:
        for name in sorted(set(baseline) - set(results)):
            lines.append(f"| `{name}` (gone since master) |" + " |" * (len(heads) - 1))
    return lines, grown


def check_targets(targets, results):
    """A line for each limit of each target, and the misses."""
    lines = ["| Benchmark | Limit | Target | Measured | |", "|---|---|---|---|---|"]
    misses = []
    unchecked = []
    for target in targets:
        name = target["bench"]
        bench = results.get(name)
        if bench is None:
            misses.append(f"`{name}` has a target but was not measured")
            lines.append(f"| `{name}` | — | — | not measured | ❌ |")
            continue
        for limit in LIMITS:
            if limit not in target:
                continue
            most = target[limit]
            if limit == "ms":
                measured = milliseconds(bench)
                shown = time_text(measured)
                if not target.get("check_time", False):
                    lines.append(f"| `{name}` | ms | ≤ {time_text(most)} (stated) | {shown} | not checked: wall-clock on a shared runner |")
                    continue
                limit_text = f"≤ {time_text(most)}"
            else:
                measured = COUNTS[limit](bench)
                shown = count_text(measured)
                limit_text = f"≤ {count_text(most)}"
            if measured is None and limit == "instructions":
                unchecked.append(f"`{name}` instructions ≤ {count_text(most)}: this runner gave no instruction counter")
                lines.append(f"| `{name}` | {limit} | {limit_text} | not counted on this runner | ⚠ unchecked |")
            elif measured is None:
                misses.append(f"`{name}`: no {limit} were counted, so its target cannot be checked")
                lines.append(f"| `{name}` | {limit} | {limit_text} | not counted | ❌ |")
            elif measured > most:
                misses.append(f"`{name}` {limit}: {shown}, over its target of {limit_text} ({target.get('source', '')})")
                lines.append(f"| `{name}` | {limit} | {limit_text} | {shown} | ❌ missed |")
            else:
                lines.append(f"| `{name}` | {limit} | {limit_text} | {shown} | ✓ |")
    return lines, misses, unchecked


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--results", required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--status", type=int, required=True)
    parser.add_argument("--baseline")
    parser.add_argument("--targets", default="benches/targets.toml")
    parser.add_argument("--markdown")
    options = parser.parse_args()

    with open(options.targets, "rb") as f:
        spec = tomllib.load(f)
    targets = spec.get("target", [])
    known = {k["bench"]: k for k in spec.get("known-failure", [])}

    results = load_results(options.results)
    log = pathlib.Path(options.log).read_text(errors="replace")
    failed = failed_benchmarks(log)
    baseline = load_results(options.baseline) if options.baseline else None

    out = ["## Benchmarks", ""]
    problems = []

    if results is None:
        problems.append(f"`sable bench` wrote no results (exit status {options.status}); its log is in the job's output")
        results = {}

    unexpected = {n: line for n, line in failed.items() if n not in known}
    for name, line in unexpected.items():
        problems.append(f"`{name}` failed: `{line}`")
    if options.status != 0 and not failed and results:
        problems.append(f"`sable bench` exited with {options.status}, and no benchmark says why; see the job's output")

    if baseline is None:
        out.append("No earlier master run to compare with: these are this run's own numbers.")
    else:
        out.append("Each count is an operation's, against the last successful master run's (Δ). Allocations and bytes are the Sable heap's and the native ones together.")
    out.append("")

    if results and all(b.get("instructions") is None for b in results.values()):
        out.append("This runner gave no instruction counter (its virtual machine has none to read), so the instructions column is empty and the instruction targets below go unchecked.")
        out.append("")
    if results:
        rows, grown = table(results, baseline, failed, known)
        out += rows
        out.append("")
        if grown:
            out.append("### Counts that grew since master")
            out.append("")
            out += [f"- {g}" for g in grown]
            out.append("")

    out.append("### Targets (benches/targets.toml)")
    out.append("")
    rows, misses, unchecked = check_targets(targets, results)
    out += rows
    out.append("")
    if unchecked:
        out.append("⚠ Not checked in this run, for want of a counter (not a failure; a runner with one checks them):")
        out.append("")
        out += [f"- {u}" for u in unchecked]
        out.append("")
    problems += misses

    if known:
        out.append("### Known failures")
        out.append("")
        for name, entry in known.items():
            if name in failed:
                out.append(f"- ⚠ `{name}` failed, as known: {entry.get('reason', '')} ({entry.get('issue', 'no issue yet')}). `{failed[name]}`")
            elif name in results:
                out.append(f"- ✓ `{name}` did not fail in this run. Some fail only now and then: take it off the known failures in benches/targets.toml once it is fixed.")
            else:
                out.append(f"- `{name}` was not measured.")
        out.append("")

    if problems:
        out.append("### ❌ What fails this run")
        out.append("")
        out += [f"- {p}" for p in problems]
    else:
        out.append("✓ Every target met, and no benchmark failed that is not a known failure.")
    out.append("")

    text = "\n".join(out)
    print(text)
    if options.markdown:
        with open(options.markdown, "a") as f:
            f.write(text + "\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
