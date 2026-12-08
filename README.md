# QSource

Static site for QSource, the F3 leadership manual, published at
**https://qsource.f3nation.com** (Firebase Hosting site `f3-qsource.web.app`,
project `f3-qsource`). It will move to **https://f3qsource.com** later; see
[Custom domains](#custom-domains). It presents each version of the text unedited and clearly
labelled, so readers can compare versions. Plain HTML/CSS, full-text search by
[Pagefind](https://pagefind.app/), deployed with Firebase Hosting.

Based on the original site by SoleKIDsRunning
(<https://github.com/SoleKIDsRunning/f3qsource>).

**Want to fix a typo or change a picture?** See [EDITING.md](EDITING.md).

## The text must not be edited

The original wording is the point of this site. Misspellings, typos and slips
in the source PDFs (e.g. "Ecclesiastics 4:12", "TGalations 5:22-23",
"12Timothy 2:4") are kept deliberately: they are part of the author's voice.
Do not correct, normalise or "clean up" anything in `content/`. Only layout
(line breaks, page numbers, page headers) is removed during conversion.

## Versions on the site

| Path    | Source                                                       |
|---------|--------------------------------------------------------------|
| `/2017/` | *QSource: The F3 Leadership Handbook* (PDF saved Jan 2017): StartEx, Q1–Q4, EndEx |
| `/2018/` | *QSource: The F3 Manual Of Leadership* (PDF created May 2018): Foundation, Q1, Q2, plus the Appendix A lexicon |

Every section page names its version and links to the same QPoint in the other
versions (matched by name; see `ALIASES` in `scripts/build.py`).

## Layout

- `content/*.json`: the text, one record per section, extracted from the PDFs.
  This is the source of truth for the pages.
- `scripts/pdf_to_sections.py`: PDF → JSON converter. Text is kept verbatim.
- `scripts/build.py`: JSON → HTML. Generates `index.html`, `404.html`,
  `robots.txt`, `sitemap.xml`, `search/`, `versions/`, `about-the-author/`,
  `2017/` and `2018/`. The page template (header, footer, fonts) is the
  `page()` function. Old `/2021/` URLs redirect to `/2017/` (see
  `firebase.json`).
- `assets/style.css`: the one stylesheet. Brand colours are the variables at
  the top.
- `assets/img/`: F3 logo (from F3 Nation's own repositories), social-share
  image, phone icon and the author photo.
- `pagefind/` (not committed): the search index, built at deploy time.

## Building locally

```
python3 scripts/build.py              # regenerate the HTML
npx pagefind@1.4.0 --site .           # build the search index (needs Node)
python3 -m http.server 8000           # then open http://localhost:8000
```

The generated pages are not committed (see `.gitignore`): the deploy
workflows run `build.py` and Pagefind, so the live site always matches
`content/` and `scripts/`.

## Regenerating content from the PDFs

```
pdftohtml -xml -i -q "QSource The F3 Leadership Handbook.pdf" h21   # poppler-utils
python3 scripts/pdf_to_sections.py h21.xml 2017 > content/2017-handbook.json
pdftotext -layout "QSource.Quadrants 1+2 (2018).pdf" q18.txt
python3 scripts/pdf_to_sections.py --glossary q18.txt > content/2018-lexicon.json
python3 scripts/build.py
```

## Deploying

- **Live site:** every push to `main` runs
  `.github/workflows/firebase-hosting-merge.yml` (build → search index →
  Firebase deploy). It can also be run by hand from the Actions tab.
- **Previews:** every pull request gets a temporary preview URL (valid 7 days),
  posted as a comment by `.github/workflows/firebase-hosting-pull-request.yml`.

Both need a repository secret named `FIREBASE_SERVICE_ACCOUNT_F3_QSOURCE`
holding the JSON key of a service account in the `f3-qsource` project with the
**Firebase Hosting Admin** role (and **API Keys Viewer** / **Service Account
User**, which the Firebase CLI's `init hosting:github` sets up for you).

### One-time setup

1. Create the Firebase project `f3-qsource` (free Spark plan is enough).
2. Easiest way to create the service account and secret: on a computer with
   the Firebase CLI, run `firebase init hosting:github` in this repo and point
   it at `F3-Nation/qsource`. Rename the secret it creates to
   `FIREBASE_SERVICE_ACCOUNT_F3_QSOURCE`, or change the workflows to match.
3. Custom domain: see below.

## Custom domains

Domains are managed in Firebase console → Hosting → `f3-qsource` site. DNS is
in Cloudflare, with every Firebase record set to **DNS only** (grey cloud):
Firebase cannot issue its certificate through Cloudflare's proxy.

**Now:** `qsource.f3nation.com` serves the site, and `BASE_URL` in
`scripts/build.py` points to it.

**Later, moving to `f3qsource.com`:**

1. In Firebase, *Add custom domain* → `f3qsource.com`. Add its DNS records in
   the f3qsource.com Cloudflare zone (grey cloud) and wait until Firebase shows
   it as connected with a certificate. Add `www.f3qsource.com` as a redirect to
   `f3qsource.com`.
2. In Firebase, edit `qsource.f3nation.com` and set it to redirect to
   `f3qsource.com`. Firebase sends a 301 and keeps the path. Leave its DNS
   records in place: Firebase still has to answer on that name to redirect.
3. Change `BASE_URL` in `scripts/build.py` to `https://f3qsource.com`, update
   the URLs in this README and `EDITING.md`, and merge to `main`.
4. In Google Search Console, verify both domains and use *Change of Address*
   from `qsource.f3nation.com` to `f3qsource.com`.
5. Keep the `qsource.f3nation.com` redirect permanently so old links work.
