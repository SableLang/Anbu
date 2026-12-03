// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same hundred thousand rows of
// fifty 120-pixel columns in the same 800 by 600 view of 24-pixel rows, the
// same sheet and the same three measurements, against Vixen.Ui.Controls.
// Advanced's own DataGrid.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.Controls.Advanced/Vixen.Ui.Controls.Advanced.csproj
//     dotnet new console -o /tmp/grid-bench && cd /tmp/grid-bench
//     # reference every DLL in Core/Vixen.Ui.Controls.Advanced/bin/Release/net10.0 and ExCSS 4.3.2
//     cp .../data-grid.cs Program.cs && dotnet run -c Release
//
// A cell's text is one of 64 words chosen by its row and column, so that
// neither side formats a number per cell. What it prints is the mean, the
// median and the floor of the samples, the bytes an operation allocates,
// and the check — which must be what the Sable benchmark checks.
//
// Scrolling across is an iteration of twelve frames, a page each, six right
// and six back to the left edge, each an operation, as in the Sable
// benchmark (#204).

using System.Diagnostics;
using Vixen.Ui;
using Vixen.Ui.Controls;
using Vixen.Ui.Controls.Advanced;

const int items = 100000;
const int columnCount = 50;
// The pages scrolled across and back: six of 800 pixels, short of the last
// whole one (6,000 - 800 = 5,200).
const int pagesAcross = 6;
const string sheet = "root { flex-direction: column } data-grid { width: 800px; height: 600px; flex-grow: 0; --row-height: 24px; --header-height: 26px }";

var words = new string[64];
for (var i = 0; i < words.Length; i++) {
    words[i] = $"word{i}";
}

(UiDocument, DataGrid) Made() {
    var document = new UiDocument(800, 600);
    ControlTheme.Install(document);
    AdvancedTheme.Install(document);
    document.Load(sheet);
    var grid = document.Create<DataGrid>(null, document.Root);
    for (var c = 0; c < columnCount; c++) {
        var column = c;
        grid.AddColumn(new DataColumn($"Column {c}", item => words[((int)item * 7 + column) % 64]) { Width = 120f });
    }
    grid.SetItems(Enumerable.Range(0, items).Cast<object>());
    return (document, grid);
}

// The rows and cells built and showing: what both sides must agree on.
string Shown(DataGrid grid) {
    var (rows, cells) = Counted(grid);
    return $"{rows} rows, {cells} cells";
}

(int, int) Counted(DataGrid grid) {
    var rows = 0;
    var cells = 0;
    foreach (var row in grid.Rows) {
        if (row.HasClass("parked")) {
            continue;
        }
        rows++;
        foreach (var cell in row.Cells) {
            if (!cell.HasClass("parked")) {
                cells++;
            }
        }
    }
    return (rows, cells);
}

void Measure(string name, Func<string> body, int operations = 1) {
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
        samples.Add(watch.Elapsed.TotalMicroseconds / iterations / operations);
        total += iterations;
    }

    var bytes = (GC.GetAllocatedBytesForCurrentThread() - before) / (total * operations);
    samples.Sort();
    Console.WriteLine(
        $"{name}: mean {samples.Average():F1} µs, median {samples[samples.Count / 2]:F1} µs, " +
        $"floor {samples[0]:F1} µs, {bytes} B an iteration, check {result}"
    );
}

Measure("buildingAndShowingAHundredThousandRows", () => {
    var (document, grid) = Made();
    using (document) {
        document.Update();
        document.Draw();
        return Shown(grid);
    }
});

{
    var (document, grid) = Made();
    using (document) {
        document.Update();
        document.Draw();
        var top = 0f;

        Measure("aFrameAfterScrollingAPageDown", () => {
            top += 600;
            if (top > 600 * 100) {
                top = 0;
            }
            grid.Scroller.ScrollTop = top;
            document.Update();
            document.Draw();
            return Shown(grid);
        });
    }
}

{
    var (document, grid) = Made();
    using (document) {
        document.Update();
        document.Draw();
        Measure("aFrameAfterScrollingAPageAcross", () => {
            var rows = 0;
            var cells = 0;
            for (var frame = 1; frame <= 2 * pagesAcross; frame++) {
                // 800 to 4,800, then 4,000 back to 0.
                var page = frame <= pagesAcross ? frame : 2 * pagesAcross - frame;
                grid.Scroller.ScrollLeft = 800f * page;
                document.Update();
                document.Draw();
                var (r, c) = Counted(grid);
                rows += r;
                cells += c;
            }
            return $"{rows} rows, {cells} cells over {2 * pagesAcross} frames";
        }, 2 * pagesAcross);
    }
}
