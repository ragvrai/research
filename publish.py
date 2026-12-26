#!/usr/bin/env python3
"""Copy a digest into digests/, removing private sections first.

Usage: python3 publish.py <source.md> <Area> <Kind>
The repo is public, so sections listed in PRIVATE never get committed. A
section is private if its heading, at any level and in any case, starts with a
word in PRIVATE: "## Jobs", "## Jobs (Toronto)", "### jobs". Everything up to
the next heading of the same or a higher level goes with it.
"""
import pathlib, re, sys

PRIVATE = ("Jobs",)

HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*)")
# [\W_]* allows for bold, links or an emoji before the word.
PRIVATE_TEXT = re.compile(r"[\W_]*(?:%s)\b" % "|".join(map(re.escape, PRIVATE)), re.I)

def strip(text):
    out, skip = [], 0  # skip = level of the private heading we are under, or 0
    for line in text.splitlines(keepends=True):
        m = HEADING.match(line)
        if m and (not skip or len(m.group(1)) <= skip):
            skip = len(m.group(1)) if PRIVATE_TEXT.match(m.group(2)) else 0
        if not skip:
            out.append(line)
    return "".join(out)

if __name__ == "__main__":
    src, area, kind = sys.argv[1], sys.argv[2], sys.argv[3]
    src = pathlib.Path(src)
    dst = pathlib.Path(__file__).parent / "digests" / area / kind / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(strip(src.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Published {dst.relative_to(pathlib.Path(__file__).parent)}")
