// Port of text-shape.sb: the same paragraph in the same two fonts, shaped by
// Vixen's own text stack, which Anbu.Text is ported from: the paragraph cut
// between the fonts by grapheme cluster as Vixen's FontRegistry.Cover cuts
// it (copied below, since it lives in Vixen.Ui), then each span shaped by
// Vixen.Ui.Text's TextShaper.Shape, which itemises it by bidi level and
// script and shapes each item with HarfBuzz.
//
//     dotnet run -c Release text-shape.cs
//
// It is not built by this repository, which depends on nothing but the
// Sable toolchain: the #:project line below names Vixen.Ui.Text in a Vixen
// checkout beside this repository's (~/Projects/Vixen next to
// ~/Projects/SableLang/Anbu); run it from this directory, from a copy with
// the path changed if the checkouts are elsewhere. What it prints is the
// time to shape the paragraph once, the bytes that allocates
// (GC.GetAllocatedBytesForCurrentThread), and the check string, which must
// be the one the Sable benchmark prints.
#:project ../../../../Vixen/Core/Vixen.Ui.Text/Vixen.Ui.Text.csproj
#:property Optimize=true

using System.Diagnostics;
using Vixen.Ui.Text;

const string Paragraph =
    "Typography is the craft of arranging type to make written language legible, readable and appealing. "
    + "Типографика - это искусство оформления текста, его набора и вёрстки. "
    + "Η τυπογραφία είναι η τέχνη της διάταξης των γραμμάτων στη σελίδα. "
    + "日本語の文字は漢字とかなで書かれます。"
    + "Kerning, ligatures and the shapes of AVAWAY are the shaper's work; finding the font is the toolkit's. "
    + "Шрифт выбирается для каждого кластера графем. "
    + "Κάθε γλώσσα έχει τους δικούς της κανόνες. "
    + "漢字かな文字。";

var fonts = Path.Combine(AppContext.GetData("EntryPointFileDirectoryPath") as string ?? ".", "..", "..", "tests", "fonts");
var sans = FontFace.Load(File.ReadAllBytes(Path.Combine(fonts, "SableTestSans.ttf")));
var cjk = FontFace.Load(File.ReadAllBytes(Path.Combine(fonts, "SableTestCid.otf")));
FontFace[] chain = [sans, cjk];
var spans = new List<(FontFace Font, int Start, int Length)>();
var boundaries = new List<int>();

(int Glyphs, float Advance) Shape() {
    Cover(Paragraph, chain, spans, boundaries);
    var glyphs = 0;
    var advance = 0f;
    foreach (var span in spans) {
        var shaped = TextShaper.Shape(span.Font, Paragraph.Substring(span.Start, span.Length));
        foreach (var run in shaped.Runs) {
            glyphs += run.Glyphs.Count;
        }
        advance += shaped.Advance * 16f / span.Font.UnitsPerEm;
    }
    return (glyphs, advance);
}

// Warm up, so that the methods are compiled before anything is measured.
var result = Shape();
for (var i = 0; i < 2000; i++) {
    result = Shape();
}

const int Iterations = 5000;
var before = GC.GetAllocatedBytesForCurrentThread();
var clock = Stopwatch.StartNew();
for (var i = 0; i < Iterations; i++) {
    result = Shape();
}
clock.Stop();
var allocated = GC.GetAllocatedBytesForCurrentThread() - before;

Console.WriteLine($"shaping a paragraph   {clock.Elapsed.TotalMicroseconds / Iterations:F2} us, {allocated / Iterations} bytes");
Console.WriteLine($"check: {result.Glyphs} glyphs, {(int)MathF.Round(result.Advance)} px");

// Vixen.Ui's FontRegistry.Cover, its three rules kept: by grapheme cluster,
// a cluster nothing covers to the head of the chain, neighbours of one face
// merged. (Anbu's FontChain.cover adds a fourth: a cluster no font draws
// visibly goes with its neighbour. The paragraph has none.)
static void Cover(string text, FontFace[] chain, List<(FontFace, int, int)> into, List<int> boundaries) {
    into.Clear();
    if (Covers(chain[0], text, 0, text.Length)) {
        into.Add((chain[0], 0, text.Length));
        return;
    }
    boundaries.Clear();
    GraphemeBreaker.Collect(text, boundaries);
    for (var i = 0; i + 1 < boundaries.Count; i++) {
        var start = boundaries[i];
        var length = boundaries[i + 1] - start;
        var font = chain[0];
        foreach (var candidate in chain) {
            if (Covers(candidate, text, start, length)) {
                font = candidate;
                break;
            }
        }
        if (into.Count > 0 && ReferenceEquals(into[^1].Item1, font)) {
            into[^1] = (font, into[^1].Item2, into[^1].Item3 + length);
        } else {
            into.Add((font, start, length));
        }
    }
}

static bool Covers(FontFace font, string text, int start, int length) {
    var end = start + length;
    for (var i = start; i < end;) {
        if (char.IsHighSurrogate(text[i]) && i + 1 < end && char.IsLowSurrogate(text[i + 1])) {
            if (!font.Supports(char.ConvertToUtf32(text[i], text[i + 1]))) {
                return false;
            }
            i += 2;
            continue;
        }
        if (!font.Supports(text[i])) {
            return false;
        }
        i++;
    }
    return true;
}
