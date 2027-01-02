// The documents VixenCascade.cs styles: the selectors of a sheet, and the
// elements that match each. Nothing here needs Vixen, so that
// tools/tests/vixen_tree_test.py can build it alone.

using System.Text;

// One element of a generated document.
sealed class Node {
    public int Parent;
    public string Tag = "box";
    public string Id = "";
    public List<string> ClassList = [];
    public List<(string, string)> Attributes = [];
    public int State;

    public string[] Classes => ClassList.ToArray();

    public string Line(int index) =>
        string.Join('\t',
            index.ToString(),
            Parent.ToString(),
            Tag,
            Id,
            string.Join(' ', ClassList),
            string.Join('\u001f', Attributes.Select(pair => $"{pair.Item1}={pair.Item2}")),
            State.ToString());

    public static Node Parse(string line) {
        var parts = line.Split('\t');
        var node = new Node {
            Parent = int.Parse(parts[1]),
            Tag = parts[2],
            Id = parts[3],
            State = int.Parse(parts[6]),
        };
        if (parts[4].Length > 0) {
            node.ClassList.AddRange(parts[4].Split(' '));
        }
        if (parts[5].Length > 0) {
            foreach (var pair in parts[5].Split('\u001f')) {
                var equals = pair.IndexOf('=');
                node.Attributes.Add((pair[..equals], pair[(equals + 1)..]));
            }
        }
        return node;
    }
}

// The style rules' selector lists, read out of a sheet's text. Vixen's
// sheets use no nesting, so a rule's prelude is its selector list; the
// blocks of `@layer`, `@media`, `@supports` and `@container` hold rules and
// are descended into, every other at-rule's block is skipped. The rules that
// are passed over so, those of `@scope` and those nested in another's block,
// are given to `unread`.
static class Sheet {
    // At-rules whose blocks hold no style rules.
    static readonly HashSet<string> Others = new(StringComparer.Ordinal) {
        "@keyframes", "@font-face", "@property", "@theme", "@page", "@counter-style", "@font-feature-values",
    };

    public static IEnumerable<string> Selectors(string text, List<string> unread) {
        var plain = StripComments(text);
        var selectors = new List<string>();
        Walk(plain, 0, plain.Length, selectors, unread);
        return selectors;
    }

    static void Walk(string text, int start, int end, List<string> selectors, List<string> unread) {
        var at = start;
        while (at < end) {
            var open = IndexOfTopLevel(text, at, end, '{', ';');
            if (open < 0) {
                return;
            }
            var prelude = text[at..open].Trim();
            if (text[open] == ';') {
                at = open + 1;
                continue;
            }
            var close = MatchingBrace(text, open);
            if (prelude.StartsWith('@')) {
                var keyword = prelude.Split([' ', '\t', '\n', '\r', '('], 2)[0];
                if (keyword is "@layer" or "@media" or "@supports" or "@container") {
                    Walk(text, open + 1, close, selectors, unread);
                } else if (!Others.Contains(keyword)) {
                    Blocks(text, open + 1, close, prelude, unread);
                }
            } else if (prelude.Length > 0) {
                foreach (var selector in SplitTopLevel(prelude, ',')) {
                    var trimmed = selector.Trim();
                    if (trimmed.Length > 0) {
                        selectors.Add(trimmed);
                    }
                }
                Blocks(text, open + 1, close, prelude, unread);
            }
            at = close + 1;
        }
    }

    // The preludes of the blocks inside a block that is not read.
    static void Blocks(string text, int start, int end, string outer, List<string> unread) {
        for (var at = start; at < end;) {
            var open = IndexOfTopLevel(text, at, end, '{', ';');
            if (open < 0) {
                return;
            }
            if (text[open] == ';') {
                at = open + 1;
                continue;
            }
            unread.Add($"{outer} {{ {text[at..open].Trim()}");
            at = MatchingBrace(text, open) + 1;
        }
    }

    static string StripComments(string text) {
        var builder = new StringBuilder(text.Length);
        var at = 0;
        while (at < text.Length) {
            if (text[at] is '"' or '\'') {
                var quote = text[at];
                var start = at++;
                while (at < text.Length && text[at] != quote) {
                    at += text[at] == '\\' ? 2 : 1;
                }
                at = Math.Min(at + 1, text.Length);
                builder.Append(text, start, at - start);
            } else if (at + 1 < text.Length && text[at] == '/' && text[at + 1] == '*') {
                var close = text.IndexOf("*/", at + 2, StringComparison.Ordinal);
                at = close < 0 ? text.Length : close + 2;
                builder.Append(' ');
            } else {
                builder.Append(text[at++]);
            }
        }
        return builder.ToString();
    }

    static int IndexOfTopLevel(string text, int start, int end, char first, char second) {
        var depth = 0;
        for (var at = start; at < end; at++) {
            var c = text[at];
            if (c == '\\') {
                at++;
            } else if (c is '"' or '\'') {
                at = SkipString(text, at);
            } else if (c is '(' or '[') {
                depth++;
            } else if (c is ')' or ']') {
                depth--;
            } else if (depth == 0 && (c == first || c == second)) {
                return at;
            }
        }
        return -1;
    }

    static int MatchingBrace(string text, int open) {
        var depth = 0;
        for (var at = open; at < text.Length; at++) {
            var c = text[at];
            if (c == '\\') {
                at++;
            } else if (c is '"' or '\'') {
                at = SkipString(text, at);
            } else if (c == '{') {
                depth++;
            } else if (c == '}' && --depth == 0) {
                return at;
            }
        }
        return text.Length - 1;
    }

    // Where an escape ends: its character, or up to six hexadecimal digits and
    // the white space that ends them (CSS Syntax 3 § 4.3.7).
    public static int EscapeEnd(string text, int at) {
        at++;
        var first = at;
        while (at < text.Length && at - first < 6 && char.IsAsciiHexDigit(text[at])) {
            at++;
        }
        if (at == first) {
            return Math.Min(at + 1, text.Length);
        }
        return at < text.Length && char.IsWhiteSpace(text[at]) ? at + 1 : at;
    }

    // The place of the quote that ends the string that begins at `at`.
    public static int SkipString(string text, int at) {
        var quote = text[at++];
        while (at < text.Length && text[at] != quote) {
            at += text[at] == '\\' ? 2 : 1;
        }
        return at;
    }

    public static List<string> SplitTopLevel(string text, char separator) {
        var parts = new List<string>();
        var depth = 0;
        var start = 0;
        for (var at = 0; at < text.Length; at++) {
            var c = text[at];
            if (c == '\\') {
                at++;
            } else if (c is '"' or '\'') {
                at = SkipString(text, at);
            } else if (c is '(' or '[') {
                depth++;
            } else if (c is ')' or ']') {
                depth--;
            } else if (depth == 0 && c == separator) {
                parts.Add(text[start..at]);
                start = at + 1;
            }
        }
        parts.Add(text[start..]);
        return parts;
    }
}

// Turns selectors into chains of elements that they match.
sealed class TreeBuilder {
    public readonly List<Node> Nodes = [new Node { Parent = -1, Tag = "root" }];
    readonly HashSet<string> seen = new(StringComparer.Ordinal);

    static readonly Dictionary<string, int> States = new(StringComparer.Ordinal) {
        ["hover"] = 1, ["active"] = 2, ["focus"] = 4, ["focus-visible"] = 8, ["disabled"] = 16,
        ["checked"] = 32, ["focus-within"] = 64, ["read-only"] = 128, ["placeholder-shown"] = 256,
        ["indeterminate"] = 512, ["required"] = 1024, ["valid"] = 2048, ["invalid"] = 4096,
        ["out-of-range"] = 8192, ["open"] = 32768,
        ["user-valid"] = 2048 | 16384, ["user-invalid"] = 4096 | 16384,
    };

    // The distinct selectors, in the order they were added.
    public readonly List<string> Selectors = [];

    public void Add(string selector) {
        if (!seen.Add(selector)) {
            return;
        }
        Selectors.Add(selector);
        var stated = Chain(selector, 0, withStates: true);
        if (stated) {
            Chain(selector, 0, withStates: false);
        }
    }

    // Builds the chain under 'parent'; whether any compound carried a state.
    bool Chain(string selector, int parent, bool withStates) {
        var steps = Steps(selector);
        var stated = false;
        var previous = -1;
        for (var first = 0; first < steps.Count;) {
            // The compounds that '+' and '~' make siblings are placed as one.
            var end = first + 1;
            while (end < steps.Count && steps[end].Combinator is '+' or '~') {
                end++;
            }
            var siblings = steps[first..end];
            var positions = siblings.SelectMany(step => Position.Of(step.Compound)).Any();
            var holder = previous < 0 ? parent : previous;
            // A position is only sure under a parent of the chain's own.
            if (siblings[0].Combinator == ' ' || positions && siblings[0].Combinator != '>') {
                holder = Append(new Node { Parent = holder });
            }
            previous = Siblings(siblings, holder, positions, withStates, ref stated);
            first = end;
        }
        return stated;
    }

    // Appends the compounds as siblings, a `box` before each that '~' joins,
    // and before and after them as many as their structural pseudo-classes
    // ask for; the element of the last.
    int Siblings(List<(char Combinator, string Compound)> steps, int parent, bool positions, bool withStates, ref bool stated) {
        var made = new List<(Node Node, string? Compound)>();
        foreach (var (combinator, compound) in steps) {
            if (combinator == '~') {
                made.Add((new Node { Parent = parent }, null));
            }
            made.Add((Parse(compound, parent, withStates, ref stated), compound));
        }

        var (before, after) = positions ? Fillers(made, parent) : (0, 0);
        for (var at = 0; at < before; at++) {
            Append(new Node { Parent = parent });
        }
        var last = -1;
        foreach (var (node, compound) in made) {
            var place = Append(node);
            if (compound is not null) {
                stated |= Has(compound, place, withStates);
                last = place;
            }
        }
        for (var at = 0; at < after; at++) {
            Append(new Node { Parent = parent });
        }
        return last;
    }

    // The fewest siblings that put every compound where it asks to be; none
    // where no number up to 24 does.
    (int Before, int After) Fillers(List<(Node Node, string? Compound)> made, int parent) {
        var there = Nodes.Where(node => node.Parent == parent).Select(node => node.Tag).ToArray();
        for (var count = 0; count <= 24; count++) {
            for (var after = 0; after <= count; after++) {
                var before = count - after;
                string[] tags = [.. there, .. Enumerable.Repeat("box", before), .. made.Select(one => one.Node.Tag), .. Enumerable.Repeat("box", after)];
                if (made.Select((one, index) => one.Compound is null
                        || Position.Of(one.Compound).All(position => position.Holds(tags, there.Length + before + index))).All(held => held)) {
                    return (before, after);
                }
            }
        }
        return (0, 0);
    }

    int Append(Node node) {
        Nodes.Add(node);
        return Nodes.Count - 1;
    }

    // `:has(rel)` built beneath the element it is on; whether it carried a
    // state.
    bool Has(string compound, int element, bool withStates) {
        var stated = false;
        foreach (var argument in Parts(compound).SelectMany(part => Functional(part, "has"))) {
            var relative = Sheet.SplitTopLevel(argument, ',')[0].Trim();
            if (relative.StartsWith('>')) {
                stated |= Chain(relative[1..].Trim(), element, withStates);
            } else if (relative.StartsWith('+') || relative.StartsWith('~')) {
                stated |= Chain(relative[1..].Trim(), Nodes[element].Parent, withStates);
            } else {
                var holder = Append(new Node { Parent = element });
                stated |= Chain(relative, holder, withStates);
            }
        }
        return stated;
    }

    public static List<(char Combinator, string Compound)> Steps(string selector) {
        var steps = new List<(char, string)>();
        var depth = 0;
        var combinator = '\0';
        var current = new StringBuilder();
        void Flush() {
            if (current.Length > 0) {
                steps.Add((combinator, current.ToString()));
                current.Clear();
                combinator = ' ';
            }
        }
        for (var at = 0; at < selector.Length; at++) {
            var c = selector[at];
            if (c == '\\' && at + 1 < selector.Length) {
                var end = Sheet.EscapeEnd(selector, at);
                current.Append(selector, at, end - at);
                at = end - 1;
            } else if (c is '"' or '\'') {
                var end = Math.Min(Sheet.SkipString(selector, at) + 1, selector.Length);
                current.Append(selector, at, end - at);
                at = end - 1;
            } else if (c is '(' or '[') {
                depth++;
                current.Append(c);
            } else if (c is ')' or ']') {
                depth--;
                current.Append(c);
            } else if (depth == 0 && char.IsWhiteSpace(c)) {
                Flush();
            } else if (depth == 0 && c is '>' or '+' or '~') {
                Flush();
                combinator = c;
            } else {
                current.Append(c);
            }
        }
        Flush();
        if (steps.Count > 0) {
            steps[0] = ('\0', steps[0].Item2);
        }
        return steps;
    }

    // One compound as an element: its tag, id, classes, attributes, states.
    static Node Parse(string compound, int parent, bool withStates, ref bool stated) {
        var node = new Node { Parent = parent };
        Merge(node, compound, withStates, ref stated);
        return node;
    }

    static void Merge(Node node, string compound, bool withStates, ref bool stated) {
        var at = 0;
        if (at < compound.Length && (char.IsLetter(compound[at]) || compound[at] is '-' or '_' or '\\' || compound[at] > 127)) {
            node.Tag = Identifier(compound, ref at);
        } else if (at < compound.Length && compound[at] == '*') {
            at++;
        }
        while (at < compound.Length) {
            var c = compound[at];
            if (c == '.') {
                at++;
                var name = Identifier(compound, ref at);
                if (!node.ClassList.Contains(name)) {
                    node.ClassList.Add(name);
                }
            } else if (c == '#') {
                at++;
                node.Id = Identifier(compound, ref at);
            } else if (c == '[') {
                var close = Close(compound, at, '[', ']');
                Attribute(node, compound[(at + 1)..close]);
                at = close + 1;
            } else if (c == ':') {
                at++;
                if (at < compound.Length && compound[at] == ':') {
                    at++;
                }
                var name = Identifier(compound, ref at).ToLowerInvariant();
                string? argument = null;
                if (at < compound.Length && compound[at] == '(') {
                    var close = Close(compound, at, '(', ')');
                    argument = compound[(at + 1)..close];
                    at = close + 1;
                }
                if (argument is not null && name is "is" or "where") {
                    if (Alternative(argument) is { } alone) {
                        Merge(node, alone, withStates, ref stated);
                    }
                } else if (argument is null && States.TryGetValue(name, out var bits)) {
                    stated = true;
                    if (withStates) {
                        node.State |= bits;
                    }
                }
            } else {
                at++;
            }
        }
    }

    static void Attribute(Node node, string text) {
        text = text.Trim();
        var at = 0;
        var name = Identifier(text, ref at);
        if (at == 0 && text.StartsWith("*|", StringComparison.Ordinal)) {
            name = "*";
            at = 1;
        }
        if (at + 1 < text.Length && text[at] == '|' && text[at + 1] != '=') {
            // Of a namespace.
            at++;
            name += "|" + Identifier(text, ref at);
        }
        SkipSpace(text, ref at);
        if (at < text.Length && text[at] is '~' or '|' or '^' or '$' or '*') {
            at++;
        }
        if (at >= text.Length || text[at] != '=') {
            if (!node.Attributes.Exists(pair => pair.Item1 == name)) {
                node.Attributes.Add((name, ""));
            }
            return;
        }
        at++;
        SkipSpace(text, ref at);
        // A flag after the value changes nothing of it.
        string value;
        if (at < text.Length && text[at] is '"' or '\'') {
            value = Unescaped(text[(at + 1)..Math.Min(Sheet.SkipString(text, at), text.Length)]);
        } else {
            value = Identifier(text, ref at);
        }
        node.Attributes.RemoveAll(pair => pair.Item1 == name);
        node.Attributes.Add((name, value));
    }

    static void SkipSpace(string text, ref int at) {
        while (at < text.Length && char.IsWhiteSpace(text[at])) {
            at++;
        }
    }

    // What is between a string's quotes, its escapes read.
    static string Unescaped(string text) {
        var builder = new StringBuilder();
        for (var at = 0; at < text.Length;) {
            if (text[at] != '\\') {
                builder.Append(text[at++]);
            } else if (at + 1 >= text.Length || text[at + 1] == '\n') {
                // A line break the string goes on over.
                at += 2;
            } else {
                Escape(text, ref at, builder);
            }
        }
        return builder.ToString();
    }

    // The character an escape stands for, read past it.
    static void Escape(string text, ref int at, StringBuilder builder) {
        var end = Sheet.EscapeEnd(text, at);
        var digits = text[(at + 1)..end].TrimEnd();
        if (digits.Length > 0 && digits.All(char.IsAsciiHexDigit)) {
            var code = Convert.ToInt32(digits, 16);
            builder.Append(Rune.IsValid(code) && code != 0 ? new Rune(code).ToString() : "\ufffd");
        } else {
            builder.Append(text, at + 1, end - at - 1);
        }
        at = end;
    }

    // What of an `:is()` or a `:where()` is built: the first alternative that
    // is of this element alone.
    static string? Alternative(string argument) =>
        Sheet.SplitTopLevel(argument, ',').Select(one => one.Trim()).FirstOrDefault(one => Steps(one).Count == 1);

    // A compound, and each alternative that is built of its `:is()`s and
    // `:where()`s, which are of the same element.
    public static IEnumerable<string> Parts(string compound) {
        yield return compound;
        foreach (var argument in Functional(compound, "is").Concat(Functional(compound, "where"))) {
            if (Alternative(argument) is { } alone) {
                foreach (var part in Parts(alone)) {
                    yield return part;
                }
            }
        }
    }

    // The arguments of each such function of the compound itself: not of one
    // in a string, or in another's brackets.
    public static IEnumerable<string> Functional(string compound, string function) {
        var marker = ":" + function + "(";
        for (var at = 0; at < compound.Length; at++) {
            var c = compound[at];
            if (c == '\\') {
                at++;
            } else if (c is '"' or '\'') {
                at = Sheet.SkipString(compound, at);
            } else if (c is '(' or '[') {
                at = Close(compound, at, c, c == '(' ? ')' : ']');
            } else if (string.Compare(compound, at, marker, 0, marker.Length, StringComparison.OrdinalIgnoreCase) == 0) {
                var open = at + marker.Length - 1;
                at = Close(compound, open, '(', ')');
                yield return compound[(open + 1)..at];
            }
        }
    }

    static int Close(string text, int open, char opening, char closing) {
        var depth = 0;
        for (var at = open; at < text.Length; at++) {
            if (text[at] == '\\') {
                at++;
            } else if (text[at] is '"' or '\'') {
                at = Sheet.SkipString(text, at);
            } else if (text[at] == opening) {
                depth++;
            } else if (text[at] == closing && --depth == 0) {
                return at;
            }
        }
        return text.Length - 1;
    }

    static string Identifier(string text, ref int at) {
        var builder = new StringBuilder();
        while (at < text.Length) {
            var c = text[at];
            if (c == '\\' && at + 1 < text.Length) {
                Escape(text, ref at, builder);
            } else if (char.IsLetterOrDigit(c) || c is '-' or '_' || c > 127) {
                builder.Append(c);
                at++;
            } else {
                break;
            }
        }
        return builder.ToString();
    }
}

// A structural pseudo-class of a compound: where among its siblings it asks
// its element to be.
sealed record Position(int Step, int Offset, bool FromEnd, bool OfType, bool Negated) {
    // Those of a compound, and of its `:not()`s of one structural
    // pseudo-class. `:nth-child(2 of .a)` is not read.
    public static IEnumerable<Position> Of(string compound) {
        foreach (var argument in TreeBuilder.Parts(compound).SelectMany(part => TreeBuilder.Functional(part, "not"))) {
            var inner = Read(argument.Trim()).ToArray();
            if (inner.Length == 1 && argument.Trim().StartsWith(':')) {
                yield return inner[0] with { Negated = true };
            }
        }
        foreach (var position in TreeBuilder.Parts(compound).SelectMany(Read)) {
            yield return position;
        }
    }

    static IEnumerable<Position> Read(string compound) {
        var depth = 0;
        for (var at = 0; at < compound.Length; at++) {
            var c = compound[at];
            if (c == '\\') {
                at++;
            } else if (c is '"' or '\'') {
                at = Sheet.SkipString(compound, at);
            } else if (c is '(' or '[') {
                depth++;
            } else if (c is ')' or ']') {
                depth--;
            } else if (c == ':' && depth == 0) {
                var end = at + 1;
                while (end < compound.Length && (char.IsAsciiLetter(compound[end]) || compound[end] == '-')) {
                    end++;
                }
                var name = compound[(at + 1)..end].ToLowerInvariant();
                var argument = end < compound.Length && compound[end] == '(' && compound.IndexOf(')', end) is > 0 and var close ? compound[(end + 1)..close] : "";
                var type = name.EndsWith("-of-type", StringComparison.Ordinal);
                switch (name) {
                    case "first-child" or "first-of-type":
                        yield return new(0, 1, false, type, false);
                        break;
                    case "last-child" or "last-of-type":
                        yield return new(0, 1, true, type, false);
                        break;
                    case "only-child" or "only-of-type":
                        yield return new(0, 1, false, type, false);
                        yield return new(0, 1, true, type, false);
                        break;
                    case "nth-child" or "nth-last-child" or "nth-of-type" or "nth-last-of-type" when Formula(argument) is var (step, offset):
                        yield return new(step, offset, name.StartsWith("nth-last", StringComparison.Ordinal), type, false);
                        break;
                }
            }
        }
    }

    // `An+B`, `even` and `odd` (CSS Syntax 3 § 6).
    static (int Step, int Offset)? Formula(string text) {
        var plain = string.Concat(text.Where(c => !char.IsWhiteSpace(c))).ToLowerInvariant();
        if (plain is "even" or "odd") {
            return (2, plain == "even" ? 0 : 1);
        }
        var n = plain.IndexOf('n');
        if (n < 0) {
            return int.TryParse(plain, out var only) ? (0, only) : null;
        }
        var step = plain[..n] switch { "" or "+" => 1, "-" => -1, var digits => int.TryParse(digits, out var read) ? read : (int?)null };
        var offset = plain[(n + 1)..] is "" ? 0 : int.TryParse(plain[(n + 1)..], out var after) ? after : (int?)null;
        return step is null || offset is null ? null : (step.Value, offset.Value);
    }

    // Whether the child at `index` is there, by the tags of all of them.
    public bool Holds(string[] tags, int index) {
        var earlier = FromEnd ? tags[(index + 1)..] : tags[..index];
        var place = 1 + earlier.Count(tag => !OfType || tag == tags[index]);
        var over = place - Offset;
        return (Step == 0 ? over == 0 : over % Step == 0 && over / Step >= 0) != Negated;
    }
}
