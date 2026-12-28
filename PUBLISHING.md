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

`build.py` stops with the file name if a line cannot be read.

The full digest page uses the same ranks: `lead` and `main` print in full, `brief`
and `more` are headlines that open in place under their section. Weekly digests
need no `Site:` lines and print every item in full.

To correct a published digest, edit it in `digests/`, then follow steps 3 to 5.
Never add a Jobs section here by hand: the repository is public.
