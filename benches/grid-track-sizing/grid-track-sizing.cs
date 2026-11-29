// Port of grid-track-sizing.sb to the C# this module came from, so that
// the two can be compared in time and in allocations (issue #30: § 12
// walks the items once per span group per round, and the track lists are
// the one style field that is not a fixed number of bytes).
//
// It is not built by this repository — Anbu depends on nothing but the
// Sable toolchain — and is run against Vixen itself:
//
//     cd /path/to/Vixen && dotnet new console -o /tmp/grid-bench
//     cd /tmp/grid-bench
//     dotnet add reference ../../Vixen/Core/Vixen.Ui.Layout/Vixen.Ui.Layout.csproj
//     cp .../grid-track-sizing.cs Program.cs && dotnet run -c Release
//
// What it prints is the median of the samples, the allocations an
// iteration makes (`GC.GetAllocatedBytesForCurrentThread`), and the check
// string, which must be the one the Sable benchmark prints.
//
// ⚠ The two stores keep a track list in different places, and that is the
// one difference between these programs that is not a spelling. Both keep
// it off the style and write it through the TREE. Vixen's `LayoutStyle`
// carries an (offset, count) handle into a `TrackArena` the tree owns
// (`SetGridTemplateColumns(node, …)`). Anbu keeps a per-node `GridStyle`
// value in a table beside the styles (`setGridStyle(node, …)`), because
// `LayoutTree.setStyle` hands a style around BY VALUE, so an arena offset
// in one would be shared by two nodes. So the allocation this benchmark
// compares is not like for like on that axis by construction: the arena is
// two allocations for the whole tree and the table is one buffer per
// distinct list. The comparison that matters is the PASS (neither store
// allocates while laying out), and the build is outside the loop in both.

using System.Diagnostics;
using Vixen.Ui.Layout;

const int OuterRows = 16;
const int OuterColumns = 4;
const int InnerRows = 2;
const int InnerColumns = 2;

static readonly GridTrackSize[] WideColumns = [
    GridTrackSize.Single(GridSizingFunction.Points(40f)),
    GridTrackSize.Single(GridSizingFunction.Flex(1f)),
    GridTrackSize.MinMax(GridSizingFunction.Points(20f), GridSizingFunction.Auto),
    GridTrackSize.Single(GridSizingFunction.MaxContent)
];

static readonly GridTrackSize[] NarrowColumns = [
    GridTrackSize.Single(GridSizingFunction.Flex(1f)),
    GridTrackSize.MinMax(GridSizingFunction.Points(10f), GridSizingFunction.MaxContent)
];

static readonly GridTrackSize[] TwoAutoRows = [GridTrackSize.Auto, GridTrackSize.Auto];
static readonly GridTrackSize[] OneAutoRow = [GridTrackSize.Auto];

static LayoutNodeId Leaf(LayoutTree tree, int ordinal) {
    var node = tree.CreateNode();
    tree.SetDimension(node, Dimension.Width, StyleLength.Points(ordinal % 5 * 4f + 8f));
    tree.SetDimension(node, Dimension.Height, StyleLength.Points(ordinal % 3 * 5f + 6f));
    if (ordinal % 7 == 0) {
        tree.SetAlignSelf(node, Align.Baseline);
        tree.SetPadding(node, Edge.Top, StyleLength.Points(3f));
    }

    return node;
}

static LayoutNodeId Grid(LayoutTree tree, int columns, int rows, int level) {
    var node = tree.CreateNode();
    tree.SetDisplay(node, Display.Grid);
    tree.SetGridTemplateColumns(node, columns == 4 ? WideColumns : NarrowColumns);
    tree.SetGridTemplateRows(node, rows == 2 ? TwoAutoRows : OneAutoRow);
    tree.SetGridAutoRows(node, OneAutoRow);
    tree.SetGap(node, Gutter.Column, StyleLength.Points(8f));
    tree.SetGap(node, Gutter.Row, StyleLength.Points(4f));
    if (level == 0) {
        tree.SetDimension(node, Dimension.Width, StyleLength.Points(1280f));
    }

    return node;
}

static LayoutNodeId Build(LayoutTree tree) {
    var root = Grid(tree, OuterColumns, 0, 0);

    for (var card = 0; card < OuterRows * OuterColumns; card++) {
        var cardNode = Grid(tree, InnerColumns, InnerRows, 1);
        if (card % 9 == 0) {
            tree.SetGridPlacement(cardNode, Edge.Right, GridPlacement.Span(2));
        }

        tree.AddChild(root, cardNode);

        for (var row = 0; row < InnerRows * InnerColumns; row++) {
            var rowNode = Grid(tree, InnerColumns, 0, 2);
            tree.AddChild(cardNode, rowNode);

            for (var cell = 0; cell < InnerColumns; cell++) {
                tree.AddChild(rowNode, Leaf(tree, card + row + cell));
            }
        }
    }

    return root;
}

static int Pass(LayoutTree tree, LayoutNodeId root) {
    tree.Invalidate(root);
    tree.CalculateLayout(root, float.NaN, float.NaN, Direction.Ltr);
    return (int)tree.GetWidth(root) + (int)tree.GetHeight(root);
}

using var tree = new LayoutTree();
var root = Build(tree);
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
