#!/usr/bin/env python3
"""Build the digest archive into one self-contained _site/index.html.

Reads digests/<Area>/<Kind>/*.md (Area = AI or Bio, Kind = Daily or Weekly),
converts the Markdown, tags each digest by topic, and inlines everything
into template.html. No third-party packages needed.

Sections whose heading starts with a word in HIDDEN_SECTIONS are left out
of the site (job-search notes stay private).
"""
import html, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "digests"
OUT = ROOT / "_site"
HIDDEN_SECTIONS = ("Jobs",)
# Housekeeping sections: shown, but not used for topic tags.
UNTAGGED_SECTIONS = ("Dropped", "Zotero", "Pharma", "Not", "Sources", "Quality")

# Topic tags: keyword patterns matched against each list item / paragraph.
TOPICS = {
    "Bio": {
        "Diabetes & obesity": r"diabet|insulin|glp-?1|incretin|semaglutide|tirzepatide|orforglipron|retatrutide|cagrisema|glyc|a1c|obes|weight|islet|beta-cell|rfx6|t1d|t2d",
        "Gene editing": r"crispr|gene[- ]edit|base edit|prime edit|editing|casgevy|nula-cel|verve|beam-|nex-z|lnp|lipid nanoparticle",
        "Epigenetics": r"epigen|methylat|tune-401",
        "Cell therapy": r"cell therap|cell-therap|stem-cell|zimislecel|risto-cel|hypoimmune|islet (replacement|transplant)|car-?t",
        "Immunology": r"immun|autoimmun|teplizumab|t-cell|antibod",
        "Oncology": r"oncolog|cancer|tumou?r|carcinoma|leuk|lymphom|myeloma",
        "Blood disorders": r"sickle|thalass|haemoglobin|hemoglobin|\bash\b|hba\b|hbf",
        "Heart & kidney": r"pcsk9|cardio|ldl|cholesterol|renal|kidney|heart",
        "Drug delivery": r"oral (semaglutide|tirzepatide|peptide|glp|insulin|delivery|formulation)|nanoparticle|nano-delivery|\blnp\b|drug delivery",
        "Approvals & regulation": r"\bfda\b|approv|\bema\b|clinical hold",
    },
    "AI": {
        "Frontier models": r"model|gpt|claude|gemini|fable|opus|llama|benchmark|open weights|pretrain",
        "Chips & Nvidia": r"nvidia|gpu|chip|accelerator|tpu|rubin|blackwell|h200|amd|tsmc",
        "Capex & money": r"capex|revenue|valuation|ipo|funding|shares|selloff|\$\d|billion|financ",
        "Power & data centres": r"power|grid|ercot|gigawatt|\bgw\b|data[- ]cent|nuclear|energy",
        "Export controls": r"export|bis\b|licen[cs]e|china|tariff",
        "Copyright & data": r"copyright|lawsuit|settlement|training data|authors|suit\b|nyt",
    },
}
TOPICS = {a: {k: re.compile(v, re.I) for k, v in d.items()} for a, d in TOPICS.items()}


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r'<span class="wl" title="\1">\2</span>', s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r'<span class="wl">\1</span>', s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    s = re.sub(r"(?<![\"=>])(https?://[^\s<)]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<em>\1</em>", s)
    s = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"<em>\1</em>", s)
    return s


def md_to_blocks(body):
    """Return (html, plain_text_blocks). Each list item / paragraph is a block
    with data-i so the page can highlight matches item by item."""
    out, blocks, para, lst = [], [], [], None
    sections, cur = [], ""
    hide = False

    def flush_para():
        nonlocal para
        if para:
            text = " ".join(para)
            blocks.append(text); sections.append(cur)
            out.append(f'<p data-i="{len(blocks)-1}">{inline(text)}</p>')
            para = []

    def close_list():
        nonlocal lst
        if lst:
            out.append(f"</{lst}>")
            lst = None

    for raw in body.splitlines():
        line = raw.rstrip()
        h = re.match(r"^(#{1,4})\s+(.*)", line)
        if h:
            flush_para(); close_list()
            level, text = len(h.group(1)), h.group(2).strip()
            if level == 1:
                continue  # title is shown separately
            cur = text
            hide = text.split(" ")[0].strip("():") in HIDDEN_SECTIONS
            if not hide:
                src = ' class="srch"' if text.lower().startswith("sources") else ""
                out.append(f"<h{level}{src}>{inline(text)}</h{level}>")
            continue
        if hide:
            continue
        m = re.match(r"^\s*([-*]|\d+\.)\s+(.*)", line)
        if m:
            flush_para()
            kind = "ol" if m.group(1)[0].isdigit() else "ul"
            if lst != kind:
                close_list(); out.append(f"<{kind}>"); lst = kind
            blocks.append(m.group(2)); sections.append(cur)
            out.append(f'<li data-i="{len(blocks)-1}">{inline(m.group(2))}</li>')
            continue
        if not line.strip():
            flush_para(); close_list(); continue
        if lst and raw.startswith("  "):  # continuation of a list item
            blocks[-1] += " " + line.strip()
            out[-1] = f'<li data-i="{len(blocks)-1}">{inline(blocks[-1])}</li>'
            continue
        close_list(); para.append(line.strip())
    flush_para(); close_list()
    return "\n".join(out), blocks, sections


def sources_of(b):
    """Distinct (site, url) pairs linked from one item, for the card's source row."""
    seen, out = set(), []
    for url in re.findall(r"\]\((https?://[^)\s]+)\)|(?<![(\"])(https?://[^\s<)]+)", b):
        u = (url[0] or url[1]).rstrip(".,;")
        site = re.sub(r"^www\.", "", re.sub(r"^https?://([^/]+).*", r"\1", u))
        if u not in seen:
            seen.add(u); out.append([site, u])
    return out


def strip_links(t):
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1", t)
    return re.sub(r"\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2", t)


def parse(path, area, kind):
    text = path.read_text(encoding="utf-8")
    meta = {}
    fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if fm:
        for l in fm.group(1).splitlines():
            if ":" in l:
                k, v = l.split(":", 1); v = v.strip()
                if v.startswith('"'):
                    try: v = json.loads(v)
                    except ValueError: v = v.strip('"')
                meta[k.strip()] = v
        text = text[fm.end():]
    t = re.search(r"^#\s+(.*)", text, re.M)
    title = meta.get("title") or (t.group(1).strip() if t else path.stem)
    body_html, blocks, sections = md_to_blocks(text)

    if kind == "Weekly":
        wk = meta.get("week", path.stem)
        cov = meta.get("covers", "")
        date = cov.split(" to ")[-1].strip() if " to " in cov else wk
    else:
        date = meta.get("date", path.stem)

    # Tag: a topic counts if it matches at least one item outside "Dropped".
    item_tags, tagcount = [], {}
    for b, sec in zip(blocks, sections):
        tags = [name for name, rx in TOPICS[area].items() if rx.search(b)]
        item_tags.append(tags)
        if not sec.startswith(UNTAGGED_SECTIONS):
            for tg in tags:
                tagcount[tg] = tagcount.get(tg, 0) + 1
    topics = sorted(tagcount, key=lambda k: -tagcount[k])

    # Stories: each substantive item outside housekeeping sections.
    stories = []
    for i, (b, sec) in enumerate(zip(blocks, sections)):
        if sec.startswith(UNTAGGED_SECTIONS) or b.startswith("_") or len(b) < 30:
            continue
        if re.match(r"(?i)nothing met", b):
            continue
        plain = re.sub(r"\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2", b)
        if sec.startswith("Added") or re.match(r"(?i)dropped|`?_?system", plain):
            continue
        kicker = ""
        m = re.match(r"\*\*(.+?)\*\*:?\s*(.*)", b)
        head, rest = (m.group(1), m.group(2)) if m else ("", b)
        if head.startswith("[[") and head.endswith("]]"):  # bold hub link = topic label
            kicker, head = strip_links(head), ""
        head = strip_links(head).strip().rstrip(":")
        rest = rest.lstrip(": ")
        if not head:
            # Headline = first sentence of the item.
            txt = rest
            mm = re.match(r"(.{25,160}?[^A-Z.\d][.:;])\s+(?=[A-Z\d\[*(])(.*)", txt, re.S)
            if mm:
                head, rest = mm.group(1).rstrip(".:;"), mm.group(2)
            else:
                head, rest = txt, ""
            head = re.sub(r"[*_`]", "", strip_links(head))
        head = re.sub(r"\s*→.*$", "", head).strip()
        if not kicker:
            hubs = re.findall(r"\[\[([^\]|]+)", b)
            kicker = hubs[0] if hubs else ""
        rest = re.sub(r"\s*→\s*(\[\[[^\]]+\]\]\s*(·\s*)?)+$", "", rest)
        watch = bool(re.match(r"(?i)worth watching", sec))
        stories.append({"i": i, "head": head, "kicker": kicker, "sec": sec, "html": inline(rest), "watch": watch,
                        "tags": item_tags[i], "src": sources_of(b)})

    summary = ""
    for b in blocks:
        if not b.startswith("_") and len(b) > 40:
            summary = strip_links(b)
            summary = re.sub(r"[*_`]", "", summary)
            break
    return {
        "id": f"{area.lower()}-{kind.lower()}-{path.stem}",
        "area": area, "kind": kind, "date": date,
        "week": meta.get("week"), "covers": meta.get("covers"),
        "title": title, "html": body_html,
        "blocks": [strip_links(b) for b in blocks],
        "itemTags": item_tags, "topics": topics,
        "summary": summary[:220], "stories": stories,
        "scanned": meta.get("items_scanned"), "kept": meta.get("items_kept"),
    }


def main():
    docs = []
    for area_dir in sorted(SRC.iterdir()):
        if not area_dir.is_dir() or area_dir.name not in TOPICS:
            continue
        for kind_dir in sorted(area_dir.iterdir()):
            if not kind_dir.is_dir():
                continue
            for f in sorted(kind_dir.glob("*.md")):
                docs.append(parse(f, area_dir.name, kind_dir.name))
    docs.sort(key=lambda d: (d["date"], d["kind"] == "Weekly", d["area"]), reverse=True)
    data = {"digests": docs, "topics": {a: list(t) for a, t in TOPICS.items()}}
    tpl = (ROOT / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(tpl.replace("/*__DATA__*/null", payload), encoding="utf-8")
    (OUT / ".nojekyll").write_text("")
    print(f"Built {len(docs)} digests -> {OUT/'index.html'}")


if __name__ == "__main__":
    main()
