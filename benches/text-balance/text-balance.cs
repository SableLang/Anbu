// Port of text-balance.sb: the same headings in the same font, shaped once
// by Vixen's TextShaper and balanced by Vixen's LineWrapper
// (TextWrapStyle.Balance), which Anbu.Text's LineWrapper is ported from
// (Vixen's has its own UAX #14 breaker, Anbu's is Sable.Text's).
//
//     dotnet run -c Release text-balance.cs
//
// It is not built by this repository, which depends on nothing but the
// Sable toolchain: the #:project line below names Vixen.Ui.Text in a Vixen
// checkout beside this repository's (~/Projects/Vixen next to
// ~/Projects/SableLang/Anbu); run it from this directory. What it prints is
// the time to balance the page once, the bytes that allocates
// (GC.GetAllocatedBytesForCurrentThread), and the check string, which must
// be the one the Sable benchmark prints.
#:project ../../../../Vixen/Core/Vixen.Ui.Text/Vixen.Ui.Text.csproj
#:property Optimize=true

using System.Diagnostics;
using Vixen.Ui.Text;

string[] headings = [
    "Typography is the craft of arranging type",
    "Типографика - это искусство оформления текста",
    "Η τυπογραφία είναι η τέχνη της διάταξης των γραμμάτων",
    "Kerning, ligatures and the shapes of AVAWAY are the shaper's work",
    "Where a line ends is the wrapper's work",
    "A heading balanced so that its last line is not a single word",
    "Набор и вёрстка текста на странице",
    "Οι γραμμές μιας επικεφαλίδας έχουν το ίδιο μήκος",
    "Readable, legible and appealing",
    "The narrowest width that wraps to no more lines",
    "Bisection over a step function of the width",
    "Заголовок в две строки одинаковой длины",
    "Η στοίχιση των γραμμάτων στη σελίδα",
    "Greedy first fit, then ten halvings of the width it searches",
    "Short title",
    "The last heading on the page of headings that are balanced",
];

var fonts = Path.Combine(AppContext.GetData("EntryPointFileDirectoryPath") as string ?? ".", "..", "..", "tests", "fonts");
var sans = FontFace.Load(File.ReadAllBytes(Path.Combine(fonts, "SableTestSans.ttf")));
var shaped = headings.Select(heading => TextShaper.Shape(sans, heading)).ToArray();
var lines = new List<WrappedLine>();

(int Lines, float Widest) Balance() {
    var count = 0;
    var widest = 0f;
    foreach (var text in shaped) {
        LineWrapper.Wrap(text, 24000f, lines, style: TextWrapStyle.Balance);
        foreach (var line in lines) {
            count++;
            widest = Math.Max(widest, line.Advance);
        }
    }
    return (count, widest);
}

// Warm up, so that the methods are compiled before anything is measured.
for (var i = 0; i < 200; i++) {
    Balance();
}

const int Iterations = 1000;
var before = GC.GetAllocatedBytesForCurrentThread();
var clock = Stopwatch.StartNew();
var result = (Lines: 0, Widest: 0f);
for (var i = 0; i < Iterations; i++) {
    result = Balance();
}
clock.Stop();
var allocated = GC.GetAllocatedBytesForCurrentThread() - before;

Console.WriteLine($"balancing a page of headings   {clock.Elapsed.TotalMicroseconds / Iterations:F2} us, {allocated / Iterations} bytes");
Console.WriteLine($"check: {result.Lines} lines, the widest {(int)MathF.Round(result.Widest)}");
