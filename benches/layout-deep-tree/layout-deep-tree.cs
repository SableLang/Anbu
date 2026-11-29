// Port of layout-deep-tree.sb to the C# this module came from, so that the
// two can be compared in time and in allocations (issue #20: Vixen used
// `NativeArray` here and the port uses Sable's own owned arrays).
//
// It is not built by this repository — Anbu depends on nothing but the
// Sable toolchain — and is run against Vixen itself:
//
//     cd /path/to/Vixen && dotnet new console -o /tmp/layout-bench
//     cd /tmp/layout-bench
//     dotnet add reference ../../Vixen/Core/Vixen.Ui.Layout/Vixen.Ui.Layout.csproj
//     cp .../layout-deep-tree.cs Program.cs && dotnet run -c Release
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
    tree.SetFlexDirection(node, level % 2 == 0 ? FlexDirection.Row : FlexDirection.Column);
    tree.SetPadding(node, Edge.All, StyleLength.Points(2f));
    tree.SetGap(node, Gutter.All, StyleLength.Points(3f));
    if (level == 0) {
        tree.SetDimension(node, Dimension.Width, StyleLength.Points(1280f));
        tree.SetDimension(node, Dimension.Height, StyleLength.Points(720f));
    } else if (level % 3 == 0) {
        tree.SetFlexGrow(node, 1f);
    } else {
        tree.SetDimension(node, Dimension.Width, StyleLength.Percent(50f));
        tree.SetDimension(node, Dimension.Height, StyleLength.Percent(50f));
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
