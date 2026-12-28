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

To correct a published digest, edit it in `digests/`, then follow steps 3 to 5.
Never add a Jobs section here by hand: the repository is public.
