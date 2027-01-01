"""Sable's source read for what is code, a comment or a string, by the checks
of tools/.
"""

import re

# What starts something that is not plain code.
STARTS = re.compile(r"//|/\*|#*\"|'(?:\\[^'\n]+|[^'\\\n])'")
COMMENT_MARKS = re.compile(r"/\*|\*/")


def blank(text):
    """As many spaces, the line breaks kept."""
    return re.sub(r"[^\n]", " ", text)


def code_of(text):
    """The text with its comments and strings blanked out, at the same places."""
    out = []
    code(text, 0, out, [], nested=False)
    return "".join(out)


def without_comments(text):
    """The text with its comments alone blanked out, at the same places."""
    comments = []
    code(text, 0, [], comments, nested=False)
    parts, at = [], 0
    for start, end in comments:
        parts += [text[at:start], blank(text[start:end])]
        at = end
    return "".join(parts) + text[at:]


def code(text, at, out, comments, nested):
    """Code from a place, to the text's end, or where it is nested in a
    string to past the ')' that closes it. Where it ended."""
    depth = 0
    while at < len(text):
        found = STARTS.search(text, at)
        end = found.start() if found else len(text)
        if nested:
            for i in range(at, end):
                depth += (text[i] == "(") - (text[i] == ")")
                if depth < 0:
                    out.append(text[at : i + 1])
                    return i + 1
        out.append(text[at:end])
        if not found:
            return end
        mark = found.group()
        if mark == "//":
            at = text.find("\n", end)
            at = len(text) if at < 0 else at
            comments.append((end, at))
            out.append(blank(text[end:at]))
        elif mark == "/*":
            at = comment_end(text, end)
            comments.append((end, at))
            out.append(blank(text[end:at]))
        elif mark[0] == "'":
            at = found.end()
            out.append(blank(mark))
        else:
            at = string(text, end, mark.count("#"), out, comments)
    return at


def comment_end(text, at):
    """Past a block comment, which may hold others."""
    depth = 0
    for mark in COMMENT_MARKS.finditer(text, at):
        depth += 1 if mark.group() == "/*" else -1
        if depth == 0:
            return mark.end()
    return len(text)


def string(text, start, hashes, out, comments):
    """A string blanked, but for the code in its '\\(…)'; where it ended."""
    at = start + hashes
    quote = '"""' if text.startswith('"""', at) else '"'
    closing = quote + "#" * hashes
    at += len(quote)
    out.append(" " * (at - start))
    while at < len(text):
        if text.startswith(closing, at):
            out.append(" " * len(closing))
            return at + len(closing)
        if text[at] == "\\" and hashes == 0:
            if text.startswith("(", at + 1):
                out.append("  ")
                at = code(text, at + 2, out, comments, nested=True)
            else:
                out.append(blank(text[at : at + 2]))
                at += 2
            continue
        if text[at] == "\n" and quote == '"':
            return at
        out.append("\n" if text[at] == "\n" else " ")
        at += 1
    return at
