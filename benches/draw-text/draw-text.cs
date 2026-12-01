// Port of draw-text.sb's 'replayingAScreenfulOfText': the same screenful of
// text — 48 lines of "The quick brown fox jumps over the lazy dog. " four
// times, 180 glyphs a line, in SableTestSans at 13 px to the em, on a 1280
// by 800 white surface, line `row` on the baseline row * 16 + 13 from x = 8,
// colour #1B1B1F, one run a line — drawn by Vixen's software text path, the
// one its UI tests draw with (UiTest.Capture): the runs recorded into a
// Vixen.Ui DrawList as DrawnLayerTextTests records one, shaped by
// Vixen.Ui.Text's TextShaper (HarfBuzz) and placed by TextRun.Place, then
// UiGeometryBuilder.Build over a GlyphFieldCache and
// SoftwareUiRasterizer.Render.
//
//     dotnet run -c Release draw-text.cs
//
// It is not built by this repository, which depends on nothing but the
// Sable toolchain: the #:project line below names Vixen.Ui.Testing in a
// Vixen checkout beside this repository's (~/Projects/Vixen next to
// ~/Projects/SableLang/Anbu); run it from this directory, from a copy with
// the path changed if the checkouts are elsewhere. What it prints is the
// time for one frame (geometry built and rendered), the bytes a frame
// allocates (GC.GetAllocatedBytesForCurrentThread), and the check string.
// A frame is measured after a warm-up frame has filled the glyph atlas, as
// the Sable benchmark measures one after its outlines are read.
//
// How far the two are the same work. Both start from the same recorded
// runs (the same glyphs at the same pen positions) and end with the same
// picture size. In between they differ in kind:
//
//  - Vixen draws text from multi-channel signed distance fields. A frame is
//    UiGeometryBuilder turning each glyph into a textured quad (GPU vertex
//    and index lists, batches), then SoftwareUiRasterizer doing the
//    fragment shaders' arithmetic on the CPU: for each pixel of each quad, a
//    bilinear sample of the field and a median, into a float RGBA target,
//    then the store to eight bits. Render also clears and converts the
//    whole 1280 by 800 surface, and allocates that target (16 MB of floats)
//    and the byte picture (4 MB) on every call: that is its API, and those
//    allocations are in the bytes below.
//  - Anbu's SoftwareBackEnd puts each glyph's outline in place and fills it
//    with a coverage rasteriser into an 8-bit canvas that is reused.
//
// So the time compares two ways of getting the same text onto a CPU
// surface, not one algorithm in two languages. The glyph count must match
// the Sable benchmark's (8640). The ink will not match exactly: a field
// sampled at 13 px rounds edges differently from exact coverage, and Vixen
// blends in its own (linear, premultiplied float) arithmetic. The colour is
// handed to Vixen as the bytes #1B1B1F say, with no sRGB decode, which is
// what makes its byte store give #1B1B1F back where a glyph is solid.
#:project ../../../../Vixen/Core/Vixen.Ui.Testing/Vixen.Ui.Testing.csproj
#:property Optimize=true

using System.Diagnostics;
using System.Globalization;
using Vixen.Core.Imaging;
using Vixen.Core.Mathematics;
using Vixen.Ui;
using Vixen.Ui.Rendering;
using Vixen.Ui.Testing.Visual;
using Vixen.Ui.Text;
using Vixen.Ui.Text.Rasterizing;

const int Lines = 48;
const int Width = 1280;
const int Height = 800;
const float Size = 13f;
const string Sentence = "The quick brown fox jumps over the lazy dog. ";

var fonts = Path.Combine(AppContext.GetData("EntryPointFileDirectoryPath") as string ?? ".", "..", "..", "tests", "fonts");
var font = FontFace.Load(File.ReadAllBytes(Path.Combine(fonts, "SableTestSans.ttf")));
var text = string.Concat(Enumerable.Repeat(Sentence, 4));

// The screenful recorded, once: the line shaped once and placed from the
// run's origin, one Text command a line at its pen and baseline.
var run = new TextRun(font, TextShaper.Shape(font, text, ParagraphDirection.LeftToRight), Size);
var placed = new List<PositionedGlyph>();
run.Place(placed);
var colour = new Color4(0x1B / 255f, 0x1B / 255f, 0x1F / 255f, 1f);
var list = new DrawList();
list.BeginFrame();
var face = list.AddFont(font);
for (var row = 0; row < Lines; row++) {
    list.Add(new DrawCommand(DrawCommandKind.Text, 8f, row * 16f + 13f, run.Width, run.Height, colour, 0f, 0f) {
        Offset = list.AddGlyphs(placed),
        Length = placed.Count,
        Font = face,
        FontSize = Size,
    });
}
list.EndFrame();
var glyphCount = list.Glyphs.Count;

var glyphs = new GlyphFieldCache(new GlyphAtlas(1024, 1024));
var geometry = new UiGeometryBuilder();
var viewport = new Rectangle(0, 0, Width, Height);

Bitmap Frame() {
    var frame = geometry.Build(list, glyphs, viewport);
    return SoftwareUiRasterizer.Render(frame, glyphs.Atlas, Width, Height, Color4.White);
}

// The warm-up frame fills the atlas; then a few more, so that the methods
// are compiled before anything is measured.
var picture = Frame();
for (var i = 0; i < 20; i++) {
    picture = Frame();
}

var before = GC.GetAllocatedBytesForCurrentThread();
picture = Frame();
var perFrame = GC.GetAllocatedBytesForCurrentThread() - before;

const int Rounds = 200;
var watch = Stopwatch.StartNew();
for (var i = 0; i < Rounds; i++) {
    picture = Frame();
}
watch.Stop();

CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
Console.WriteLine($"{watch.Elapsed.TotalMicroseconds / Rounds:F2} us a frame, allocations {perFrame} B a frame");
Console.WriteLine($"check: {glyphCount} glyphs, {Ink(picture)} px of ink");
if (geometry.DroppedGlyphs != 0) {
    Console.WriteLine($"warning: {geometry.DroppedGlyphs} glyphs dropped");
}

// How much ink the picture holds, as draw-text.sb's `ink` counts it.
static long Ink(Bitmap image) {
    var sum = 0L;
    for (var i = 0; i < image.Pixels.Length; i += 4) {
        sum += 255 - image.Pixels[i];
    }

    return sum / 255;
}
