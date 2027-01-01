#!/usr/bin/env python3
"""Build the digest archive into one self-contained _site/index.html.

Reads digests/<Area>/<Kind>/*.md (Area = AI or Bio, Kind = Daily or Weekly),
converts the Markdown, tags each digest by topic, and inlines everything
into template.html. No third-party packages needed.

Sections whose heading starts with a word in HIDDEN_SECTIONS are left out
of the site (job-search notes stay private).

An item may end with an indented "Site:" line. It is never shown as text: it
tells the page how to rank the story and what else to draw. PUBLISHING.md
describes it.
"""
import datetime, html, json, os, re, sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "digests"
OUT = ROOT / "_site"
HIDDEN_SECTIONS = ("Jobs",)
# Housekeeping sections: shown, but not used for topic tags.
UNTAGGED_SECTIONS = ("Dropped", "Zotero", "Pharma", "Not", "Sources", "Quality", "Worth reading in full")
# Housekeeping sections that start closed in the full digest.
FOLDED_SECTIONS = ("Dropped", "Zotero", "Sources", "Quality")
# Items that are not stories: "nothing today" notes and the weekly's summary lines.
NOT_A_STORY = re.compile(r"(?i)[*_]*(nothing (new|met)|(I found )?no new\b|numbers that moved|why they belong together)")

RANKS = ("lead", "main", "brief", "more")
TESTED = ("tube", "microbes", "cells", "animals", "tissue", "people", "trial")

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


def site_line(text):
    """Read "lead | why: … | thread: slug = step = detail | due: 2027-01-01 = … |
    tested: people | guess: Question? = Label: 74.3% = Label: 8.3%"."""
    out = {}
    for part in filter(None, (x.strip() for x in text.split("|"))):
        key, _, val = (x.strip() for x in part.partition(":"))
        vals = [v.strip() for v in val.split(" = ")]
        if part in RANKS:
            key, new = "rank", part
        elif key in ("why", "label") and val:
            new = val
        elif key == "on" and val:
            new = datetime.date.fromisoformat(val).isoformat()
        elif key == "tested" and val in TESTED:
            new = val
        elif key == "thread" and len(vals) in (2, 3) and all(vals) and re.fullmatch(r"[a-z0-9-]+", vals[0]):
            new = {"id": vals[0], "step": vals[1], "detail": vals[2] if len(vals) > 2 else ""}
        elif key == "due" and len(vals) == 2 and all(vals):
            datetime.date.fromisoformat(vals[0])  # raises ValueError on a wrong date
            new = {"date": vals[0], "text": vals[1]}
        elif key == "guess" and len(vals) == 3:
            bars = [re.fullmatch(r"(.+?):\s*([\d.]+)\s*(.*)", v) for v in vals[1:]]
            if not all(bars) or len({b[3] for b in bars}) > 1:
                raise ValueError(f"cannot read {part!r}")
            new = {"q": vals[0], "unit": bars[0][3], "bars": [[b[1], float(b[2])] for b in bars]}
        else:
            raise ValueError(f"cannot read {part!r}")
        if key in out:
            raise ValueError(f"{key} is there twice")
        out[key] = new
    return out


FIGURES = ("Bars:", "Compare:", "Until:")


def figure(line):
    """Draw one figure line. Parts are split by " | " and the pieces inside by " = ".
    Bars: Nvidia = 101 = $101,000 | *Oracle = 420 = over $420,000 | Note: text
    Compare: First column = Second column | Row = cell = cell
    Until: 2026-12-28 | He does nothing. = 2027-01-01 = It becomes law. | Note: text"""
    kind, _, rest = line.partition(":")
    rows = [[c.strip() for c in part.split(" = ")] for part in rest.split(" | ")]
    note = ""
    if len(rows[-1]) == 1 and rows[-1][0].startswith("Note:"):
        note = f"<figcaption>{inline(rows.pop()[0][5:].strip())}</figcaption>"
    width = {"Bars": 3, "Until": 3}.get(kind, len(rows[0]) + 1)
    data = rows if kind == "Bars" else rows[1:]
    if len(data) < 2 or any(len(r) != width or not all(r) for r in data) or (kind == "Until" and len(rows[0]) != 1):
        raise ValueError(f"cannot read {line[:60]!r}")
    if kind == "Bars":
        top = max(float(r[1]) for r in rows)
        return '<figure class="barlist">' + "".join(
            f'<div{" class=hot" if n[0] == "*" else ""}><span>{inline(n.lstrip("*"))}</span>'
            f'<i style="width:{float(v) / top * 100:.1f}%"></i><b>{inline(shown)}</b></div>'
            for n, v, shown in rows) + note + "</figure>"
    if kind == "Compare":
        head = "".join(f'<th scope="col">{inline(c)}</th>' for c in rows[0])
        return '<figure class="compare"><table><thead><tr><td></td>' + head + "</tr></thead><tbody>" + "".join(
            f'<tr><th scope="row">{inline(r[0])}</th>' + "".join(f"<td>{inline(c)}</td>" for c in r[1:]) + "</tr>"
            for r in data) + "</tbody></table>" + note + "</figure>"
    # Until: one bar per outcome over the days from the first date to the last. "noon" stops halfway through a day.
    start = datetime.date.fromisoformat(rows[0][0])
    ends = [(datetime.date.fromisoformat(r[1].split()[0]) - start).days + (.5 if r[1].endswith(" noon") else 1)
            for r in data]
    days = [start + datetime.timedelta(i) for i in range(int(max(ends) + .5))]
    if min(ends) <= 0 or len(days) > 14:
        raise ValueError("Until: needs dates after the first one, at most 14 days in all")
    cal = "".join(f'<span>{d.day}{"<br>" + d.strftime("%b") if i == 0 or d.day == 1 else ""}</span>'
                  for i, d in enumerate(days))
    return (f'<figure class="until"><div class="cal" aria-hidden="true" style="--n:{len(days)}">{cal}</div>' + "".join(
        f'<div class="opt"><i style="width:{e / len(days) * 100:.1f}%"></i><p><b>{inline(r[0])}</b> {inline(r[2])}</p></div>'
        for r, e in zip(data, ends)) + note + "</figure>")


def deep_story(text):
    """The main story told in full: Markdown with ### headings and figure lines."""
    body = re.sub(r' data-i="\d+"', "", md_to_blocks(text)[0])
    out = []
    for part in re.split(r"(?=<h3>)", body):
        ask = re.match(r"<h3>If someone asks: (.*?)</h3>(.*)", part, re.S)
        if ask:  # everything up to the next heading goes in the box
            q = ask[1][0].upper() + ask[1][1:]
            part = f'<aside class="ask"><div class="kicker">If someone asks</div><h3>{q}</h3>{ask[2]}</aside>'
        else:  # a list where every item starts with "**Name:**" lines the names up
            part = re.sub(r"<ul>\n((?:<li><strong>[^<]+:</strong>.*</li>\n)+)</ul>", lambda m: "<dl>" + re.sub(
                r"<li><strong>([^<]+):</strong>\s*(.*)</li>", r"<div><dt>\1</dt><dd>\2</dd></div>", m[1]) + "</dl>", part)
        out.append(part)
    return '<div class="deep">' + "".join(out).replace(
        "<p><strong>Changed since", '<p class="fix"><strong>Changed since') + "</div>"


def md_to_blocks(body):
    """Return (html, plain_text_blocks, sections, site_lines). Each list item /
    paragraph is a block with data-i so the page can highlight matches item by item.
    A figure under an item is kept as "fig" in its site line."""
    out, blocks, para, lst = [], [], [], None
    sections, cur, site = [], "", {}
    hide = fold = False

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
            if fold and level <= 2:
                out.append("</details>")
                fold = False
            if level == 1:
                continue  # title is shown separately
            cur = text
            hide = text.split(" ")[0].strip("():") in HIDDEN_SECTIONS
            if not hide and level == 2 and text.startswith(FOLDED_SECTIONS):
                fold = True
                out.append(f'<details class="fold"><summary>{inline(text)}</summary>')
            elif not hide:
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
        if lst and raw.startswith("  ") and line.strip().startswith("Site:"):
            item = site.setdefault(len(blocks) - 1, {})
            if set(item) - {"fig"}:
                raise ValueError("an item has two Site: lines")
            item.update(site_line(line.strip()[5:]))
            continue
        if line.strip().startswith(FIGURES):
            if lst and raw.startswith("  "):
                item = site.setdefault(len(blocks) - 1, {})
                item["fig"] = item.get("fig", "") + figure(line.strip())
            else:
                flush_para(); close_list(); out.append(figure(line.strip()))
            continue
        if line.strip().startswith("Site:"):
            raise ValueError("a Site: line must be indented under a list item, with no blank line before it")
        if lst and raw.startswith("  "):  # continuation of a list item
            blocks[-1] += " " + line.strip()
            out[-1] = f'<li data-i="{len(blocks)-1}">{inline(blocks[-1])}</li>'
            continue
        close_list(); para.append(line.strip())
    flush_para(); close_list()
    if fold:
        out.append("</details>")
    return "\n".join(out), blocks, sections, site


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
    # The main story in full. It is drawn in place of the lead item's short text.
    deep = re.search(r"^## Deep story[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if deep:
        text = text[:deep.start()] + text[deep.end():]
    try:
        body_html, blocks, sections, site = md_to_blocks(text)
        if deep:
            lead = [s for s in site.values() if s.get("rank") == "lead"]
            if len(lead) != 1:
                raise ValueError("a Deep story needs one item with Site: lead")
            lead[0]["deep"] = deep_story(deep[1])
    except ValueError as e:
        sys.exit(f"{path.name} ({area} {kind}): {e}")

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
        if NOT_A_STORY.match(b):
            continue
        plain = re.sub(r"\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2", b)
        if (sec.startswith("Added") and not sec.startswith("Added later")) or re.match(r"(?i)dropped|`?_?system", plain):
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
                        "tags": item_tags[i],
                        # Day-page label: a topic the headline names, else the hub.
                        "topic": next((t for t in item_tags[i] if TOPICS[area][t].search(head)), kicker),
                        "src": sources_of(b), **site.get(i, {})})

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
    if "--threads" in sys.argv:  # running stories a new digest can continue
        last = {}
        for d in reversed(docs):
            for s in d["stories"]:
                if "thread" in s:
                    last[s["thread"]["id"]] = f'{d["date"]}  {s["thread"]["step"]}'
        for k, v in sorted(last.items(), key=lambda x: x[1], reverse=True):
            print(f"{k}: {v}")
        return
    data = {"digests": docs, "topics": {a: list(t) for a, t in TOPICS.items()}}
    tpl = (ROOT / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(tpl.replace("/*__DATA__*/null", payload), encoding="utf-8")
    for icon in sorted((ROOT / "icons").iterdir()):  # logo for Safari Favorites and browser tabs
        shutil.copyfile(icon, OUT / icon.name)
    (OUT / ".nojekyll").write_text("")
    print(f"Built {len(docs)} digests -> {OUT/'index.html'}")


if __name__ == "__main__":
    main()
