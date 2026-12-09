# QSource archiver

Makes a portable archive of the QSource pages on https://f3nation.com/q-source
before the Genie Rocket site is switched off. It only reads the site.

## Run it

Needs Node.js 18 or newer. From this folder:

```
npm install
npx playwright install chromium
node scrape.js --headed
```

`--headed` opens a visible browser window. f3nation.com is behind Cloudflare,
which may show a "verify you are human" check on the first page: tick it in
that window and the script carries on by itself. Leave the window alone
otherwise. A run of a few hundred pages takes roughly 15–30 minutes.

The script reads the list of QSource pages from the QSource menu on each
page (50 pages: 46 QPoints plus the Get Right, Live Right, Lead Right and
Leave Right landing pages), plus `/q-source` and its list view.

Options: `--out <folder>`, `--delay <ms>` (default 1500, be gentle with the
site), `--max-pages <n>`, `--no-link-check`.

## Pages saved by hand instead

If the crawl can't get through, save pages from your browser (Ctrl+S,
"Webpage, Complete", which also writes a `<name>_files` folder holding the
images; keep it next to the .html) into one folder and run:

```
node scrape.js --from-files "path/to/that/folder"
```

It makes the same archive from the saved files, with no network access to
f3nation.com. Pages saved so far are kept in `archive/saved-pages/` at the
top of this repo.

## What you get (in `qsource-archive/`)

```
00-overview-and-other/   landing page and anything not placed in a section
01-foundations/          F.x pages
02-get-right/            Q1.x
03-live-right/           Q2.x
04-lead-right/           Q3.x
05-leave-right/          Q4.x
media/                   images, audio, PDFs used by the pages
index.json               title, QSource ref, section, original URL, local files
MIGRATION-REPORT.md      missing content, failed downloads, broken links
crawl-log.txt
```

Each page is saved twice: `<name>.html` is the fully rendered page exactly as
the browser received it; `<name>.md` is the main content converted to
Markdown with nothing reworded, with front matter holding the title, QSource
reference and original URL. Images point at the copies in `media/`; links are
made absolute so they still work; embedded podcast/video players are kept as
links.

Pages are placed in a section by their reference number (F, Q1–Q4), then by
the navigation group they sit under, then by URL or title words. Check the
"Possible missing content" list in the report after a run.
