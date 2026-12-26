#!/usr/bin/env python3
"""Copy a digest into digests/, removing private sections first.

Usage: python3 publish.py <source.md> <Area> <Kind>
The repo is public, so sections listed in PRIVATE never get committed. A
section is private if its heading, at any level and in any case, starts with a
word in PRIVATE: "## Jobs", "## Jobs (Toronto)", "### jobs", or "Jobs" underlined
with --- or ===. Everything up to the next # heading of the same or a higher
level goes with it.
"""
import pathlib, re, sys

PRIVATE = ("Jobs",)

HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*)")
UNDERLINE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")  # makes the lines above it a heading
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
# The first word may follow bold marks or an emoji, and end with an underscore.
PRIVATE_TEXT = re.compile(r"[\W_]*(?:%s)(?![^\W_])" % "|".join(map(re.escape, PRIVATE)), re.I)

def shown(text):
    """The text a reader sees: [[page|Jobs]] and [Jobs](link) both show Jobs."""
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)

def is_paragraph(line):
    return bool(line.strip()) and not any(p.match(line) for p in (HEADING, UNDERLINE, LIST_ITEM))

def underlined_level(lines, i):
    """1 or 2 if a heading underlined with === or --- starts at line i, else 0."""
    if not is_paragraph(lines[i]) or (i and is_paragraph(lines[i - 1])):
        return 0
    while i < len(lines) and is_paragraph(lines[i]):
        i += 1
    m = UNDERLINE.match(lines[i]) if i < len(lines) else None
    return 0 if not m else 1 if m.group(1)[0] == "=" else 2

def strip(text):
    # When the Markdown is ambiguous this removes too much, never too little:
    # only a # heading outside a code block can end a private section.
    out, lines = [], text.splitlines(keepends=True)
    skip, fence = 0, ""  # level of the private heading we are under; open code fence in it
    for i, line in enumerate(lines):
        m, f = HEADING.match(line), FENCE.match(line)
        level = len(m.group(1)) if m else underlined_level(lines, i)
        if level and PRIVATE_TEXT.match(shown(m.group(2) if m else line)):
            skip = min(skip or level, level)
        elif skip and fence:
            if f and f.group(1).startswith(fence) and not f.group(2).strip():
                fence = ""
        elif skip and f:
            fence = f.group(1)
        elif skip and m and level <= skip:
            skip = 0
        if not skip:
            fence = ""
            out.append(line)
    return "".join(out)

if __name__ == "__main__":
    src, area, kind = sys.argv[1], sys.argv[2], sys.argv[3]
    src = pathlib.Path(src)
    dst = pathlib.Path(__file__).parent / "digests" / area / kind / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(strip(src.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Published {dst.relative_to(pathlib.Path(__file__).parent)}")
