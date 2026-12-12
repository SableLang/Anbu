// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is measured against: Vixen's own hot reload over the
// same tree — the quest tracker of 'markup-build', 662 elements — and the
// same sheet of 24 rules.
//
//   - reloadingAChangedSheet: HotReloadHost.ReloadStyles with one colour
//     changed, then the frame (Update, Draw). ReloadStyles itself drives a
//     frame before and after the load to tell what the save introduced.
//   - reloadingAChangedDocument: Vixen reads no markup at run time, so a changed
//     .vxml reaches it as a recompiled Build; this is the reload that
//     follows, HotReloadHost.ReloadComponents, re-running the Build of a
//     component that makes the same 662 elements with every quest title's
//     classes changed — Vixen's markup channel, which makes every element
//     anew — then the frame.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen, as
// 'markup-build.cs' is, with Vixen.Ui.HotReload.dll referenced too:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.HotReload/Vixen.Ui.HotReload.csproj
//     dotnet new console -o /tmp/hot-reload-bench && cd /tmp/hot-reload-bench
//     # reference every DLL in Core/Vixen.Ui.HotReload/bin/Release/net11.0, and ExCSS 4.3.2
//     cp .../hot-reload.cs Program.cs && dotnet run -c Release
//
// What it prints is the mean, the median and the floor of the samples, the
// bytes an iteration allocates, and the check.

using System.Diagnostics;
using Vixen.Ui;
using Vixen.Ui.Composition;
using Vixen.Ui.HotReload;

static string Sheet(string accent) => $$"""
    tracker-head { display: block; padding: 4px 8px }
    quest-row { display: flex; flex-direction: column; gap: 4px; padding: 4px 8px }
    quest-row.ready { border-left: 2px solid {{accent}} }
    quest-title { display: block }
    quest-stage { display: block }
    objective-row { display: flex; align-items: center; justify-content: space-between; gap: 8px }
    objective-text { display: block }
    objective-count { display: block }
    tracker-empty { display: block }
    .text-sm { font-size: 14px }
    .text-xs { font-size: 12px }
    .font-semibold { font-weight: 600 }
    .font-medium { font-weight: 500 }
    .font-bold { font-weight: 700 }
    .text-ink-200 { color: #c8c2b4 }
    .text-ink-300 { color: #a39d90 }
    .text-parchment { color: {{accent}} }
    .text-done { color: #6fae6f; text-decoration: line-through }
    .px-2 { padding-left: 8px; padding-right: 8px }
    .py-1 { padding-top: 4px; padding-bottom: 4px }
    .py-2 { padding-top: 8px; padding-bottom: 8px }
    .gap-1 { gap: 4px }
    .gap-2 { gap: 8px }
    .flex-col { flex-direction: column }
""";

var sheets = new[] { Sheet("#f0c060"), Sheet("#e8d8a8") };

void Measure(string name, Func<string> body) {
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

(UiDocument, HotReloadHost, int) Mounted() {
    var document = new UiDocument(1280, 800);
    var sheet = document.Load(Sheet("#e8d8a8"));
    var host = new HotReloadHost(document);
    host.Mount<Tracker>(document.Root);
    document.Update();
    document.Draw();
    return (document, host, sheet);
}

{
    var (document, host, sheet) = Mounted();
    var next = 0;
    Measure("reloadingAChangedSheet", () => {
        var report = host.ReloadStyles(sheet, sheets[next]);
        next = 1 - next;
        document.Update();
        document.Draw();
        return report.Succeeded ? "true" : "false";
    });
}

{
    var (document, host, _) = Mounted();
    Measure("reloadingAChangedDocument", () => {
        Tracker.Changed = !Tracker.Changed;
        var report = host.ReloadComponents();
        document.Update();
        document.Draw();
        return $"{Tracker.Made}";
    });
}

// The tracker as its generated Build would make it: the same elements, made
// by BuildContext, the quest titles' classes following 'Changed'.
sealed class Tracker : Component {
    public static bool Changed;
    public static int Made;

    static void Classes(UiElement element, string classes) {
        foreach (var name in classes.Split(' ')) {
            element.AddClass(name);
        }
    }

    protected override void Build(BuildContext ctx) {
        var count = 0;
        var head = ctx.Element(null, "tracker-head");
        Classes(head, "text-sm font-semibold text-ink-200 px-2");
        ctx.Text(head, "Quests");
        count += 2;
        for (var at = 0; at < 20; at++) {
            var row = ctx.Element(null, "quest-row");
            Classes(row, at % 4 == 0 ? "quest ready flex flex-col gap-1 px-2 py-1" : "quest flex flex-col gap-1 px-2 py-1");
            var title = ctx.Element(row, "quest-title");
            Classes(title, Changed ? "text-sm font-bold text-parchment" : "text-sm font-medium text-parchment");
            ctx.Text(title, $"Quest {at}");
            var stage = ctx.Element(row, "quest-stage");
            Classes(stage, "text-xs text-ink-300");
            ctx.Text(stage, $"Stage {at % 3}");
            count += 5;
            for (var step = 0; step < 4; step++) {
                var classes = step == 0 ? "text-xs text-done" : "text-xs text-ink-200";
                var objective = ctx.Element(row, "objective-row");
                Classes(objective, "flex items-center justify-between gap-2");
                var label = ctx.Element(objective, "objective-text");
                Classes(label, classes);
                ctx.Text(label, $"Objective {step}");
                var tally = ctx.Element(objective, "objective-count");
                Classes(tally, classes);
                ctx.Text(tally, $"{step}");
                ctx.Text(tally, " / ");
                ctx.Text(tally, "4");
                count += 7;
            }
        }
        Made = count;
    }
}
