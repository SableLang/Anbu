// SPDX-FileCopyrightText: Copyright (c) Rikarin
// SPDX-License-Identifier: Apache-2.0

// The C# this benchmark is ported from: the same document's classes through
// Vixen.Ui.Styling.Utilities' own generator, so the comparison is against
// Vixen itself rather than against a guess.
//
// It is not built by this repository — Anbu depends on nothing but the Sable
// toolchain — and is run against Vixen itself:
//
//     dotnet new console -o /tmp/generation-bench && cd /tmp/generation-bench
//     dotnet add reference ~/Projects/Vixen/Core/Vixen.Ui.Styling.Utilities/Vixen.Ui.Styling.Utilities.csproj
//     cp .../generation.cs Program.cs && dotnet run -c Release
//
// What it prints is the mean, the median and the floor of the samples, the
// allocations an iteration makes (`GC.GetAllocatedBytesForCurrentThread`),
// and the rule count and sheet length — which must be what the Sable
// benchmark checks, and are: the two generators write the same sheet byte
// for byte.

using System.Diagnostics;
using Vixen.Ui.Styling.Utilities;

string[] document = [
    "flex", "flex-col", "flex-row", "items-center", "items-start", "justify-between", "justify-center", "gap-2",
    "gap-4", "gap-x-6", "gap-y-1", "grid", "grid-cols-3", "grid-cols-12", "col-span-2", "col-span-full",
    "row-span-2", "auto-rows-fr", "place-items-center", "p-0", "p-1", "p-2", "p-4", "p-6",
    "px-2", "px-4", "py-1", "py-2", "pt-3", "pb-8", "pl-0.5", "pr-px",
    "m-0", "m-auto", "mx-auto", "my-4", "-mt-2", "mb-6", "ml-1.5", "-mr-4",
    "w-full", "w-1/2", "w-2/3", "w-64", "w-[calc(100%-2rem)]", "h-8", "h-screen", "h-full",
    "min-w-0", "min-h-dvh", "max-w-md", "max-h-96", "size-10", "basis-1/3", "text-xs", "text-sm",
    "text-base", "text-lg/7", "text-2xl", "font-medium", "font-semibold", "font-bold", "leading-tight", "tracking-1",
    "text-left", "text-center", "truncate", "whitespace-nowrap", "uppercase", "italic", "underline", "line-clamp-2",
    "text-slate-500", "text-white", "text-red-500/80", "bg-white", "bg-slate-50", "bg-blue-500", "bg-black/50", "bg-emerald-500/[0.35]",
    "border", "border-2", "border-t", "border-slate-200", "border-red-500/40", "rounded", "rounded-md", "rounded-lg",
    "rounded-full", "rounded-t-xl", "shadow-sm", "shadow-lg", "ring-2", "ring-blue-500/50", "ring-offset-2", "outline-none",
    "opacity-75", "hover:bg-blue-600", "hover:text-white", "hover:shadow-md", "focus:ring-4", "focus-visible:outline-2", "active:scale-95", "disabled:opacity-50",
    "group-hover:visible", "peer-checked:bg-blue-500", "first:pt-0", "last:pb-0", "odd:bg-slate-50", "md:flex", "md:grid-cols-2", "md:p-8",
    "lg:grid-cols-4", "lg:px-12", "sm:text-base", "max-md:hidden", "dark:bg-slate-900", "dark:text-slate-100", "@md:flex-row", "@container",
    "space-y-4", "space-x-2", "divide-y", "divide-slate-200", "relative", "absolute", "inset-0", "top-2",
    "-left-4", "z-10", "overflow-hidden", "overflow-y-auto", "transition", "duration-200", "ease-in-out", "translate-x-1/2",
    "-translate-y-2", "rotate-45", "scale-105", "blur-sm", "backdrop-blur-md", "from-blue-500", "via-sky-400", "to-emerald-500",
    "bg-linear-to-r", "cursor-pointer", "select-none", "pointer-events-none", "aria-selected:bg-blue-50", "data-[state=open]:rotate-180", "[&>*]:mb-2", "[mask-type:luminance]",
    "sr-only",
];

var generator = new UtilityGenerator(ThemeTokens.CreateDefault());
var sheet = generator.Generate(document);
Console.WriteLine($"check: {generator.RuleCount} rules, {System.Text.Encoding.UTF8.GetByteCount(sheet)} bytes");

Measure("generating a document's utilities", () => generator.Generate(document).Length);

static void Measure(string name, Func<int> body) {
    for (var warm = 0; warm < 200; warm++) {
        body();
    }
    const int iterations = 200;
    var samples = new List<double>();
    long allocated = 0;
    for (var sample = 0; sample < 15; sample++) {
        var before = GC.GetAllocatedBytesForCurrentThread();
        var clock = Stopwatch.StartNew();
        for (var i = 0; i < iterations; i++) {
            body();
        }
        clock.Stop();
        allocated = (GC.GetAllocatedBytesForCurrentThread() - before) / iterations;
        samples.Add(clock.Elapsed.TotalMicroseconds / iterations);
    }
    samples.Sort();
    Console.WriteLine(
        $"{name}: mean {samples.Average():F1} µs, median {samples[samples.Count / 2]:F1} µs, floor {samples[0]:F1} µs, "
        + $"{allocated} B allocated an iteration"
    );
}
