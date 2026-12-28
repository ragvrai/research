# How a daily run publishes a digest

Every digest needs a `title:` line in its front matter: a short headline
(under about 60 characters) naming the day's main story, for example
`title: "Retatrutide beats tirzepatide head to head"`. Keep the file name
as the date. The site shows dates as 18 December 2026.

The copy in this repository is the original (since 28 December 2026). The old
copies in iCloud `Vault Digests/` are an archive and get no new files.

1. Write the digest outside the repository, named `YYYY-MM-DD.md` or `YYYY-Www.md`.
2. In a clone of this repository run
   `python3 publish.py <file> <Area> <Kind>` (for example
   `python3 publish.py /tmp/2026-12-15.md Bio Daily`).
   It writes `digests/<Area>/<Kind>/<file>.md` and REMOVES every section whose
   heading starts with "Jobs" (`## Jobs`, `## Jobs (Toronto)`, `### jobs`),
   because this repository is public. Never copy a digest in by hand.
3. `python3 build.py` must print `Built N digests` with no error.
4. `python3 -m unittest discover -s tests` must end with `OK`. If it does not,
   do NOT commit or push: anything pushed is public at once, even when the
   site is not redeployed. The message names the file and the problem. Fix the
   file and start again from step 1.
5. Commit as `Add <Area> <Kind> digest <date>` and push to `main`.
   GitHub Actions runs the same tests, then rebuilds the site within about a
   minute. If a test fails there, the site stays as it was.
6. Put the site link in the run's chat summary.

## Site lines

From 25 December 2026 the site shows each day as one lead, a few main stories,
then one-liners. An indented `Site:` line after an item's `Source:` line, with no
blank line between, says where the item goes. It is never shown as text. Parts are
split by ` | `, and the pieces inside a part by ` = `:

    - **Headline:** body
      Source: [Outlet](url) (news, article read).
      Site: lead | why: One or two sentences. | thread: chip-bill = Trump says he will sign = "I'm not going to do a veto." | due: 2027-01-01 = The chip bill becomes law

| Part | When | What |
|---|---|---|
| `lead`, `main`, `brief` | every item | One `lead` for the whole day across both digests, up to 3 `main`, the rest `brief`. An item with no rank is a `brief`. `more` is folded away. |
| `why:` | lead and main | One or two plain sentences that make sense without opening the story. |
| `thread: slug = step = detail` | only when it continues, or is likely to continue, one running story | The step in at most 8 words, and an optional short detail. `python3 build.py --threads` lists the slugs in use. |
| `due: YYYY-MM-DD = what happens` | only with an exact date in the source | Shown on the dates page and at the end of the timeline. |
| `tested:` | every biology item about a study | The furthest one reached: `tube`, `microbes`, `cells`, `animals`, `tissue` (samples from people), `people`, or `trial` (in people, no results yet). |
| `guess: Question? = Label: 74.3% = Label: 8.3%` | at most one a day | The first number is given, the second is the answer. Same unit for both. Don't give the answer away in `why:` or the headline. |
| `label:` | an item that explains, connects or compares | A few words above the headline in the full digest, such as `Explained`, `How it connects` or `In numbers`. The item is then printed like a main story there. |
| `on: YYYY-MM-DD` | only when a timeline step happened on another day than the digest's date | The day shown in the timeline. |

`build.py` stops with the file name if a line cannot be read.

The full digest page uses the same ranks: `lead` and `main` print in full. `brief`
and `more` print whole when the body is under about 450 characters, and otherwise
open in place. Weekly digests need no `Site:` lines and print every item in full.

## The deep story

Once a day, the digest that holds the `lead` tells it in full in a `## Deep story`
section, placed before the first section of items. It replaces the lead item's short
text on the full digest page and the story page, so it must cover everything that text says.
The lead item keeps its short text (for the cards), its `Source:` line with every source
the deep story uses, and its `Site:` line. `digests/AI/Daily/2026-12-28.md` is the model.

Use `###` headings, short paragraphs and lists. Three things are drawn specially:

- `### If someone asks: <question>` puts the text below it in a box.
- A list where every item starts with `**Name:**` is set as a table of names.
- A paragraph that starts with `**Changed since <date>:**` is marked as a correction.

## Figures

A figure is one line. Put it on its own line in the deep story, or indented under an
item between the body and the `Source:` line. Parts are split by ` | `, pieces by ` = `.
`Note:` at the end is optional and may hold links.

    Bars: Nvidia = 101 = $101,000 | *Oracle = 420 = over $420,000 | Note: What the bars show.
    Compare: 19 December = 27 December | Length = 896 pages = 2,478 pages | Peer review = Not yet = Not yet
    Until: 2026-12-28 | He does nothing. = 2027-01-01 = It becomes law. | He vetoes it. = 2027-01-03 noon = Congress can override him.

`Bars` takes label, number, text shown, and `*` marks the bar the story is about.
`Compare` starts with the column names, then one part per row. `Until` starts with the
first day, then outcome, last day and text, over 14 days at most. Use a figure only when
the numbers or dates are in a source.

An optional `## Worth reading in full` section, before Dropped, holds one item:
`- **[Title](url)** Outlet. Why it is worth the time.`

To correct a published digest, edit it in `digests/`, then follow steps 3 to 5.
Never add a Jobs section here by hand: the repository is public.
