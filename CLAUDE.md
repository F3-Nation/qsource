# QSource

See README.md for how the site is built and deployed.

## Git

- Commit and push straight to `main` when work is done, unless told otherwise.
- Every push to `main` redeploys the live site (qsource.f3nation.com), so make
  sure `python3 scripts/build.py` runs cleanly before pushing.
- The current version (`content/qsource/`) is a living text: make wording
  edits there when the user asks for them (for example, approved corrections
  from the editors' Google Docs). Don't make unrequested wording changes.
- The Spanish translation (`content/qsource-es/`) follows the English: when you
  change wording in `content/qsource/`, make the same change in the matching
  Spanish file, using `content/qsource-es-glossary.md`, and run
  `python3 scripts/check_translation.py`.
- Never edit the earlier versions: the 2017 Handbook and 2018 Manual
  (`content/*.json`) and the f3nation.com archive (`archive/`) stay exactly as
  written, typos included (see README.md).
