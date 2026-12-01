// Port of text-wrap.sb: the same paragraph in the same font, shaped once by
// Vixen's TextShaper and wrapped by Vixen's LineWrapper, which Anbu.Text's
// LineWrapper is ported from (Vixen's has its own UAX #14 breaker, Anbu's
// is Sable.Text's).
//
//     dotnet run -c Release text-wrap.cs
//
// It is not built by this repository, which depends on nothing but the
// Sable toolchain: the #:project line below names Vixen.Ui.Text in a Vixen
// checkout beside this repository's (~/Projects/Vixen next to
// ~/Projects/SableLang/Anbu); run it from this directory, from a copy with
// the path changed if the checkouts are elsewhere. What it prints is the
// time to wrap the paragraph once, the bytes that allocates
// (GC.GetAllocatedBytesForCurrentThread), and the check string, which must
// be the one the Sable benchmark prints.
#:project ../../../../Vixen/Core/Vixen.Ui.Text/Vixen.Ui.Text.csproj
#:property Optimize=true

using System.Diagnostics;
using System.Text;
using Vixen.Ui.Text;

const string Sentences =
    "Typography is the craft of arranging type to make written language legible, readable and appealing. "
    + "Типографика - это искусство оформления текста, его набора и вёрстки. "
    + "Η τυπογραφία είναι η τέχνη της διάταξης των γραμμάτων στη σελίδα. "
    + "Kerning, ligatures and the shapes of AVAWAY are the shaper's work; where a line ends is the wrapper's. ";

var builder = new StringBuilder();
for (var i = 0; i < 20; i++) {
    builder.Append(Sentences);
}
var paragraph = builder.ToString();

var fonts = Path.Combine(AppContext.GetData("EntryPointFileDirectoryPath") as string ?? ".", "..", "..", "tests", "fonts");
var sans = FontFace.Load(File.ReadAllBytes(Path.Combine(fonts, "SableTestSans.ttf")));
var shaped = TextShaper.Shape(sans, paragraph);
var lines = new List<WrappedLine>();

void Wrap() => LineWrapper.Wrap(shaped, 30000f, lines);

// Warm up, so that the methods are compiled before anything is measured.
for (var i = 0; i < 500; i++) {
    Wrap();
}

const int Iterations = 2000;
var before = GC.GetAllocatedBytesForCurrentThread();
var clock = Stopwatch.StartNew();
for (var i = 0; i < Iterations; i++) {
    Wrap();
}
clock.Stop();
var allocated = GC.GetAllocatedBytesForCurrentThread() - before;

var widest = 0f;
foreach (var line in lines) {
    widest = Math.Max(widest, line.Advance);
}
Console.WriteLine($"breaking a long paragraph   {clock.Elapsed.TotalMicroseconds / Iterations:F2} us, {allocated / Iterations} bytes");
Console.WriteLine($"check: {lines.Count} lines, the widest {(int)MathF.Round(widest)}");
