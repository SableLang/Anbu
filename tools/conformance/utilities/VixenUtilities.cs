// What Vixen's own utility generator makes of every class its editor uses,
// one candidate at a time. Built and run by collect.sh beside it, against
// Vixen's Vixen.Ui.Styling.Utilities project as it is in the checkout; read
// by 'UtilityGeneratorTests' in Anbu, which holds Anbu's generator against
// every row.
//
// Usage: VixenUtilities <theme.vcss> <files.list> <safelist> <out-dir>
//
//   theme.vcss  the editor's '@theme' sheet, applied over the shipped default
//               exactly as Vixen.StyleGen applies a VixenStyleTokens item
//   files.list  the files to scan, one path a line, as Vixen.StyleGen scans
//               them: a .vcss with ScanStyleSheet, anything else with Scan
//   safelist    the VixenStyleSafelist items, comma-separated
//   out-dir     where CANDIDATES and RULES are written
//
// CANDIDATES is every candidate Vixen's scanner found, one a line, in
// ordinal order — the census. A candidate can hold a line break (the scanner
// takes anything inside brackets), so a backslash, a tab, a line feed and a
// carriage return are written `\\`, `\t`, `\n` and `\r`, in both files.
// RULES is `candidate<TAB>kind<TAB>detail` for each of them, where kind is
// `rule` (detail: what the generator emitted for that one class, lines
// joined by `\n`, indentation removed), `unrecognized`, `value` or `variant`
// (detail: the family and what it could not answer).
//
// SURFACE is the same, under the shipped default theme rather than the
// editor's, for what the editor does not happen to use: one probe of every
// family and every keyword (Vixen's own UtilityFamilies.Surface), and every
// variant over three utilities ('p-4', 'bg-red-500' and 'space-x-2'), with the
// modifiers either side.

using System.Text;
using Vixen.Ui.Styling.Utilities;

if (args.Length != 4) {
    Console.Error.WriteLine("usage: VixenUtilities <theme.vcss> <files.list> <safelist> <out-dir>");
    return 2;
}

var tokens = ThemeTokens.CreateDefault();
tokens.Apply(File.ReadAllText(args[0]));
foreach (var diagnostic in tokens.Diagnostics) {
    Console.Error.WriteLine($"theme: {diagnostic}");
}

var candidates = new HashSet<string>(StringComparer.Ordinal);
foreach (var path in File.ReadAllLines(args[1])) {
    if (path.Length == 0) {
        continue;
    }
    var text = File.ReadAllText(path);
    if (path.EndsWith(".vcss", StringComparison.OrdinalIgnoreCase)
        || path.EndsWith(".css", StringComparison.OrdinalIgnoreCase)) {
        CandidateScanner.ScanStyleSheet(text, candidates);
    } else {
        CandidateScanner.Scan(text, candidates);
    }
}
foreach (var safe in args[2].Split(',', StringSplitOptions.RemoveEmptyEntries)) {
    candidates.Add(safe);
}

var ordered = candidates.Order(StringComparer.Ordinal).ToList();
File.WriteAllLines(Path.Combine(args[3], "CANDIDATES"), ordered.Select(Escape));

var emitted = Write(new UtilityGenerator(tokens), ordered, Path.Combine(args[3], "RULES"));

var defaults = ThemeTokens.CreateDefault();
var surface = new SortedSet<string>(UtilityFamilies.Surface(defaults), StringComparer.Ordinal);
string[] variants = [
    ..Variants.StateVariants, ..Variants.MediaVariants, ..Variants.PartVariants, ..Variants.RewriteVariants,
    ..defaults.Screens.Keys, ..defaults.Screens.Keys.Select(static s => "max-" + s), "min-[800px]", "max-[50rem]",
    ..defaults.Containers.Keys.Select(static s => "@" + s), "@max-md", "@md/sidebar", "@[30rem]", "@min-[20rem]/card",
    "dark", "ltr", "rtl", "group-hover", "group-focus", "peer-checked", "peer-invalid", "has-checked", "not-first",
    "has-[.x]", "not-placeholder", "data-open", "data-[state=open]", "aria-busy", "aria-[sort=ascending]",
    "nth-3", "nth-last-2", "nth-of-type-4", "nth-last-of-type-[2n+1]", "nth-[2n_+_1]", "[&>*]", "[&_p]", "[.x_&]",
    "supports-hover", "nope",
];
foreach (var variant in variants) {
    surface.Add(variant + ":p-4");
    surface.Add(variant + ":bg-red-500");
    surface.Add(variant + ":space-x-2");
}
foreach (var probe in new[] {
    "sm:md:p-4", "md:md:p-4", "hover:focus:p-4", "-mt-4", "-mt-[3px]", "-translate-x-1/2", "-mt-auto", "-p-4",
    "p-4!", "-m-2!", "hover:p-4!", "bg-red-500/50", "bg-red-500/[0.35]", "bg-red-500/x", "w-1/2", "w-2/3",
    "w-1/0", "aspect-4/3", "aspect-0/1", "text-lg/7", "text-lg/[1.1]", "text-lg/snug", "text-sm/x", "@container/main",
    "@container-size/x", "@container/--x", "bg-(--brand)", "w-(--size)", "[mask-type:luminance]", "[--x:1]",
    "[1px:2px]", "w-[calc(100%-2rem)]", "w-[calc(100%_-_2rem)]", "m-[min(1rem,2vw)]", "grid-cols-[1fr_2fr]",
    "w-[1..2]", "bg-[url(a.b.png)]", "content-['a.b']", "text-[1..]", "p-0.5", "p-1.5", "p-px", "p-1e1",
    "m-auto", "translate-z-auto", "blur-xs", "blur-3", "backdrop-blur-md", "shadow", "shadow-md/50", "inset-shadow-xs",
    "drop-shadow", "drop-shadow-lg", "rounded-full", "rounded-t-lg", "font-semibold", "text-2xl", "text-red-500/25",
    "from-red-500", "from-40%", "via-blue-500", "to-[#fff]", "bg-linear-45", "bg-linear-to-r", "bg-linear-[to_right]",
    "bg-conic-90", "skew-x-12", "-skew-x-12", "rotate-x-[30deg]", "scale-150", "scale-x-50", "-scale-y-75",
    "rotate-45", "-rotate-45", "hue-rotate-90", "duration-300", "delay-150", "opacity-25", "brightness-150",
    "grid-cols-3", "grid-cols-0", "col-span-2", "col-start-2", "-col-start-2", "row-end-auto", "order-first",
    "z-10", "-z-10", "z-auto", "basis-1/3", "size-8", "min-w-screen", "max-h-dvh", "h-lh", "inset-x-4", "-inset-2",
    "border-2", "border-t-4", "border-red-500", "border-[#f00]", "border-[2px]", "ring-2", "ring-blue-500/50",
    "ring-offset-2", "inset-ring", "outline-offset-2", "divide-y-2", "divide-red-500", "space-y-4", "-space-x-2",
    "placeholder-red-500", "mask-linear-from-20%", "mask-linear-45", "mask-radial-at-top", "mask-circle",
    "mask-t-from-50%", "mask-x-to-black", "line-clamp-3", "tracking-2", "-tracking-1", "leading-6",
    "indent-4", "-indent-4", "underline-offset-4", "decoration-2", "decoration-red-500", "caret-red-500",
    "fill-none", "stroke-red-500", "accent-red-500", "scroll-mt-4", "scroll-px-2", "snap-x", "snap-mandatory",
    "tab-4", "font-features-[\"onum\"_1]", "bg-size-[25%_75%]", "bg-position-[center]", "object-left-top",
    "transition", "transition-discrete", "ease-in-out", "cursor-pointer", "select-none", "touch-pan-x",
    "will-change", "isolate", "sr-only", "not-sr-only", "truncate", "block", "block-screen", "inline-screen",
}) {
    surface.Add(probe);
}
Write(new UtilityGenerator(defaults), [..surface], Path.Combine(args[3], "SURFACE"));

Console.WriteLine($"VixenUtilities: {ordered.Count} candidates, {emitted} of them emit a rule; {surface.Count} surface probes");
return 0;

static int Write(UtilityGenerator generator, IReadOnlyList<string> candidates, string path) {
var rules = new StringBuilder();
var emitted = 0;
foreach (var candidate in candidates) {
    var sheet = generator.Generate([candidate]);
    rules.Append(Escape(candidate)).Append('\t');
    if (generator.RuleCount == 1) {
        const string open = "@layer utilities {\n";
        var start = sheet.IndexOf(open, StringComparison.Ordinal) + open.Length;
        var end = sheet.LastIndexOf('}');
        var lines = sheet[start..end]
            .Split('\n', StringSplitOptions.RemoveEmptyEntries)
            .Select(static line => Escape(line.Trim()));
        rules.Append("rule\t").Append(string.Join("\\n", lines));
        emitted++;
    } else if (generator.Unresolved.Count == 1) {
        var refusal = generator.Unresolved[0];
        rules.Append(refusal.Kind == UtilityRefusalKind.Variant ? "variant" : "value")
            .Append('\t')
            .Append(refusal.Family)
            .Append(' ')
            .Append(Escape(refusal.Detail));
    } else {
        rules.Append("unrecognized\t");
    }
    rules.Append('\n');
}
File.WriteAllText(path, rules.ToString());
return emitted;
}

static string Escape(string text) =>
    text.Replace("\\", "\\\\").Replace("\t", "\\t").Replace("\n", "\\n").Replace("\r", "\\r");
