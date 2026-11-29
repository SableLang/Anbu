// Port of block-margin-collapse.sb to the C# this module came from, so
// that the two can be compared in time and in allocations (issue #31: the
// three extra outputs a layout now carries out of itself are what margin
// collapsing costs, and they are on every node of every tree).
//
// It is not built by this repository — Anbu depends on nothing but the
// Sable toolchain — and is run against Vixen itself:
//
//     cd /path/to/Vixen && dotnet new console -o /tmp/block-bench
//     cd /tmp/block-bench
//     dotnet add reference ../../Vixen/Core/Vixen.Ui.Layout/Vixen.Ui.Layout.csproj
//     cp .../block-margin-collapse.cs Program.cs && dotnet run -c Release
//
// What it prints is the median of the samples, the allocations an
// iteration makes (`GC.GetAllocatedBytesForCurrentThread`), and the check
// string, which must be the one the Sable benchmark prints.

using System.Diagnostics;
using Vixen.Ui.Layout;

const int Depth = 10;
const int Branching = 2;

static LayoutNodeId Build(LayoutTree tree, int level) {
    var node = tree.CreateNode();
    tree.SetDisplay(node, Display.Block);
    tree.SetMargin(node, Edge.Top, StyleLength.Points(level % 4 * 3f));
    tree.SetMargin(node, Edge.Bottom, StyleLength.Points((level + 2) % 5 * 2f));
    if (level == 0) {
        tree.SetDimension(node, Dimension.Width, StyleLength.Points(1280f));
    } else if (level % 3 == 0) {
        tree.SetBorder(node, Edge.Top, StyleLength.Points(1f));
        tree.SetPadding(node, Edge.All, StyleLength.Points(2f));
    } else if (level % 5 == 0) {
        tree.SetMinDimension(node, Dimension.Height, StyleLength.Points(8f));
    }

    if (level == Depth) {
        tree.SetDimension(node, Dimension.Height, StyleLength.Points(6f));
    }

    if (level < Depth) {
        for (var i = 0; i < Branching; i++) {
            tree.AddChild(node, Build(tree, level + 1));
        }
    }

    return node;
}

static int Pass(LayoutTree tree, LayoutNodeId root) {
    tree.Invalidate(root);
    tree.CalculateLayout(root, float.NaN, float.NaN, Direction.Ltr);
    return (int)tree.GetWidth(root) + (int)tree.GetHeight(root);
}

using var tree = new LayoutTree();
var root = Build(tree, 0);
var check = $"{Pass(tree, root)} over {tree.NodeCount} nodes";

// Warm up: the first passes pay for the jit and for the measurement cache
// filling up.
for (var i = 0; i < 20; i++) {
    _ = Pass(tree, root);
}

var samples = new double[15];
for (var sample = 0; sample < samples.Length; sample++) {
    var before = Stopwatch.GetTimestamp();
    for (var i = 0; i < 2; i++) {
        _ = Pass(tree, root);
    }

    samples[sample] = (Stopwatch.GetTimestamp() - before) * 1000.0 / Stopwatch.Frequency / 2.0;
}

Array.Sort(samples);
var allocatedBefore = GC.GetAllocatedBytesForCurrentThread();
_ = Pass(tree, root);
var allocated = GC.GetAllocatedBytesForCurrentThread() - allocatedBefore;

Console.WriteLine($"median {samples[samples.Length / 2]:F3} ms, allocations {allocated} B an iteration");
Console.WriteLine($"check: {check}");
