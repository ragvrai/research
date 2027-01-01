"""Checks that run on pull requests and before every deploy.

Run locally: python3 -m unittest discover -s tests -v

They cover what PUBLISHING.md asks of a digest and nothing about its wording,
sections or length, so an ordinary daily digest always passes.
"""
import datetime
import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIGESTS = ROOT / "digests"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

import build  # noqa: E402
import publish  # noqa: E402

AREAS = ("AI", "Bio")
KINDS = ("Daily", "Weekly")

# "Jobs" is spelled out so that emptying the lists in the scripts cannot turn
# the check off. The pattern is kept apart from the ones in publish.py so that a
# mistake there cannot hide itself here.
PRIVATE = sorted({"Jobs", *publish.PRIVATE, *build.HIDDEN_SECTIONS})
PRIVATE_HEADING = re.compile(
    r"^(?: {0,3}>[ \t]?)* {0,3}#{1,6}[ \t]+(?:\[\[[^\]|]*\|)?[\W_]*(?:%s)(?![^\W_])"
    % "|".join(map(re.escape, PRIVATE)), re.I)


def private_lines(text):
    """Line numbers of private headings, and of the first line publish.py would remove."""
    lines, kept = text.splitlines(), publish.strip(text).splitlines()
    found = {n for n, line in enumerate(lines, 1) if PRIVATE_HEADING.match(line)}
    if kept != lines:
        found.add(next((n for n, (a, b) in enumerate(zip(lines, kept), 1) if a != b), len(kept) + 1))
    return sorted(found)


def digest_files():
    """Every file under digests/, except hidden ones such as .DS_Store."""
    return sorted(p for p in DIGESTS.rglob("*")
                  if p.is_file() and not p.name.startswith("."))


def rel(path):
    return path.relative_to(ROOT).as_posix()


def layout_problem(path):
    """Why a file breaks digests/<Area>/<Kind>/<date>.md, or None."""
    parts = path.relative_to(DIGESTS).parts
    if len(parts) != 3 or parts[0] not in AREAS or parts[1] not in KINDS:
        return "must be in digests/<AI or Bio>/<Daily or Weekly>/"
    kind, name = parts[1], parts[2]
    try:
        if kind == "Daily":
            m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)\.md", name)
            datetime.date(*map(int, m.groups()))
        else:
            m = re.fullmatch(r"(\d{4})-W(\d\d)\.md", name)
            datetime.date.fromisocalendar(*map(int, m.groups()), 1)
    except (AttributeError, ValueError):  # no match, or no such day or week
        want = "YYYY-MM-DD.md" if kind == "Daily" else "YYYY-Www.md"
        return f"a {kind} file must be named {want} with a real date"
    return None


def title_problem(text):
    """Why the title cannot be read from the front matter, or None."""
    fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)  # same pattern as build.py
    if not fm:
        return "no front matter between two --- lines at the top of the file"
    title = re.search(r"^title:(.*)$", fm.group(1), re.M)
    if not title:
        return "no title: line in the front matter"
    if not title.group(1).strip().strip("\"'").strip():
        return "the title: line is empty"
    return None


class PublishStripsPrivateSections(unittest.TestCase):
    BEFORE = ('---\ntitle: "T"\ndate: 2026-01-02\n---\n# Bio digest: 2026-01-02\n\n'
              "## What changed\n\n- Kept item about jobs\n\n")
    JOBS = "## Jobs\n\n- PRIVATE-A\n\n### Toronto\n\n- PRIVATE-B\n\n"
    AFTER = "## Sources\n\n- Kept source\n"

    def test_section_in_the_middle(self):
        self.assertEqual(publish.strip(self.BEFORE + self.JOBS + self.AFTER),
                         self.BEFORE + self.AFTER)

    def test_section_at_the_end(self):
        self.assertEqual(publish.strip(self.BEFORE + self.JOBS), self.BEFORE)

    def test_repeated_section(self):
        text = self.BEFORE + self.JOBS + self.AFTER + self.JOBS
        self.assertEqual(publish.strip(text), self.BEFORE + self.AFTER)

    def test_every_form_of_the_heading(self):
        for heading in ("## Jobs (Toronto)", "## Jobs: Toronto", "## jobs", "## JOBS",
                        "## **Jobs**", "## [[Jobs]]", "## Jobs ##", " ## Jobs", "# Jobs",
                        "## _Jobs_", "## __Jobs__", "Jobs\n----", "**Jobs** (Toronto)\n===",
                        "## [[Career|Jobs]]", "## [Jobs](https://example.com)", "Jobs\n(Toronto)\n---",
                        "> ## Jobs", "> [!note] Jobs", "> [!tip]- Jobs in Toronto", "**Jobs in Toronto**", "**Jobs**", "**Jobs:**", "**Jobs (Toronto)**"):
            with self.subTest(heading):
                text = f"{self.BEFORE}{heading}\n\n- PRIVATE\n\n### Toronto\n\n- PRIVATE\n"
                self.assertEqual(publish.strip(text), self.BEFORE)
                self.assertEqual(private_lines(text), [self.BEFORE.count("\n") + 1])

    def test_a_rule_inside_a_private_section_does_not_end_it(self):
        text = self.BEFORE + "## Jobs\n\nPRIVATE\n---\nPRIVATE\n\n" + self.AFTER
        self.assertEqual(publish.strip(text), self.BEFORE + self.AFTER)

    def test_windows_line_endings(self):
        text = self.BEFORE + "Jobs\n---\n\nPRIVATE\n\n" + self.AFTER
        self.assertEqual(publish.strip(text.replace("\n", "\r\n")),
                         (self.BEFORE + self.AFTER).replace("\n", "\r\n"))

    def test_a_code_block_inside_a_private_section_does_not_end_it(self):
        for mark in ("```", "~~~~"):
            text = f"{self.BEFORE}## Jobs\n\n{mark}sh\n# Notes\nPRIVATE\n{mark}\n\nPRIVATE\n\n{self.AFTER}"
            self.assertEqual(publish.strip(text), self.BEFORE + self.AFTER)

    def test_a_comment_inside_a_private_section_does_not_end_it(self):
        text = self.BEFORE + "## Jobs\n\n<!--\n## Old list\n-->\nPRIVATE\n\n" + self.AFTER
        self.assertEqual(publish.strip(text), self.BEFORE + self.AFTER)

    def test_nothing_private_survives_in_any_mix_of_layouts(self):
        starts = ["## Jobs", "### Jobs (Toronto)", "# __Jobs__", "## [[Career|Jobs]]", "Jobs\n---",
                  "Jobs\n(Toronto)\n===", "> ## Jobs", "**Jobs**", "> [!note]- Jobs"]
        before = ["", "***\n", "---\n", "```\ncode\n```\n", "- item\n", "Text\n", "> quote\n", "<!-- note -->\n"]
        inside = ["PRIVATE\n", "- PRIVATE\n---\nPRIVATE\n", "```sh\n# a\nPRIVATE\n```\nPRIVATE\n",
                  "<!--\n# old\n-->\nPRIVATE\n", "> # quoted\n\nPRIVATE\n", "~~~\n```\n# a\n~~~\nPRIVATE\n"]
        for start, lead, body, eol in itertools.product(starts, before, inside, ("\n", "\r\n")):
            text = f"{self.BEFORE}{lead}{start}\n\n{body}\n# Public\n\n- Kept source\n".replace("\n", eol)
            with self.subTest(text=text):
                result = publish.strip(text)
                self.assertNotIn("PRIVATE", result)
                self.assertIn("Kept source", result)
                self.assertTrue(result.startswith(self.BEFORE.replace("\n", eol)))

    def test_a_higher_private_heading_widens_the_section(self):
        for higher in ("Jobs\n---", "## Jobs"):
            text = f"{self.BEFORE}### Jobs\n\nPRIVATE\n\n{higher}\n\n### Canada\n\nPRIVATE\n\n{self.AFTER}"
            self.assertEqual(publish.strip(text), self.BEFORE + self.AFTER)

    def test_subsection_ends_at_the_next_heading_of_its_level(self):
        rest = "### Trials\n\n- Kept\n\n" + self.AFTER
        self.assertEqual(publish.strip(self.BEFORE + "### Jobs\n\n- PRIVATE\n\n" + rest),
                         self.BEFORE + rest)

    def test_headings_that_only_mention_jobs_are_kept(self):
        text = self.BEFORE + "## AI and jobs\n\n- **Jobs** data\n\nJobs grew.\n\n**Jobs** grew, **too**, in May.\n\n**Jobs report beats forecasts**\n\n## Job cuts at Intel\n\n- Jobs data\n---\n\n  - Jobs data\n---\n"
        self.assertEqual(publish.strip(text), text)
        self.assertEqual(private_lines(text), [])

    def test_digest_without_one_is_unchanged(self):
        self.assertEqual(publish.strip(self.BEFORE + self.AFTER),
                         self.BEFORE + self.AFTER)

    def test_command_writes_the_stripped_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            shutil.copy(ROOT / "publish.py", tmp)
            src = tmp / "2026-01-02.md"
            src.write_text(self.BEFORE + self.JOBS + self.AFTER, encoding="utf-8")
            subprocess.run([sys.executable, str(tmp / "publish.py"), str(src), "Bio", "Daily"],
                           check=True, stdout=subprocess.DEVNULL)
            out = tmp / "digests" / "Bio" / "Daily" / "2026-01-02.md"
            self.assertEqual(out.read_text(encoding="utf-8"), self.BEFORE + self.AFTER)


class CommittedDigests(unittest.TestCase):
    def setUp(self):
        self.files = digest_files()
        self.assertTrue(self.files, "no digests found")

    def report(self, problems):
        if problems:
            self.fail("\n" + "\n".join(problems))

    def test_no_private_section(self):
        # Workflow logs are public: name the line, never print its text.
        self.report([
            f"{rel(p)}:{n}: private section heading"
            for p in self.files
            for n in private_lines(p.read_text(encoding="utf-8", errors="replace"))])

    def test_file_name_and_folder(self):
        found = [(p, layout_problem(p)) for p in self.files]
        self.report([f"{rel(p)}: {why}" for p, why in found if why])

    def test_front_matter_and_title(self):
        found = [(p, title_problem(p.read_text(encoding="utf-8")))
                 for p in self.files if p.suffix == ".md"]
        self.report([f"{rel(p)}: {why}" for p, why in found if why])


class SiteLines(unittest.TestCase):
    ITEM = "## What changed\n\n- **Head:** Text.\n  Source: [A](https://example.com) (news).\n"

    def test_read_and_never_shown(self):
        html, blocks, _, site = build.md_to_blocks(
            self.ITEM + "  Site: lead | why: Because. | thread: a-b = Step = Detail | due: 2027-01-01 = Then"
                        " | tested: people | guess: How many? = One: 74.3% = Two: 8.3%\n- **Next:** Item.\n")
        self.assertEqual(site[0]["rank"], "lead")
        self.assertEqual(site[0]["thread"], {"id": "a-b", "step": "Step", "detail": "Detail"})
        self.assertEqual(site[0]["due"], {"date": "2027-01-01", "text": "Then"})
        self.assertEqual(site[0]["guess"]["bars"], [["One", 74.3], ["Two", 8.3]])
        self.assertEqual(len(blocks), 2)
        self.assertNotIn("Because", html + "".join(blocks))

    def test_mistakes_are_named(self):
        for bad in ("leed", "due: 2027-02-30 = Then", "due: soon = Then", "tested: mice", "why:",
                    "thread: A B = Step", "guess: Q? = One: 5", "guess: Q? = One: 5% = Two: 5 kg", "lead | main"):
            with self.subTest(bad), self.assertRaises(ValueError):
                build.md_to_blocks(self.ITEM + f"  Site: {bad}\n")

    def test_a_site_line_outside_an_item_is_refused(self):
        for text in (self.ITEM + "\n  Site: lead\n", "Site: lead\n", self.ITEM + "Site: lead\n"):
            with self.subTest(text), self.assertRaises(ValueError):
                build.md_to_blocks(text)

    def test_figures(self):
        site = build.md_to_blocks(self.ITEM + "  Bars: A = 1 = one | *B = 4 = four | Note: Why.\n  Site: brief | label: In numbers | on: 2026-12-27\n")[3][0]
        self.assertEqual((site["rank"], site["label"], site["on"]), ("brief", "In numbers", "2026-12-27"))
        self.assertIn("width:25.0%", site["fig"])
        until = build.figure("Until: 2026-12-28 | Nothing. = 2027-01-01 = Law. | Veto. = 2027-01-03 noon = Override.")
        self.assertIn("width:71.4%", until)
        self.assertIn("width:92.9%", until)
        self.assertIn("<td>b</td>", build.figure("Compare: One = Two | Row = a = b | Next = c = d"))
        for bad in ("Bars: A = 1 = one", "Bars: A = x = one | B = 2 = two", "Compare: One = Two | Row = a | Next = b",
                    "Until: 2026-12-28 | A = 2026-12-20 = b | C = 2026-12-29 = d"):
            with self.subTest(bad), self.assertRaises(ValueError):
                build.figure(bad)

    def test_deep_story(self):
        deep = build.deep_story("### Who\n\n- **Ann:** Yes.\n- **Bo:** No.\n\n### If someone asks: why?\n\nBecause.\n\n### After\n\nText.\n")
        self.assertIn("<dl><div><dt>Ann</dt><dd>Yes.</dd></div>", deep)
        self.assertRegex(deep, r'(?s)<aside class="ask">.*Because\.</p>\s*</aside><h3>After</h3>')

    def test_one_lead_a_day(self):
        leads = {}
        for path in DIGESTS.glob("*/Daily/*.md"):
            site = build.md_to_blocks(path.read_text(encoding="utf-8"))[3]
            for line in site.values():
                if line.get("rank") == "lead":
                    leads.setdefault(path.stem, []).append(rel(path))
        self.assertEqual({d: p for d, p in leads.items() if len(p) > 1}, {}, "more than one lead story for a day")


class BuiltSite(unittest.TestCase):
    def test_contains_every_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for name in ("build.py", "template.html"):
                shutil.copy(ROOT / name, tmp)
            shutil.copytree(DIGESTS, tmp / "digests")
            shutil.copytree(ROOT / "icons", tmp / "icons")
            run = subprocess.run([sys.executable, str(tmp / "build.py")],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            self.assertEqual(run.returncode, 0, "build.py failed:\n" + run.stderr)
            page = (tmp / "_site" / "index.html").read_text(encoding="utf-8")
            for icon in ("apple-touch-icon.png", "favicon.ico", "favicon.svg"):
                self.assertIn(f'href="{icon}"', page)
                self.assertTrue((tmp / "_site" / icon).is_file(), icon + " was not published")

        start = page.find('{"digests": ')
        self.assertNotEqual(start, -1, "the page holds no digest data")
        built = json.JSONDecoder().raw_decode(page, start)[0]["digests"]

        want = {"-".join(p.relative_to(DIGESTS).with_suffix("").parts).lower(): rel(p)
                for p in digest_files()}
        got = [d["id"].lower() for d in built]
        missing = [path for key, path in want.items() if key not in got]
        self.assertEqual(missing, [], "digests missing from the built page")
        self.assertEqual(len(got), len(want), "the page has extra or repeated digests")
        empty = [want[d["id"].lower()] for d in built if not d["html"].strip()]
        self.assertEqual(empty, [], "digests with no text on the built page")


if __name__ == "__main__":
    unittest.main()
