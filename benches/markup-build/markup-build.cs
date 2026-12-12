// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is measured against: the same document — the MMO
// sample's quest tracker — and the same three measurements, against Vixen.
//
//   - bindingADocument: Vixen.Ui.Markup's own parser and binder over the text,
//     which is what Vixen's source generator runs at build time and what the
//     markup reader here runs at run time.
//   - buildingADocumentIntoATree: Vixen reads no markup at run time, so this is the
//     elements the generator's 'Build' makes, made by the calls it reaches
//     (UiDocument.Create, and a 'text' element per run of text, as
//     BuildContext.Text makes one). The generated body goes through
//     BuildContext's regions and effects as well, so this is Vixen's floor,
//     not its cost — and it is the same code as the third.
//   - buildingTheSameTreeByHand: that again, named as the Sable one is.
//   - buildingABoundDocument: the same elements with an Effect of Vixen's per
//     binding — each quest's title and each objective's tally, 100 — as
//     BuildContext.Bind makes one, run once by a flush and then disposed.
//   - updatingABoundDocument: every tally's signal written, and the flush.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against a Release build of Vixen:
//
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui.Markup/Vixen.Ui.Markup.csproj
//     dotnet build -c Release ~/Projects/Vixen/Core/Vixen.Ui/Vixen.Ui.csproj
//     dotnet new console -o /tmp/markup-bench && cd /tmp/markup-bench
//     # reference every DLL in Core/Vixen.Ui/bin/Release/net11.0, Vixen.Ui.Markup.dll
//     # and Vixen.Core.Syntax.dll from Core/Vixen.Ui.Markup/bin/Release/net11.0, and ExCSS 4.3.2
//     cp .../markup-build.cs Program.cs && dotnet run -c Release
//
//   - parsingADocument: the parser alone, so that what binding adds can be
//     told apart.
//
// What it prints is the mean, the median and the floor of the samples, the
// bytes an iteration allocates, and the check — which must be what the Sable
// benchmark checks where the two did the same work.

using System.Diagnostics;
using Vixen.Ui;
using Vixen.Ui.Markup.Binding;
using Vixen.Ui.Markup.Syntax;
using Vixen.Ui.Reactive;

const string text = """
    @component QuestTracker
    @tag quest-tracker

    <tracker-head class="text-sm font-semibold text-ink-200 px-2">Quests</tracker-head>
    @for (var quest in tracked) {
        <quest-row key="@quest" class="@quest.rowClass">
            <quest-title class="text-sm font-medium text-parchment">@quest.title</quest-title>
            <quest-stage class="text-xs text-ink-300">@quest.stage</quest-stage>
            @for (var objective in quest.objectives) {
                <objective-row key="@objective" class="flex items-center justify-between gap-2">
                    <objective-text class="@objective.textClass">@objective.text</objective-text>
                    <objective-count class="@objective.textClass">@objective.have / @objective.need</objective-count>
                </objective-row>
            }
        </quest-row>
    }
    <!--
        An empty tracker says so. A panel that is simply absent when there is
        nothing in it is a panel a player thinks is broken.
    -->
    @if (isEmpty) {
        <tracker-empty class="text-xs text-ink-300 px-2 py-2">Nothing tracked.</tracker-empty>
    }
    """;

UiElement Text(UiDocument document, UiElement parent, string content) {
    var element = document.Create("text", parent);
    element.Text = content;
    return element;
}

int ByHand(UiDocument document) {
    var count = 0;
    var head = document.Create("tracker-head", document.Root, null, "text-sm", "font-semibold", "text-ink-200", "px-2");
    Text(document, head, "Quests");
    count += 2;
    for (var at = 0; at < 20; at++) {
        var rowClasses = (at % 4 == 0 ? "quest ready flex flex-col gap-1 px-2 py-1" : "quest flex flex-col gap-1 px-2 py-1").Split(' ');
        var row = document.Create("quest-row", document.Root, null, rowClasses);
        var title = document.Create("quest-title", row, null, "text-sm", "font-medium", "text-parchment");
        Text(document, title, $"Quest {at}");
        var stage = document.Create("quest-stage", row, null, "text-xs", "text-ink-300");
        Text(document, stage, $"Stage {at % 3}");
        count += 5;
        for (var step = 0; step < 4; step++) {
            var classes = (step == 0 ? "text-xs text-done" : "text-xs text-ink-200").Split(' ');
            var objective = document.Create("objective-row", row, null, "flex", "items-center", "justify-between", "gap-2");
            var label = document.Create("objective-text", objective, null, classes);
            Text(document, label, $"Objective {step}");
            var tally = document.Create("objective-count", objective, null, classes);
            Text(document, tally, $"{step}");
            Text(document, tally, " / ");
            Text(document, tally, "4");
            count += 7;
        }
    }
    return count;
}

// The tree again, its moving text set by effects reading signals.
int BoundByHand(UiDocument document, Signal<string>[] titles, Signal<int>[] haves, List<Effect> effects) {
    var head = document.Create("tracker-head", document.Root, null, "text-sm", "font-semibold", "text-ink-200", "px-2");
    Text(document, head, "Quests");
    for (var at = 0; at < 20; at++) {
        var rowClasses = (at % 4 == 0 ? "quest ready flex flex-col gap-1 px-2 py-1" : "quest flex flex-col gap-1 px-2 py-1").Split(' ');
        var row = document.Create("quest-row", document.Root, null, rowClasses);
        var title = document.Create("quest-title", row, null, "text-sm", "font-medium", "text-parchment");
        var titleSignal = titles[at];
        var titleText = Text(document, title, titleSignal.Value);
        effects.Add(new Effect(() => titleText.Text = titleSignal.Value, document.Effects));
        var stage = document.Create("quest-stage", row, null, "text-xs", "text-ink-300");
        Text(document, stage, $"Stage {at % 3}");
        for (var step = 0; step < 4; step++) {
            var classes = (step == 0 ? "text-xs text-done" : "text-xs text-ink-200").Split(' ');
            var objective = document.Create("objective-row", row, null, "flex", "items-center", "justify-between", "gap-2");
            var label = document.Create("objective-text", objective, null, classes);
            Text(document, label, $"Objective {step}");
            var tally = document.Create("objective-count", objective, null, classes);
            var have = haves[at * 4 + step];
            var haveText = Text(document, tally, $"{have.Value}");
            effects.Add(new Effect(() => haveText.Text = $"{have.Value}", document.Effects));
            Text(document, tally, " / ");
            Text(document, tally, "4");
        }
    }
    return effects.Count;
}

Signal<string>[] Titles() => Enumerable.Range(0, 20).Select(at => new Signal<string>($"Quest {at}")).ToArray();

Signal<int>[] Haves() => Enumerable.Range(0, 80).Select(at => new Signal<int>(at % 4)).ToArray();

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

Measure("parsingADocument", () => {
    var tree = SyntaxTree.ParseText(text);
    return $"{tree.Diagnostics.Count}";
});

Measure("bindingADocument", () => {
    var tree = SyntaxTree.ParseText(text);
    var bound = Binder.Bind(tree, out var diagnostics);
    return $"{bound is not null} {diagnostics.Length}";
});

Measure("buildingADocumentIntoATree", () => {
    using var document = new UiDocument(1280, 800);
    return $"{ByHand(document)}";
});

Measure("buildingTheSameTreeByHand", () => {
    using var document = new UiDocument(1280, 800);
    return $"{ByHand(document)}";
});

var boundTitles = Titles();
var boundHaves = Haves();

Measure("buildingABoundDocument", () => {
    using var document = new UiDocument(1280, 800);
    var effects = new List<Effect>();
    var bindings = BoundByHand(document, boundTitles, boundHaves, effects);
    document.Effects.Flush();
    foreach (var effect in effects) {
        effect.Dispose();
    }
    return $"{bindings}";
});

var updateDocument = new UiDocument(1280, 800);
var updateHaves = Haves();
BoundByHand(updateDocument, Titles(), updateHaves, []);
updateDocument.Effects.Flush();
var turn = 0;

Measure("updatingABoundDocument", () => {
    turn++;
    foreach (var have in updateHaves) {
        have.Value = turn;
    }
    return $"{updateDocument.Effects.Flush()}";
});
