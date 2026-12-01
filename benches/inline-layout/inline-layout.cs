// Port of inline-layout.sb to the C# this module came from, so that the two
// can be compared in time and in allocations (issue #32: inline formatting,
// line boxes, struts and fragments).
//
// It is not built by this repository — Anbu depends on nothing but the
// Sable toolchain — and is run against Vixen itself:
//
//     cd /path/to/Vixen && dotnet new console -o /tmp/inline-bench
//     cd /tmp/inline-bench
//     dotnet add reference ../../Vixen/Core/Vixen.Ui.Layout/Vixen.Ui.Layout.csproj
//     cp .../inline-layout.cs Program.cs && dotnet run -c Release
//
// What it prints is the median of the samples, the allocations an
// iteration makes (`GC.GetAllocatedBytesForCurrentThread`), and the check
// string, which must be the one the Sable benchmark prints. Vixen has no
// `justify` (it refuses it), so the fourth paragraph in each cycle is
// `start`, which is what Anbu lays a justified line of whole boxes out as.

using System.Diagnostics;
using Vixen.Ui.Layout;

const int Paragraphs = 48;
const int ItemsPerParagraph = 60;

static void Word(LayoutTree tree, LayoutNodeId parent, float width, bool raised) {
    var node = tree.CreateNode();
    tree.SetDisplay(node, Display.Inline);
    if (raised) {
        tree.SetVerticalAlign(node, VerticalAlign.Super);
    }

    tree.SetMeasureFunction(node, (in MeasureRequest request) => new LayoutSize(width, 16f));
    tree.SetBaselineFunction(node, (_, _, _, _) => 12f);
    tree.AddChild(parent, node);
}

static LayoutNodeId Build(LayoutTree tree, List<LayoutNodeId> spans) {
    var root = tree.CreateNode();
    tree.SetDisplay(root, Display.Block);
    tree.SetDimension(root, Dimension.Width, StyleLength.Points(960f));
    var strut = new StrutMetrics(14f, 6f, 12f, 4f, 6f, 3f, 5f);
    TextAlign[] aligns = [TextAlign.Start, TextAlign.Center, TextAlign.End, TextAlign.Start];
    for (var p = 0; p < Paragraphs; p++) {
        var paragraph = tree.CreateNode();
        tree.SetDisplay(paragraph, Display.Block);
        tree.SetMargin(paragraph, Edge.Bottom, StyleLength.Points(8f));
        tree.SetTextAlign(paragraph, aligns[p % 4]);
        tree.SetStrut(paragraph, strut);
        tree.AddChild(root, paragraph);
        for (var i = 0; i < ItemsPerParagraph; i++) {
            var width = 18f + (i * 7 + p * 3) % 40;
            if (p % 4 == 3 && i == ItemsPerParagraph / 2) {
                var figure = tree.CreateNode();
                tree.SetDisplay(figure, Display.Block);
                tree.SetDimension(figure, Dimension.Width, StyleLength.Points(200f));
                tree.SetDimension(figure, Dimension.Height, StyleLength.Points(40f));
                tree.AddChild(paragraph, figure);
            } else if (i % 7 == 3) {
                var span = tree.CreateNode();
                tree.SetDisplay(span, Display.Inline);
                tree.SetPadding(span, Edge.Left, StyleLength.Points(3f));
                tree.SetPadding(span, Edge.Right, StyleLength.Points(3f));
                tree.SetBorder(span, Edge.Left, StyleLength.Points(1f));
                tree.SetBorder(span, Edge.Right, StyleLength.Points(1f));
                tree.AddChild(paragraph, span);
                spans.Add(span);
                for (var w = 0; w < 4; w++) {
                    Word(tree, span, width + w * 5f, false);
                }
            } else if (i % 11 == 5) {
                var badge = tree.CreateNode();
                tree.SetDisplay(badge, Display.InlineBlock);
                tree.SetVerticalAlign(badge, VerticalAlign.Middle);
                tree.SetDimension(badge, Dimension.Width, StyleLength.Points(30f));
                tree.SetDimension(badge, Dimension.Height, StyleLength.Points(14f));
                tree.AddChild(paragraph, badge);
            } else {
                Word(tree, paragraph, width, i % 13 == 6);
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
var spans = new List<LayoutNodeId>();
var root = Build(tree, spans);
var size = Pass(tree, root);
var fragments = 0;
foreach (var span in spans) {
    fragments += tree.GetFragmentCount(span);
}

var check = $"{size} over {tree.NodeCount} nodes, {fragments} fragments of {spans.Count} spans";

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
