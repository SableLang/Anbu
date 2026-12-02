// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# 'theme-switch.sb' is compared with: the same 2,047-element tree and
// the same twelve tokens, switched the way Vixen switched a theme — its
// ControlTheme.vcss declares the light palette on 'root' and the dark one on
// 'root.dark', and an application toggles the class. Vixen had no theme value
// to set, so this is the whole of what switching cost there.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run as 'element-tree/tree.cs' is, against a Release
// build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui/Vixen.Ui.csproj
//     dotnet new console -o /tmp/theme-bench && cd /tmp/theme-bench
//     # reference every DLL in Core/Vixen.Ui/bin/Release/net10.0 and ExCSS 4.3.2
//     cp .../theme-switch.cs Program.cs && dotnet run -c Release
//
// The style pass is UiDocument's private 'Restyle()', reached once by
// reflection, as in tree.cs. What it prints is the mean, the median and the
// floor of the samples, the bytes an iteration allocates, and the check the
// Sable benchmark prints.

using System.Diagnostics;
using System.Reflection;
using System.Text;
using Vixen.Ui;

string[] tags = ["panel", "row", "cell", "label"];
string[] classes = ["card", "row", "selected", "wide", "narrow"];

const string rules = """
    root { flex-direction: column }
    panel { flex-direction: row; padding: 2px; background-color: var(--surface); border: 1px solid var(--border) }
    row { flex-direction: column; margin: 1px; color: var(--text) }
    cell { width: 6px; height: 4px; background-color: var(--fill); color: var(--text-muted) }
    label { width: 4px; height: 3px; border: 1px solid var(--accent); color: var(--accent-text) }
    .card { background-color: var(--surface-raised) }
    .selected { background-color: var(--selection) }
    .wide { border-color: var(--danger) }
    .narrow { border-color: var(--warning) }
    """;

(string, string)[] lightTokens = [
    ("surface", "#ffffff"), ("surface-sunken", "#f4f5f7"), ("surface-raised", "#ffffff"), ("border", "#d8dbe0"),
    ("text", "#1c1f23"), ("text-muted", "#6b7280"), ("accent", "#3b6cf0"), ("accent-text", "#ffffff"),
    ("danger", "#d64545"), ("warning", "#a26507"), ("fill", "#3b6cf0"), ("selection", "#b8ccf8"),
];

(string, string)[] darkTokens = [
    ("surface", "#1b1d21"), ("surface-sunken", "#141619"), ("surface-raised", "#24272c"), ("border", "#383c43"),
    ("text", "#e8eaed"), ("text-muted", "#9aa1ab"), ("accent", "#5b87ff"), ("accent-text", "#0d0f12"),
    ("danger", "#f07171"), ("warning", "#e0a33a"), ("fill", "#5b87ff"), ("selection", "#2c4a86"),
];

string ClassSheet() {
    var text = new StringBuilder("root {\n");
    foreach (var (name, value) in lightTokens) {
        text.Append($"    --{name}: {value};\n");
    }
    text.Append("}\nroot.dark {\n");
    foreach (var (name, value) in darkTokens) {
        text.Append($"    --{name}: {value};\n");
    }
    return text.Append("}\n").Append(rules).ToString();
}

var restyleMethod = typeof(UiDocument).GetMethod("Restyle", BindingFlags.NonPublic | BindingFlags.Instance, Type.EmptyTypes)!;

List<UiElement> Build(UiDocument document) {
    var elements = new List<UiElement> { document.Create("panel", document.Root, null, "app") };

    for (var at = 0; at < 2046; at++) {
        var own = new List<string> { classes[at % 5] };

        if (at % 7 == 0) {
            own.Add(classes[(at + 2) % 5]);
        }

        elements.Add(document.Create(tags[at % 4], elements[at / 2], at % 11 == 0 ? $"n{at}" : null, own.ToArray()));
    }

    return elements;
}

Func<int> Restyler(UiDocument document) => restyleMethod.CreateDelegate<Func<int>>(document);

void Measure(string name, Func<int> body) {
    for (var warm = 0; warm < 50; warm++) {
        body();
    }

    var iterations = 1;
    var watch = Stopwatch.StartNew();
    while (watch.Elapsed.TotalMilliseconds < 10) {
        for (var i = 0; i < iterations; i++) {
            body();
        }
        iterations *= 2;
        watch.Restart();
        for (var i = 0; i < iterations; i++) {
            body();
        }
    }

    var samples = new List<double>();
    var result = 0;
    var before = GC.GetAllocatedBytesForCurrentThread();
    var total = 0L;

    for (var sample = 0; sample < 30; sample++) {
        watch.Restart();
        for (var i = 0; i < iterations; i++) {
            result = body();
        }
        samples.Add(watch.Elapsed.TotalMicroseconds / iterations);
        total += iterations;
    }

    var bytes = (GC.GetAllocatedBytesForCurrentThread() - before) / total;
    samples.Sort();
    Console.WriteLine(
        $"{name}: mean {samples.Average():F1} µs, median {samples[samples.Count / 2]:F1} µs, " +
        $"floor {samples[0]:F1} µs, {bytes} B an iteration, check {result}"
    );
}

{
    using var document = new UiDocument(1280, 800);
    document.Load(ClassSheet());
    Build(document);
    var restyle = Restyler(document);
    restyle();
    var on = false;

    Measure("switchingByAClassOnTheRoot", () => {
        on = !on;
        if (on) {
            document.Root.AddClass("dark");
        } else {
            document.Root.RemoveClass("dark");
        }
        return restyle();
    });
}

{
    using var document = new UiDocument(1280, 800);
    document.Load(ClassSheet());
    var elements = Build(document);
    document.Update();
    document.Draw();
    var on = false;

    Measure("aFrameAfterSwitchingTheme", () => {
        on = !on;
        if (on) {
            document.Root.AddClass("dark");
        } else {
            document.Root.RemoveClass("dark");
        }
        document.Update();
        document.Draw();
        return (int)(elements[2046].AbsoluteLeft * 1000 + elements[2046].AbsoluteTop);
    });
}
