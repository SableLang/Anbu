// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same sixty rows of controls, the
// same sheet and the same two measurements, against Vixen.Ui.Controls and
// Vixen.Ui's own UiDocument, so the comparison is against Vixen rather than
// against a guess.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.Controls/Vixen.Ui.Controls.csproj
//     dotnet new console -o /tmp/controls-bench && cd /tmp/controls-bench
//     # reference every DLL in Core/Vixen.Ui.Controls/bin/Release/net10.0 and ExCSS 4.3.2
//     cp .../controls-screen.cs Program.cs && dotnet run -c Release
//
// A frame is Vixen's own: Update() styles and lays out, Draw() records.
// What it prints is the mean, the median and the floor of the samples, the
// bytes an iteration allocates, and the check — which must be what the
// Sable benchmark checks.

using System.Diagnostics;
using Vixen.Ui;
using Vixen.Ui.Controls;
using Switch = Vixen.Ui.Controls.Switch;

const int rows = 60;
const string screen = "root { flex-direction: column } row { flex-direction: row; gap: 4px; padding: 2px }";

List<CheckBox> Build(UiDocument document) {
    var boxes = new List<CheckBox>();
    for (var at = 0; at < rows; at++) {
        var row = document.Create("row", document.Root);
        var button = document.Create<Button>(null, row);
        if (at % 3 == 0) {
            button.Variant = ControlVariant.Primary;
        }
        document.Create<ToggleButton>(null, row);
        boxes.Add(document.Create<CheckBox>(null, row));
        document.Create<Switch>(null, row);
        var group = document.Create<RadioGroup>(null, row);
        group.AddOption("a");
        group.AddOption("b");
        group.AddOption("c");
        document.Create<Link>(null, row);
        document.Create<Separator>(null, row);
    }
    return boxes;
}

void Measure(string name, Func<string> body) {
    for (var warm = 0; warm < 20; warm++) {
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
    var result = "";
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

Measure("buildingAndShowingAScreenOfControls", () => {
    using var document = new UiDocument(1280, 800);
    ControlTheme.Install(document);
    document.Load(screen);
    var boxes = Build(document);
    document.Update();
    document.Draw();
    var box = boxes[rows - 1].Box;
    return $"{box.AbsoluteLeft} {box.AbsoluteTop}";
});

{
    using var document = new UiDocument(1280, 800);
    ControlTheme.Install(document);
    document.Load(screen);
    var boxes = Build(document);
    document.Update();
    document.Draw();
    var target = boxes[rows / 2];

    Measure("theFramesAfterOneCheckBoxIsTickedAndUnticked", () => {
        target.Activate();
        document.Update();
        document.Draw();
        target.Activate();
        document.Update();
        document.Draw();
        return target.IsChecked ? "true" : "false";
    });
}
