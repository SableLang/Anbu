// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same hundred thousand items in
// the same 600-pixel view of 22-pixel rows, the same sheet and the same two
// measurements, against Vixen.Ui.Controls' own VirtualizingPanel.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.Controls/Vixen.Ui.Controls.csproj
//     dotnet new console -o /tmp/list-bench && cd /tmp/list-bench
//     # reference every DLL in Core/Vixen.Ui.Controls/bin/Release/net10.0 and ExCSS 4.3.2
//     cp .../virtualizing-list.cs Program.cs && dotnet run -c Release
//
// A frame is Vixen's own: Update() styles, lays out and realises the rows
// (on LayoutFinished), Draw() records. What it prints is the mean, the
// median and the floor of the samples, the bytes an iteration allocates,
// and the check — which must be what the Sable benchmark checks.

using System.Diagnostics;
using Vixen.Ui;
using Vixen.Ui.Controls;

const int items = 100000;
const string sheet = "root { flex-direction: column } virtualizing-panel { height: 600px; flex-grow: 0 } virtualizing-panel scroll-view { height: 600px } row.odd { background-color: #eeeeee }";

(UiDocument, VirtualizingPanel) Made() {
    var document = new UiDocument(800, 600);
    ControlTheme.Install(document);
    document.Load(sheet);
    var list = document.Create<VirtualizingPanel>(null, document.Root);
    list.CreateRow = panel => panel.Document.Create("row", panel.Scroller.Content);
    list.BindRow = (row, item) => {
        if (item % 2 == 1) {
            row.AddClass("odd");
        } else {
            row.RemoveClass("odd");
        }
    };
    list.Count = items;
    return (document, list);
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

Measure("buildingAndShowingAHundredThousandRows", () => {
    var (document, list) = Made();
    using (document) {
        document.Update();
        document.Draw();
        return $"{list.Rows.Count}";
    }
});

{
    var (document, list) = Made();
    using (document) {
        document.Update();
        document.Draw();
        var top = 0f;

        Measure("aFrameAfterScrollingAPage", () => {
            top += 600;
            if (top > 600 * 100) {
                top = 0;
            }
            list.Scroller.ScrollTop = top;
            document.Update();
            document.Draw();
            return $"{list.Rows.Count}";
        });
    }
}
