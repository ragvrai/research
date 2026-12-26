#!/usr/bin/env python3
"""Copy a digest into digests/, removing private sections first.

Usage: python3 publish.py <source.md> <Area> <Kind>
The repo is public, so sections listed in PRIVATE never get committed. A
section is private if its heading, at any level and in any case, starts with a
word in PRIVATE: "## Jobs", "## Jobs (Toronto)", "### jobs", or "Jobs" underlined
with --- or ===. Everything up to the next # heading of the same or a higher
level goes with it. A quoted heading, a bold line or a callout title counts too.
"""
import pathlib, re, sys

PRIVATE = ("Jobs",)

HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*)")
UNDERLINE = re.compile(r"^ {0,3}(=+|-+)\s*$")  # makes the lines above it a heading
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
QUOTE = re.compile(r"^(?: {0,3}>[ \t]?)+")
# Not headings, but they read like one.
BOLD_LINE = re.compile(r"^\s*(?:\*\*|__).*(?:\*\*|__):?\s*$")
CALLOUT = re.compile(r"^\s*\[!\w+\][+-]?")
# The first word may follow bold marks or an emoji, and end with an underscore.
PRIVATE_TEXT = re.compile(r"[\W_]*(?:%s)(?![^\W_])" % "|".join(map(re.escape, PRIVATE)), re.I)
# As a bold line, "Jobs (Toronto)" and "Jobs in Toronto" are private but "Jobs report
# beats forecasts" is news. A callout title that starts with Jobs is always private.
PRIVATE_TITLE = re.compile(r"[\W_]*(?:%s)(?:\s*(?:[^\w\s]|_|$)|\s+(?:in|near)\b)" % "|".join(map(re.escape, PRIVATE)), re.I)

def shown(text):
    """The text a reader sees: [[page|Jobs]] and [Jobs](link) both show Jobs."""
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return CALLOUT.sub("", text)

def private_level(lines, i):
    """The level of the private heading that starts at line i, or 0."""
    line = lines[i]
    m = HEADING.match(line)
    if not PRIVATE_TEXT.match(shown(m.group(2) if m else line)):
        return 0
    if m:
        return len(m.group(1))
    if LIST_ITEM.match(line):
        return 0
    for below in lines[i + 1:]:
        u = UNDERLINE.match(below)
        if u:
            return 1 if u.group(1)[0] == "=" else 2
        if not below.strip() or HEADING.match(below) or LIST_ITEM.match(below):
            break
    # These have no level, so assume a high one and remove any subsections too.
    return 2 if CALLOUT.match(line) or (BOLD_LINE.match(line) and PRIVATE_TITLE.match(shown(line))) else 0

def strip(text):
    # When the Markdown is ambiguous this removes too much, never too little. Many
    # things can start a private section. Only a plain # heading of the same or a
    # higher level, outside any quote, code block or comment, can end one.
    out, lines = [], text.splitlines(keepends=True)
    unquoted = [QUOTE.sub("", line) for line in lines]
    skip, fence, comment = 0, "", False  # the last two: open inside the private section
    for i, line in enumerate(lines):
        m, f, level = HEADING.match(line), FENCE.match(line), private_level(unquoted, i)
        if level:
            skip = min(skip or level, level)
        elif skip and fence:
            if f and f.group(1).startswith(fence) and not f.group(2).strip():
                fence = ""
        elif skip and f and not comment:
            fence = f.group(1)
        elif skip and m and not comment and len(m.group(1)) <= skip:
            skip = 0
        if not skip:
            fence, comment = "", False
            out.append(line)
        elif not fence and ("<!--" in line or "-->" in line):
            comment = line.rfind("<!--") > line.rfind("-->")
    return "".join(out)

if __name__ == "__main__":
    src, area, kind = sys.argv[1], sys.argv[2], sys.argv[3]
    src = pathlib.Path(src)
    dst = pathlib.Path(__file__).parent / "digests" / area / kind / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(strip(src.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Published {dst.relative_to(pathlib.Path(__file__).parent)}")
