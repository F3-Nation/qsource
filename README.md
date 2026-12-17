# QSource

Static site for QSource, the F3 Manual of Virtuous Leadership, published at
**https://qsource.f3nation.com** (Firebase Hosting site `f3-qsource.web.app`,
project `f3-qsource`). It will move to **https://f3qsource.com** later; see
[Custom domains](#custom-domains). The content is the QSource section of
f3nation.com, moved here in December 2026 when that site (Genie Rocket) was
discontinued. Plain HTML/CSS, full-text search by
[Pagefind](https://pagefind.app/), deployed with Firebase Hosting.

Based on the original site by SoleKIDsRunning
(<https://github.com/SoleKIDsRunning/f3qsource>).

**Want to fix a typo or change a picture?** See [EDITING.md](EDITING.md).

## Which text can be edited

- **The current version** (`content/qsource/`) is a living text. It can be
  edited, for example to make approved corrections from the editors.
- **The earlier versions** never change. The 2017 Handbook and 2018 Manual
  (`content/*.json`) and the f3nation.com archive (`archive/`) are kept
  exactly as written: misspellings, typos and slips included, as part of the
  author's voice. Do not correct, normalise or "clean up" them.

## Pages

Every page keeps the address it had on f3nation.com, so old links can be
forwarded by swapping the domain (`f3nation.com/queen` → `/queen/`):

| Path | What |
|------|------|
| `/` | Home: the Q Source introduction, an index of every QPoint, the book |
| `/foundations/` | Index of F1–F5 (new; f3nation.com had no such page) |
| `/disruption/` … `/preparedness/` | Foundations F1–F5 |
| `/get-right/`, `/live-right/`, `/lead-right-q3/`, `/leave-right/` | The four quadrants (Q1–Q4) |
| `/drp/`, `/queen/` … `/lizard-building/` | The 46 QPoints |
| `/search/` | Search |
| `/media-kit/` | Every QPoint poster and its Questions/Challenges cards, to download one by one or as ZIPs (built by `scripts/build.py`) |

**Spanish (`/es/`).** The current version is also published in Spanish, at
the same addresses with `/es` in front (`/es/`, `/es/queen/`, `/es/search/` …),
built from `content/qsource-es/`. Every page has an English | Español switch
in the header that goes to the same page in the other language (pages with no
Spanish version, such as the 2017/2018 editions, switch to `/es/`). Search on
a Spanish page searches the Spanish text. The translation is a draft under
review: while `ES_DRAFT = True` in `scripts/build.py`, the Spanish pages carry
a draft note, are marked `noindex` and are left out of the sitemap; set it to
`False` when it is approved, which also adds `hreflang` links between the
languages. See "Fix the Spanish translation" in [EDITING.md](EDITING.md).

`/q-source`, `/q-source-index` and `/lead-right` redirect (see
`firebase.json`).

The earlier editions, the 2017 Handbook and 2018 Manual, are published too,
at `/2017/…` and `/2018/…`, with `/versions/` and `/about-the-author/`. The
home page links to them under "Other versions", and each QPoint links to its
counterparts in the other versions. Their text is in `content/*.json`;
`scripts/build.py` renders it with the page code in `scripts/build_2017_2018.py`.

## Layout

- `content/qsource/<page>.md`: one file per page. A header (title, subtitle,
  QSource reference, section, original f3nation.com address) and the text in
  Markdown. This is the source of truth for the pages.
- `content/qsource-es/<page>.md`: the Spanish translation of each page, same
  names and shape (checked by `scripts/check_translation.py`); the terms are in
  `content/qsource-es-glossary.md`.
- `assets/qsource/`: the posters and other pictures the pages use.
- `scripts/build.py`: Markdown → HTML, into `public/` (not committed). The
  page template (header, footer, fonts), the section list and the book link
  are at the top of the file.
- `assets/style.css`: the one stylesheet. Brand colours are the variables at
  the top.
- `archive/f3nation-qsource/`: the untouched archive of the f3nation.com pages
  the content came from (see `archive/README.md`); not published.
- `scripts/import_f3nation.py`: made `content/qsource/` from that archive
  (one-time; running it again overwrites edits).
- `tools/qsource-archive/`: the tool that made the archive.

## Building locally

```
python3 scripts/build.py                  # writes the site into public/
npx pagefind@1.4.0 --site public          # build the search index (needs Node)
python3 -m http.server 8000 -d public     # then open http://localhost:8000
```

The deploy workflows run the same steps, so the live site always matches
`content/` and `scripts/`.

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
