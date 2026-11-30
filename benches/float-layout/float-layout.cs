// Port of float-layout.sb to the C# this module came from, so that the two
// can be compared in time and in allocations (issue #33: floats are the
// part of block layout whose cost is not local, and Vixen bypasses the
// measurement cache for every box of a tree that has one).
//
// It is not built by this repository — Anbu depends on nothing but the
// Sable toolchain — and is run against Vixen itself:
//
//     cd /path/to/Vixen && dotnet new console -o /tmp/float-bench
//     cd /tmp/float-bench
//     dotnet add reference ../../Vixen/Core/Vixen.Ui.Layout/Vixen.Ui.Layout.csproj
//     cp .../float-layout.cs Program.cs && dotnet run -c Release
//
// What it prints is the median of the samples, the allocations an
// iteration makes (`GC.GetAllocatedBytesForCurrentThread`), and the check
// string, which must be the one the Sable benchmark prints.

using System.Diagnostics;
using Vixen.Ui.Layout;

const int Depth = 8;
const int Branching = 2;

static LayoutNodeId Child(LayoutTree tree, LayoutNodeId parent) {
    var node = tree.CreateNode();
    tree.SetDisplay(node, Display.Block);
    tree.AddChild(parent, node);
    return node;
}

static LayoutNodeId Build(LayoutTree tree, int level) {
    var node = tree.CreateNode();
    tree.SetDisplay(node, Display.Block);
    tree.SetMargin(node, Edge.Bottom, StyleLength.Points(level % 3 * 2f));
    if (level == 0) {
        tree.SetDimension(node, Dimension.Width, StyleLength.Points(1280f));
    } else if (level % 4 == 0) {
        tree.SetPadding(node, Edge.All, StyleLength.Points(2f));
    }

    if (level == Depth) {
        tree.SetDimension(node, Dimension.Height, StyleLength.Points(6f));
        return node;
    }

    var thumbnail = Child(tree, node);
    tree.SetFloat(thumbnail, FloatSide.Left);
    tree.SetDimension(thumbnail, Dimension.Width, StyleLength.Points(40f + level % 3 * 10f));
    tree.SetDimension(thumbnail, Dimension.Height, StyleLength.Points(30f));
    tree.SetMargin(thumbnail, Edge.Right, StyleLength.Points(4f));
    if (level % 2 == 0) {
        var aside = Child(tree, node);
        tree.SetFloat(aside, FloatSide.Right);
        tree.SetDimension(aside, Dimension.Width, StyleLength.Points(60f));
        tree.SetDimension(aside, Dimension.Height, StyleLength.Points(50f));
    }

    var paragraph = Child(tree, node);
    tree.SetMargin(paragraph, Edge.Top, StyleLength.Points(4f));
    tree.SetDimension(paragraph, Dimension.Height, StyleLength.Points(12f));

    var card = Child(tree, node);
    tree.SetOverflow(card, Overflow.Hidden);
    tree.SetPadding(card, Edge.All, StyleLength.Points(3f));
    tree.SetDimension(card, Dimension.Height, StyleLength.Points(16f));

    for (var i = 0; i < Branching; i++) {
        tree.AddChild(node, Build(tree, level + 1));
    }

    var footer = Child(tree, node);
    tree.SetClear(footer, Clear.Both);
    tree.SetDimension(footer, Dimension.Height, StyleLength.Points(4f));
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

// Warm up: the first passes pay for the jit.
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
