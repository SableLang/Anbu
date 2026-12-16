// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same C# file of ten thousand
// lines, coloured by the C# tokenizer, in the same 800 by 600 view of
// 18-pixel rows of TestMono at 13 pixels, the same sheet and the same four
// measurements, against Vixen.Ui.Controls.Advanced's own CodeEditor and its
// C# tokenizer (Anbu's is a grammar, #428).
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.Controls.Advanced/Vixen.Ui.Controls.Advanced.csproj
//     dotnet new console -o /tmp/code-bench && cd /tmp/code-bench
//     # reference every DLL in Core/Vixen.Ui.Controls.Advanced/bin/Release/net10.0 and ExCSS 4.3.2
//     cp .../code-editor.cs Program.cs && dotnet run -c Release -- <path to TestMono.ttf>
//
// TestMono is registered as `monospace`, the family Vixen's theme names for
// the code editor, as Vixen's own tests register it. Vixen's theme has every
// advanced control's rules; Anbu's bench is given the code editor's alone.
// What it prints is the mean, the median and the floor of the samples, the
// bytes an iteration allocates, and the check — which must be what the
// Sable benchmark checks.

using System.Diagnostics;
using Vixen.Input;
using Vixen.Ui;
using Vixen.Ui.Controls;
using Vixen.Ui.Controls.Advanced;
using Vixen.Ui.Text;

const int lines = 10000;
const string sheet = "root { flex-direction: column } code-editor { width: 800px; height: 600px; flex-grow: 0; font-size: 13px; line-height: 18px; --row-height: 18px }";

var text = string.Join("\n", Enumerable.Range(0, lines).Select(at => (at % 10) switch {
    0 => $"// Part {at / 10}: what it does, said once.",
    1 => $"class Part{at / 10} {{",
    2 => $"    int count = {at};",
    3 => "    string Name(string name) {",
    4 => "        /* a greeting */ return \"Hi \" + name;",
    5 => "    }",
    6 => "    bool Ready => count > 0 && count < 100;",
    7 => "#if DEBUG",
    8 => "#endif",
    _ => "}",
}));

var mono = FontFace.Load(File.ReadAllBytes(args[0]), name: "TestMono");

(UiDocument, CodeEditor) Made() {
    var document = new UiDocument(800, 600);
    document.Fonts.Register("monospace", mono);
    ControlTheme.Install(document);
    AdvancedTheme.Install(document);
    document.Load(sheet);
    var editor = document.Create<CodeEditor>(null, document.Root);
    editor.Tokenizer = CStyleTokenizer.CSharp;
    editor.Source = text;
    return (document, editor);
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

Measure("buildingAndShowingTenThousandLines", () => {
    var (document, editor) = Made();
    document.Update();
    document.Draw();
    var built = $"{editor.Rows.Count} rows, {editor.Pool.Count} lines";
    document.Dispose();
    return built;
});

{
    var (document, editor) = Made();
    document.Update();
    document.Focus(editor);
    var middle = lines / 2;
    editor.Move(new TextPosition(middle, editor.Buffer[middle].Length));
    document.Update();
    document.Draw();

    Measure("aKeyTypedAndTakenBackInTheMiddleOfTheFile", () => {
        document.Dispatch(new TextInputEvent { Text = "a" });
        document.Update();
        document.Draw();
        document.Dispatch(new KeyEvent { Key = InputKey.Backspace, Action = KeyAction.Pressed });
        document.Update();
        document.Draw();
        return editor.Buffer[middle].Length.ToString(System.Globalization.CultureInfo.InvariantCulture);
    });
}

{
    var sourceLines = text.Split('\n');
    var tokens = new List<CodeToken>();
    Measure("highlightingTenThousandLines", () => {
        var state = 0;
        var runs = 0;
        foreach (var line in sourceLines) {
            tokens.Clear();
            state = CStyleTokenizer.CSharp.Tokenize(line, state, tokens);
            runs += tokens.Count;
        }

        return $"{runs} runs, state {state}";
    });
}

{
    var (document, editor) = Made();
    document.Update();
    document.Focus(editor);
    var middle = lines / 2;
    editor.Move(new TextPosition(middle, 0));
    document.Update();
    document.Draw();

    Measure("aCommentOpenedAndClosedInTheMiddleOfTheFile", () => {
        document.Dispatch(new TextInputEvent { Text = "/" });
        document.Update();
        document.Draw();
        document.Dispatch(new TextInputEvent { Text = "*" });
        document.Update();
        document.Draw();
        document.Dispatch(new KeyEvent { Key = InputKey.Backspace, Action = KeyAction.Pressed });
        document.Update();
        document.Draw();
        document.Dispatch(new KeyEvent { Key = InputKey.Backspace, Action = KeyAction.Pressed });
        document.Update();
        document.Draw();
        return editor.Buffer[middle].Length.ToString(System.Globalization.CultureInfo.InvariantCulture);
    });
}
