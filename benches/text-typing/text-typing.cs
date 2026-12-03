// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: a key typed at the end of a text
// area holding forty lines, and taken back with Backspace, each followed by
// a frame, against Vixen.Ui.Controls' own TextArea and UiDocument, so the
// comparison is against Vixen rather than against a guess.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.Controls/Vixen.Ui.Controls.csproj
//     dotnet new console -o /tmp/typing-bench && cd /tmp/typing-bench
//     # reference every DLL in Core/Vixen.Ui.Controls/bin/Release/net10.0 and ExCSS 4.3.2
//     cp .../text-typing.cs Program.cs && dotnet run -c Release -- <path to SableTestSans.ttf>
//
// A frame is Vixen's own: Update() styles and lays out, Draw() records.
// What it prints is the mean, the median and the floor of the samples, the
// bytes an iteration allocates, and the check — which must be what the
// Sable benchmark checks.

using System.Diagnostics;
using Vixen.Input;
using Vixen.Ui;
using Vixen.Ui.Controls;
using Vixen.Ui.Text;

const int lines = 40;
const string sheet = "root { flex-direction: column } textarea { width: 600px; height: 700px }";

var text = string.Join(
    "\n",
    Enumerable.Range(0, lines).Select(at => $"Line {at}: the quick brown fox jumps over the lazy dog.")
);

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

{
    using var document = new UiDocument(800, 800);
    document.Fonts.Register("Test", FontFace.Load(File.ReadAllBytes(args[0]), name: "SableTestSans"));
    ControlTheme.Install(document);
    document.Load(sheet);
    var area = document.Create<TextArea>(null, document.Root);
    area.Value = text;
    document.Update();
    document.Focus(area);
    area.SelectAll();
    document.Dispatch(new KeyEvent { Key = InputKey.Right, Action = KeyAction.Pressed });
    document.Update();
    document.Draw();

    Measure("aKeyTypedAndTakenBackInAPageOfText", () => {
        document.Dispatch(new TextInputEvent { Text = "a" });
        document.Update();
        document.Draw();
        document.Dispatch(new KeyEvent { Key = InputKey.Backspace, Action = KeyAction.Pressed });
        document.Update();
        document.Draw();
        return area.Value!.Length.ToString(System.Globalization.CultureInfo.InvariantCulture);
    });
}
