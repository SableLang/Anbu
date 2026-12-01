// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same 2,047-element tree, the same
// sheets and the same four measurements, against Vixen.Ui's own UiDocument, so
// the comparison is against Vixen rather than against a guess.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui/Vixen.Ui.csproj
//     dotnet new console -o /tmp/tree-bench && cd /tmp/tree-bench
//     # reference every DLL in Core/Vixen.Ui/bin/Release/net10.0 and ExCSS 4.3.2
//     cp .../tree.cs Program.cs && dotnet run -c Release
//
// The style pass is UiDocument's own private 'Restyle()', reached once by
// reflection and called through a delegate: 'Update()' would lay the tree out
// as well, and what is measured here is the tree and the cascade. It is what
// 'Document.style()' is ported from — cold the first time, the recorded
// changes replayed after that.
//
// What it prints is the mean, the median and the floor of the samples, the
// bytes an iteration allocates, and what the pass resolved — which must be
// what the Sable benchmark checks.

using System.Diagnostics;
using System.Reflection;
using Vixen.Ui;

string[] tags = ["panel", "row", "cell", "label"];
string[] classes = ["card", "row", "selected", "wide", "narrow"];

const string sheet = """
    .card { color: red; padding-left: 4px }
    .app .card .row { color: blue }
    .card > .row { margin-top: 2px }
    .selected ~ .row { color: green }
    .wide + .narrow { padding-right: 3px }
    panel.card label { font-size: 14px }
    :is(.card, .wide) cell { color: black }
    row:nth-child(2n) cell { opacity: 0.5 }
    .card:has(.selected) { border-left-width: 1px }
    .picked .label { color: orange }
    """;

const string frameSheet = """
    root { flex-direction: column }
    panel { flex-direction: row; padding: 2px; background-color: #eeeeee }
    row { flex-direction: column; margin: 1px }
    cell { width: 6px; height: 4px; background-color: #3366ff }
    label { width: 4px; height: 3px; border: 1px solid #333333 }
    .picked { padding-left: 3px }
    .card:has(.selected) { border-left-style: solid }
    """;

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

Measure("buildingAndStylingADocument", () => {
    using var document = new UiDocument(1280, 800);
    document.Load(sheet);
    Build(document);
    return Restyler(document)();
});

{
    using var document = new UiDocument(1280, 800);
    document.Load(sheet);
    var elements = Build(document);
    var restyle = Restyler(document);
    restyle();
    var target = elements[37];
    var on = false;

    Measure("restylingAfterOneClassChange", () => {
        on = !on;
        if (on) {
            target.AddClass("picked");
        } else {
            target.RemoveClass("picked");
        }
        return restyle();
    });
}

// A whole frame is Vixen's own: Update() styles and lays out, Draw() records.
Measure("buildingAndShowingADocument", () => {
    using var document = new UiDocument(1280, 800);
    document.Load(sheet);
    document.Load(frameSheet);
    var elements = Build(document);
    document.Update();
    document.Draw();
    return (int)(elements[2046].AbsoluteLeft * 1000 + elements[2046].AbsoluteTop);
});

{
    using var document = new UiDocument(1280, 800);
    document.Load(sheet);
    document.Load(frameSheet);
    var elements = Build(document);
    document.Update();
    document.Draw();
    var target = elements[37];
    var on = false;

    Measure("aFrameAfterOneClassChange", () => {
        on = !on;
        if (on) {
            target.AddClass("picked");
        } else {
            target.RemoveClass("picked");
        }
        document.Update();
        document.Draw();
        return (int)elements[75].AbsoluteLeft;
    });
}
