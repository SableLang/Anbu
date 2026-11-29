// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same tree, the same selectors and
// the same loop, against Vixen.Ui.Styling's own matcher, so that the
// comparison is against Vixen itself rather than against a guess.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against Vixen itself:
//
//     cd /path/to/Vixen && dotnet new console -o /tmp/matching-bench
//     cd /tmp/matching-bench
//     dotnet add reference ../../Vixen/Core/Vixen.Ui.Styling/Vixen.Ui.Styling.csproj
//     dotnet add package ExCSS --version 4.3.2
//     cp .../matching.cs Program.cs && dotnet run -c Release
//
// What it prints is the mean, the median and the floor of the samples, the
// allocations an iteration makes (`GC.GetAllocatedBytesForCurrentThread`),
// and how many matches it found — which must be the number the Sable
// benchmark finds, and is: 3,214.

using System.Diagnostics;
using ExCSS;
using Vixen.Ui.Styling;

string[] tags = ["panel", "row", "cell", "label"];
string[] classes = ["card", "row", "selected", "wide", "narrow"];

string[] selectors = [
    ".card",
    ".app .card .row",
    ".card > .row",
    ".selected ~ .row",
    ".wide + .narrow",
    "#n11 .row",
    "panel.card label",
    ":is(.card, .wide) cell",
    ".app :not(.card) label",
    "row:nth-child(2n) cell",
    ".card:has(.selected)",
    ".missing .row",
    "nothing .cell"
];

var names = new NameTable();
var tree = new StyleTree(names);
var nodes = new List<StyleNodeId> { tree.CreateElement("root", null, null, "app") };

for (var at = 0; at < 2046; at++) {
    var parent = nodes[at / 2];
    var own = new List<string> { classes[at % 5] };

    if (at % 7 == 0) {
        own.Add(classes[(at + 2) % 5]);
    }

    nodes.Add(tree.CreateElement(tags[at % 4], parent, at % 11 == 0 ? $"n{at}" : null, own.ToArray()));
}

var table = new SelectorTable();
var compiler = new SelectorCompiler(table, names);
var parser = new StylesheetParser(true, true, true, true, true);
var compiled = new List<Selector>();

foreach (var text in selectors) {
    var sheet = parser.Parse(text + " { color: red }");

    foreach (var rule in sheet.StyleRules) {
        compiler.Compile(rule.Selector, compiled);
    }
}

var matcher = new SelectorMatcher(table);
Console.WriteLine($"{tree.Count} elements, {compiled.Count} of {selectors.Length} selectors compiled");

foreach (var diagnostic in compiler.Diagnostics) {
    Console.WriteLine($"  refused: {diagnostic}");
}

int MatchAll(bool useBloom) {
    var matched = 0;

    for (var at = 0; at < tree.Count; at++) {
        var element = new StyleNodeId(at);

        foreach (var selector in compiled) {
            if (matcher.Matches(tree, element, selector, useBloom)) {
                matched++;
            }
        }
    }

    return matched;
}

void Measure(string name, bool useBloom) {
    // Warm up, then fifteen samples of a hundred passes each. Both the mean
    // and the floor are reported, because `sable bench` reports a mean with a
    // confidence interval and comparing a floor against a mean would flatter
    // whichever was measured the second way.
    for (var i = 0; i < 20; i++) {
        MatchAll(useBloom);
    }

    var samples = new List<double>();
    var matched = 0;
    var allocated = 0L;

    for (var sample = 0; sample < 15; sample++) {
        var before = GC.GetAllocatedBytesForCurrentThread();
        var clock = Stopwatch.StartNew();

        for (var i = 0; i < 100; i++) {
            matched = MatchAll(useBloom);
        }

        clock.Stop();
        samples.Add(clock.Elapsed.TotalMicroseconds / 100);
        allocated = (GC.GetAllocatedBytesForCurrentThread() - before) / 100;
    }

    samples.Sort();
    var mean = samples.Average();
    Console.WriteLine(
        $"{name}: mean {mean:F2} µs, median {samples[samples.Count / 2]:F2} µs, "
        + $"floor {samples[0]:F2} µs, {allocated} B allocated, {matched} matches"
    );
}

Measure("matching with the ancestor filter", true);
Measure("matching without it", false);
