# Benchmarks

Each benchmark is a directory holding the `@bench` program and its ports:
`.cs` for the C# it came from, so the comparison is against Vixen itself,
and `.rs` where Taffy or another Rust library has an equal.

```bash
sable bench
```

```bash
sable bench --counters
```

The target is Vixen's C# at least, in time **and** memory. Judge by
instruction and allocation counts on a loaded machine, not by wall-clock
alone. No change may make a benchmark slower, bigger or allocate more.

What is worth measuring, once there is something to measure: a layout pass
over a deep tree, the cascade over a large stylesheet, shaping and breaking a
paragraph, and recording plus playing back a draw list.
