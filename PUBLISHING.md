# How a daily run publishes a digest

Every digest needs a `title:` line in its front matter: a short headline
(under about 60 characters) naming the day's main story, for example
`title: "Retatrutide beats tirzepatide head to head"`. Keep the file name
as the date. The site shows dates as dd/mm/yy.

After the run has written its digest to
`~/Library/Mobile Documents/iCloud~md~obsidian/Documents/Vault Digests/<Area>/<Kind>/<file>.md`:

1. Stage that file into the cloud container (`device_stage_files`).
2. In a clone of this repository run
   `python3 publish.py <staged file> <Area> <Kind>` (for example
   `python3 publish.py /mnt/user-data/uploads/.../2026-12-15.md Bio Daily`).
   It writes `digests/<Area>/<Kind>/<file>.md` and REMOVES every section whose
   heading starts with "Jobs" (`## Jobs`, `## Jobs (Toronto)`, `### jobs`),
   because this repository is public. Never copy a digest in by hand.
3. `python3 build.py` must print `Built N digests` with no error.
4. `python3 -m unittest discover -s tests` must end with `OK`. If it does not,
   do NOT commit or push: anything pushed is public at once, even when the
   site is not redeployed. The message names the file and the problem. Fix the
   iCloud original and start again from step 1.
5. Commit as `Add <Area> <Kind> digest <date>` and push to `main`.
   GitHub Actions runs the same tests, then rebuilds the site within about a
   minute. If a test fails there, the site stays as it was.
6. Put the site link in the run's chat summary.

Do not edit digests here by hand: the iCloud copy is the original. Fix it
there and publish again.
