// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same C# file of ten thousand
// lines, coloured by the C# tokenizer, in the same 800 by 600 view of
// 18-pixel rows of TestMono at 13 pixels, the same sheet and the same
// measurements — those of the large files (#431) among them, which take
// fewer samples of the longer — against Vixen.Ui.Controls.Advanced's own
// CodeEditor and its C# tokenizer (Anbu's is a grammar, #428).
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet new console -o /tmp/code-bench && cd /tmp/code-bench
//     dotnet add reference ~/Projects/Vixen/Core/Vixen.Ui.Controls.Advanced/Vixen.Ui.Controls.Advanced.csproj
//     cp .../code-editor.cs Program.cs && dotnet run -c Release -- <path to TestMono.ttf>
//
// (A reference to the project brings what it depends on, HarfBuzzSharp and
// System.IO.Hashing among them, which a reference to its DLLs did not.)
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

string Source(int count) => string.Join("\n", Enumerable.Range(0, count).Select(at => (at % 10) switch {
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

var text = Source(lines);

var mono = FontFace.Load(File.ReadAllBytes(args[0]), name: "TestMono");

(UiDocument, CodeEditor) Made(string? source = null, bool wrapped = false) {
    var document = new UiDocument(800, 600);
    document.Fonts.Register("monospace", mono);
    ControlTheme.Install(document);
    AdvancedTheme.Install(document);
    document.Load(wrapped ? sheet + " code-editor { width: 300px }" : sheet);
    var editor = document.Create<CodeEditor>(null, document.Root);
    editor.Tokenizer = CStyleTokenizer.CSharp;
    editor.WordWrap = wrapped;
    editor.Source = source ?? text;
    return (document, editor);
}

void Measure(string name, Func<string> body, int operations = 1, int warmUps = 20, int count = 30) {
    for (var warm = 0; warm < warmUps; warm++) {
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

    for (var sample = 0; sample < count; sample++) {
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

// Large files (#431): the same file a hundred thousand and a million lines
// long beside ten thousand, as the Sable benchmarks measure it. Vixen's
// editor works its rows out again over the whole file after each edit, so
// a keystroke costs it the file; fewer samples are taken of the longer.
foreach (var count in new[] { 10000, 100000, 1000000 }) {
    var source = Source(count);
    var samples = count >= 1000000 ? 5 : (count >= 100000 ? 10 : 30);
    var warmUps = count >= 100000 ? 2 : 20;

    if (count > 10000) {
        Measure($"openingALargeFile({count})", () => {
            var (document, editor) = Made(source);
            document.Update();
            document.Draw();
            var built = $"{editor.Rows.Count} rows, {editor.Pool.Count} lines";
            document.Dispose();
            return built;
        }, warmUps: warmUps, count: samples);
    }

    (UiDocument, CodeEditor) ShownAt(int line, bool wrapped = false) {
        var (document, editor) = Made(source, wrapped);
        document.Update();
        document.Focus(editor);
        editor.Move(new TextPosition(line, editor.Buffer[line].Length));
        document.Update();
        document.Draw();
        return (document, editor);
    }

    string Keystrokes(UiDocument document, CodeEditor editor) {
        var line = editor.Caret.Line;
        document.Dispatch(new TextInputEvent { Text = "a" });
        document.Update();
        document.Draw();
        document.Dispatch(new KeyEvent { Key = InputKey.Enter, Action = KeyAction.Pressed });
        document.Update();
        document.Draw();
        document.Dispatch(new KeyEvent { Key = InputKey.Backspace, Action = KeyAction.Pressed });
        document.Update();
        document.Draw();
        document.Dispatch(new KeyEvent { Key = InputKey.Backspace, Action = KeyAction.Pressed });
        document.Update();
        document.Draw();
        return $"{editor.Buffer[line].Length} of {editor.Buffer.LineCount} lines";
    }

    {
        var (document, editor) = ShownAt(count / 2);
        Measure($"keystrokesInTheMiddleOfALargeFile({count})", () => Keystrokes(document, editor), warmUps: warmUps, count: samples);
    }

    {
        var (document, editor) = ShownAt(count - 1);
        Measure($"keystrokesAtTheEndOfALargeFile({count})", () => Keystrokes(document, editor), warmUps: warmUps, count: samples);
    }

    {
        var (document, editor) = ShownAt(count / 2, wrapped: true);
        Measure($"keystrokesInTheMiddleOfALargeWrappedFile({count})", () => Keystrokes(document, editor), warmUps: warmUps, count: samples);
    }

    {
        var (document, editor) = ShownAt(count / 3);
        var top = editor.Scroller.ScrollTop;
        var page = editor.Scroller.Height;
        editor.Scroller.ScrollTo(top + page, 0);
        document.Update();
        document.Draw();
        editor.Scroller.ScrollTo(top, 0);
        document.Update();
        document.Draw();
        Measure($"aFrameAfterAScrollInALargeFile({count})", () => {
            editor.Scroller.ScrollTo(top + page, 0);
            document.Update();
            document.Draw();
            editor.Scroller.ScrollTo(top, 0);
            document.Update();
            document.Draw();
            return editor.Scroller.ScrollTop.ToString(System.Globalization.CultureInfo.InvariantCulture);
        }, warmUps: warmUps, count: samples);
    }

    {
        var (document, editor) = ShownAt(count / 2);
        var now = TimeSpan.Zero;
        document.Tick(now);
        Measure($"aBlinkInALargeFile({count})", () => {
            now += editor.CaretBlink;
            document.Tick(now);
            document.Draw();
            now += editor.CaretBlink;
            document.Tick(now);
            document.Draw();
            return editor.Caret.Line.ToString(System.Globalization.CultureInfo.InvariantCulture);
        }, warmUps: warmUps, count: samples);
    }
}

