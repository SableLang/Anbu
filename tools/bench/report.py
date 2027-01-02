#!/usr/bin/env python3
"""The benchmarks workflow's report: a run's numbers against the last master
run's, and against the targets in benches/targets.toml.

    python3 -I tools/bench/report.py --results FILE --log FILE --status N
                                     [--baseline FILE] [--targets FILE]
                                     [--markdown FILE]

--results is what 'sable bench --counters --metric processor --json' wrote, --log what it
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
  ...", "FAILED", "not there" or "did not call 'iterate'") and is not one of
  the targets file's known failures;
- a line of a benchmark that is neither its result nor one of those;
- 'sable bench' exiting with a failure that no benchmark accounts for (a
  build that failed, say), or writing no results, none that can be read, or
  an empty list of them.

A baseline that cannot be read is said to be so, and nothing is compared.

A known failure that fails is reported as such, and does not fail the run,
nor does a target it has and was not measured for;
one that did not fail is reported too, though some fail only now and then.

Standard library only, of Python 3.11 or later: Anbu depends on nothing but
the Sable toolchain.
"""

import argparse
import json
import pathlib
import re
import sys

try:
    import tomllib
except ImportError:
    sys.exit("report.py needs Python 3.11 or later, whose library reads TOML")

# The counts compared, as the table heads them, and how each is read from a
# benchmark's JSON.
COUNTS = {
    "instructions": lambda b: b.get("instructions"),
    "allocations": lambda b: b["allocations"] + b.get("nativeAllocations", 0),
    "bytes": lambda b: b["allocatedBytes"] + b.get("nativeBytes", 0),
    "retains": lambda b: b["retains"],
}

# What 'sable bench --metric' measures, and how it is named.
TIMES = {"wall": "wall-clock time", "processor": "processor time"}

# How far a count may move, in percent, and still be the same: an
# instruction count moves a little from one process to another (where the
# heap's pages fall, the loop's iterations), the others are exact.
NOISE = {"instructions": 0.5}

# What a target may limit: the counts, and the time, in milliseconds, which
# is checked only where a target says 'check_time = true'.
LIMITS = (*COUNTS, "ms")

# A line 'sable bench' prints of a benchmark: its name, which has a space
# where a '@bench(arguments:)' case has several arguments or a text, with the
# job where there are several (`named`), and what became of it, one of these.
FAILURE = re.compile(r"computed '|did not call 'iterate'$|not there$|FAILED")
# A result starts with its mean and margin: '1.35 ms ± 0.02 ms (median …'.
RESULT = re.compile(r"[\d.,]+ \S+ ± ")


def named(bench):
    """A benchmark's name as 'sable bench' prints it: with its job, where the
    run had several."""
    return bench["name"] + (f" [{bench['job']}]" if bench.get("job") else "")


def load_results(path):
    """Each benchmark's JSON by its name, why there is none where the file
    cannot be read, and the time they have, as it is named."""
    try:
        read_all = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        results = {named(b): b for b in read_all["benchmarks"]}
        time = TIMES.get(read_all.get("metric", "wall"), "time")
        for bench in results.values():
            milliseconds(bench)
            for read in COUNTS.values():
                read(bench)
    except FileNotFoundError:
        return None, "there is no such file", "time"
    except (OSError, ValueError) as error:
        return None, str(error), "time"
    except (KeyError, TypeError, AttributeError) as error:
        return None, f"it is not what `sable bench --json` writes ({type(error).__name__}: {error})", "time"
    return results, None, time


def parted(line, names):
    """A line of a benchmark as its name and what became of it, or none of
    another. Either may have ' ... ' in it: the name is one of those in the
    results, or else ends where an outcome this knows begins."""
    if not line.startswith("bench ") or " ... " not in line:
        return None
    line = line[len("bench "):]
    parts = [(line[:m.start()], line[m.start() + len(" ... "):]) for m in re.finditer(r"(?= \.\.\. )", line)]
    for name, said in reversed(parts):
        if name in names:
            return name, said
    for name, said in parts:
        if FAILURE.match(said) or RESULT.match(said):
            return name, said
    return parts[0]


def failed_benchmarks(log, names=()):
    """What failed, by name: the line 'sable bench' printed of each. And the
    lines that are no result and no failure this knows, by name too."""
    failed = {}
    unread = {}
    for line in log.splitlines():
        line = line.rstrip()
        if not (found := parted(line, names)):
            continue
        name, said = found
        if FAILURE.match(said):
            failed.setdefault(name, line)
        elif not RESULT.match(said):
            unread.setdefault(name, line)
    return failed, unread


def milliseconds(bench):
    return bench["median"] / 1e6


def decimals(value, beside, least):
    """How many decimals a number needs so as not to look like 0, or like the
    one printed beside it, where it is not equal to it."""
    others = [other for other in (0, beside) if other is not None and other != value]
    digits = least
    while digits < 15 and any(round(value, digits) == round(other, digits) for other in others):
        digits += 1
    return digits


def count_text(value, beside=None):
    if value is None:
        return "—"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.{decimals(value, beside, 1)}f}"
    return f"{int(value):,}"


def time_text(ms, beside=None):
    if ms >= 1:
        unit, scale, least = "ms", 1, 2
    elif ms >= 0.001:
        unit, scale, least = "µs", 1e3, 2
    else:
        unit, scale, least = "ns", 1e6, 0
    beside = None if beside is None else beside * scale
    return f"{ms * scale:,.{decimals(ms * scale, beside, least)}f} {unit}"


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
    text = "< 0.01%" if round(abs(percent), 2) == 0 else f"{percent:+.2f}%"
    if abs(percent) <= NOISE.get(count, 0):
        return f"≈ {text}"
    return f"{'▲' if now > before else '▼'} {text}"


def failure_mark(name, failed, known):
    if name not in failed:
        return " ❌ line not read"
    return " ⚠ known failure" if name in known else " ❌ failed"


def cell(name):
    """A benchmark's name in a table's cell, where a '|' ends one even between
    backticks."""
    return "`" + name.replace("|", "\\|") + "`"


def table(results, baseline, failed, unread, known, time):
    compared = baseline is not None
    heads = ["Benchmark"]
    for count in COUNTS:
        heads.append(count)
        if compared:
            heads.append("Δ")
    heads.append(f"{time} (not compared)")
    lines = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    grown = []
    for name in sorted(results):
        bench = results[name]
        before = baseline.get(name) if compared else None
        label = cell(name)
        if name in failed or name in unread:
            label += failure_mark(name, failed, known)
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
                    grown.append(f"`{name}` {count}: {count_text(read(before), now)} → {count_text(now, read(before))} ({change})")
        row.append(time_text(milliseconds(bench)))
        lines.append("| " + " | ".join(row) + " |")
    # Those with no numbers: a benchmark that failed is not gone.
    for name in sorted((set(baseline or {}) | set(failed) | set(unread)) - set(results)):
        mark = failure_mark(name, failed, known) if name in failed or name in unread else " (gone since master)"
        lines.append(f"| {cell(name)}{mark} |" + " |" * (len(heads) - 1))
    return lines, grown


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0


def is_text(value):
    return isinstance(value, str) and value != ""


def is_flag(value):
    return isinstance(value, bool)


# What each table of the targets may hold, what each has to be, and how that
# is said.
TEXT, FLAG, NUMBER = (is_text, "a text"), (is_flag, "true or false"), (is_number, "a number from 0 up")
TABLES = {
    "target": {"bench": TEXT, "source": TEXT, "check_time": FLAG, **{limit: NUMBER for limit in LIMITS}},
    "known-failure": {"bench": TEXT, "reason": TEXT, "issue": TEXT},
}


def load_targets(path):
    """The targets, the known failures by their benchmark, and what is wrong
    with the file, a line each. What is wrong is left out of the rest."""
    try:
        with open(path, "rb") as f:
            spec = tomllib.load(f)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return [], {}, [f"`{path}` cannot be read, so no target was checked: {getattr(error, 'strerror', None) or error}"]
    problems = [f"`{path}`: there is no table `{name}`, only {', '.join(f'`[[{table}]]`' for table in TABLES)}" for name in spec if name not in TABLES]
    read = {table: [] for table in TABLES}
    for table, keys in TABLES.items():
        entries = spec.get(table, [])
        if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
            problems.append(f"`{path}`: `{table}` is a list of tables, each `[[{table}]]`")
            continue
        for number, entry in enumerate(entries, 1):
            named = is_text(entry.get("bench"))
            about = f"`{path}`, {table} {number}" + (f" (`{entry['bench']}`)" if named else "")
            good = {}
            for key, value in entry.items():
                if key not in keys:
                    problems.append(f"{about}: `{key}` is not one of {', '.join(f'`{known}`' for known in keys)}")
                elif not keys[key][0](value):
                    problems.append(f"{about}: `{key}` is {keys[key][1]}, and not {value!r}")
                else:
                    good[key] = value
            if "bench" not in entry:
                problems.append(f"{about}: it names no `bench`")
            if table == "target" and not any(limit in entry for limit in LIMITS):
                problems.append(f"{about}: it has no limit, one of {', '.join(f'`{limit}`' for limit in LIMITS)}")
            if named:
                read[table].append(good)
    return read["target"], {entry["bench"]: entry for entry in read["known-failure"]}, problems


def check_targets(targets, results, failed, unread, known, time):
    """A line for each limit of each target, and the misses. A benchmark that
    failed is told of with the failures, and is no miss."""
    lines = ["| Benchmark | Limit | Target | Measured | |", "|---|---|---|---|---|"]
    misses = []
    unchecked = []
    met = 0
    for target in targets:
        name = target["bench"]
        bench = results.get(name)
        if bench is None and (name in failed or name in unread):
            mark = "⚠" if name in failed and name in known else "❌"
            lines.append(f"| {cell(name)} | — | — | not measured: {'it failed' if name in failed else 'its line was not read'} | {mark} |")
            continue
        if bench is None:
            misses.append(f"`{name}` has a target but was not measured")
            lines.append(f"| {cell(name)} | — | — | not measured | ❌ |")
            continue
        for limit in LIMITS:
            if limit not in target:
                continue
            most = target[limit]
            if limit == "ms":
                measured = milliseconds(bench)
                shown = time_text(measured, most)
                if not target.get("check_time", False):
                    lines.append(f"| {cell(name)} | ms | ≤ {time_text(most, measured)} (stated) | {shown} | not checked: {time} on a shared runner |")
                    continue
                limit_text = f"≤ {time_text(most, measured)}"
            else:
                measured = COUNTS[limit](bench)
                shown = count_text(measured, most)
                limit_text = f"≤ {count_text(most, measured)}"
            if measured is None and limit == "instructions":
                unchecked.append(f"`{name}` instructions ≤ {count_text(most)}: this runner gave no instruction counter")
                lines.append(f"| {cell(name)} | {limit} | {limit_text} | not counted on this runner | ⚠ unchecked |")
            elif measured is None:
                misses.append(f"`{name}`: no {limit} were counted, so its target cannot be checked")
                lines.append(f"| {cell(name)} | {limit} | {limit_text} | not counted | ❌ |")
            elif measured > most:
                misses.append(f"`{name}` {limit}: {shown}, over its target of {limit_text} ({target.get('source', '')})")
                lines.append(f"| {cell(name)} | {limit} | {limit_text} | {shown} | ❌ missed |")
            else:
                met += 1
                lines.append(f"| {cell(name)} | {limit} | {limit_text} | {shown} | ✓ |")
    return lines, misses, unchecked, met


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--results", required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--status", type=int, required=True)
    parser.add_argument("--baseline")
    parser.add_argument("--targets", default="benches/targets.toml")
    parser.add_argument("--markdown")
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    targets, known, problems = load_targets(options.targets)
    results, unreadable, time = load_results(options.results)
    log = pathlib.Path(options.log).read_text(encoding="utf-8", errors="replace")
    failed, unread = failed_benchmarks(log, results or {})
    baseline, no_baseline, _ = load_results(options.baseline) if options.baseline else (None, None, None)

    out = ["## Benchmarks", ""]

    if results is None:
        problems.append(f"`sable bench` wrote no results that can be read (exit status {options.status}): {unreadable}; its log is in the job's output")
        results = {}
    elif not results:
        problems.append(f"`sable bench` measured no benchmark (exit status {options.status}); its log is in the job's output")

    unexpected = {n: line for n, line in failed.items() if n not in known}
    for name, line in unexpected.items():
        problems.append(f"`{name}` failed: `{line}`")
    for name, line in unread.items():
        problems.append(f"`{name}` did not end in a result, nor in a failure this report knows: `{line}`")
    # A benchmark that failed ends it with 1, and nothing else.
    if options.status != 0 and results and not unread and not (failed and options.status == 1):
        problems.append(f"`sable bench` exited with {options.status}, and no benchmark says why; see the job's output")

    if no_baseline:
        out.append(f"The last master run's numbers cannot be read ({no_baseline}): nothing is compared, and these are this run's own.")
    elif baseline is None:
        out.append("No earlier master run to compare with: these are this run's own numbers.")
    else:
        out.append("Each count is an operation's, against the last successful master run's (Δ). Allocations and bytes are the Sable heap's and the native ones together.")
    out.append("")

    if results and all(b.get("instructions") is None for b in results.values()):
        out.append("This runner gave no instruction counter (its virtual machine has none to read), so the instructions column is empty and the instruction targets below go unchecked.")
        out.append("")
    if results or failed or unread:
        rows, grown = table(results, baseline, failed, unread, known, time)
        out += rows
        out.append("")
        if grown:
            out.append("### Counts that grew since master")
            out.append("")
            out += [f"- {g}" for g in grown]
            out.append("")

    out.append("### Targets (benches/targets.toml)")
    out.append("")
    rows, misses, unchecked, met = check_targets(targets, results, failed, unread, known, time)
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
            elif name in unread:
                out.append(f"- ❌ `{name}`: its line could not be read, so whether it failed is not known.")
            elif name in results:
                out.append(f"- ✓ `{name}` did not fail in this run. Some fail only now and then: take it off the known failures in benches/targets.toml once it is fixed.")
            else:
                out.append(f"- `{name}` was not measured.")
        out.append("")

    if problems:
        out.append("### ❌ What fails this run")
        out.append("")
        out += [f"- {p}" for p in problems]
    elif unchecked:
        out.append(f"✓ No target missed: {met} met, and {len(unchecked)} could not be checked on this runner. No benchmark failed that is not a known failure.")
    else:
        out.append("✓ Every target met, and no benchmark failed that is not a known failure.")
    out.append("")

    text = "\n".join(out)
    print(text)
    if options.markdown:
        with open(options.markdown, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
