#!/usr/bin/env python3
"""Generate the static QSource site from content/qsource/*.md.

    python3 scripts/build.py          # writes the site into public/

One page per QSource page, at the same address it had on f3nation.com
(/queen/, /get-right/ ...), plus the home page, a Foundations page and
search. The text comes from the Markdown files as written: see EDITING.md.

The earlier 2017 Handbook and 2018 Manual are published too, at /2017/...
and /2018/..., from content/*.json via scripts/build_2017_2018.py; the home
page links to them under "Other versions".
"""
import html
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content", "qsource")
OUT = os.path.join(ROOT, "public")
SITE_NAME = "QSource"
# Canonical URL for pages, sitemap and robots.txt. Switch to
# https://f3qsource.com when that domain goes live (see README, "Custom domains").
BASE_URL = "https://qsource.f3nation.com"

# The printed book: cover image and where to buy it (home page and footer).
BOOK_URL = "https://www.amazon.com/dp/1698352611"
BOOK_COVER = "/assets/qsource/6633bddddbf066d3f638085b-81d45ba9e7.webp"
# The Kindle edition. While this is empty the home page shows a "coming soon"
# placeholder; put the Amazon Kindle link here when it is ready.
KINDLE_URL = ""

# The five parts of QSource, in reading order. `prefix` matches the start of
# a page's reference number (F1, Q1.3 ...). `slug` is the section's page.
SECTIONS = [
    dict(name="Foundations", prefix="F", slug="foundations", blurb="The five Foundations of QSource."),
    dict(name="Get Right", prefix="Q1", slug="get-right", blurb="The first quadrant: the pursuit of proper personal alignment."),
    dict(name="Live Right", prefix="Q2", slug="live-right", blurb="The second quadrant."),
    dict(name="Lead Right", prefix="Q3", slug="lead-right-q3", blurb="The third quadrant."),
    dict(name="Leave Right", prefix="Q4", slug="leave-right", blurb="The fourth quadrant."),
]


# ---------------------------------------------------------------- languages
# The current version is also published in Spanish, at /es/... (the same
# address with /es in front). Its text is in content/qsource-es/, one file per
# English page; see content/qsource-es-glossary.md. The earlier versions, the
# media kit and the version notes are in English only.
CONTENT_ES = os.path.join(ROOT, "content", "qsource-es")
# While the Spanish text is a draft under review, its pages say so, ask search
# engines not to list them, and stay out of the sitemap. Set to False once the
# reviewers have approved it.
ES_DRAFT = True

SECTION_NAMES_ES = {"Foundations": "Fundamentos"}  # the quadrant names stay in English
SECTION_BLURBS_ES = {
    "Foundations": "Los cinco Fundamentos de QSource.",
    "Get Right": "El primer cuadrante: la búsqueda de la correcta alineación personal.",
    "Live Right": "El segundo cuadrante.",
    "Lead Right": "El tercer cuadrante.",
    "Leave Right": "El cuarto cuadrante.",
}

# Words of the page shell and index pages, by language.
STRINGS = {
    "en": dict(
        tagline="The F3 Manual of Virtuous Leadership", about="About", search="Search", search_qsource="Search QSource",
        previous="Previous", next="Next", in_section="In {}", earlier="Earlier versions", foundations="Foundations",
        footer=('QSource is the leadership manual of <a href="https://f3nation.com/">F3 Nation</a>, by David &ldquo;Dredd&rdquo; Redding. '
                'The current version is based on the text published on f3nation.com. <a href="{book}">Buy the book</a>.'),
        media_kit="Media kit", media="Media", media_library="Media Library", pager_label="Previous and next QPoint",
        listen="Listen on SoundCloud", podcast_for="Podcast for {}", new_tab="(opens in a new tab)",
        back="Back to F3Nation.com", switch_label="Español", switch_lang="es",
        switch_title="Leer en español", lang_nav="Language",
    ),
    "es": dict(
        tagline="El Manual F3 de Liderazgo Virtuoso", about="Acerca de", search="Buscar", search_qsource="Buscar en QSource",
        previous="Anterior", next="Siguiente", in_section="En {}", earlier="Versiones anteriores (en inglés)", foundations="Fundamentos",
        footer=('QSource es el manual de liderazgo de <a href="https://f3nation.com/">F3 Nation</a>, por David &ldquo;Dredd&rdquo; Redding. '
                'Esta es una traducción al español de la versión actual, publicada en inglés en f3nation.com. '
                '<a href="{book}">Compra el libro</a> (en inglés).'),
        media_kit="Material gráfico (en inglés)", media="Multimedia", media_library="Biblioteca multimedia (en inglés)",
        pager_label="QPoint anterior y siguiente",
        listen="Escuchar en SoundCloud", podcast_for="Podcast de {}", new_tab="(se abre en una pestaña nueva)",
        back="Volver a F3Nation.com", switch_label="English", switch_lang="en",
        switch_title="Read in English", lang_nav="Idioma",
    ),
}

LANG = "en"        # the language being built; main() builds English, then Spanish
PREFIX = ""        # "" in English, "/es" in Spanish
TWINS = set()      # English paths that have a Spanish page (filled in by main())


def T(key):
    return STRINGS[LANG][key]


def sec_name(sec):
    return SECTION_NAMES_ES.get(sec["name"], sec["name"]) if LANG == "es" else sec["name"]


def sec_blurb(sec):
    return SECTION_BLURBS_ES[sec["name"]] if LANG == "es" else sec["blurb"]


def esc(s):
    return html.escape(s, quote=True)


# ---------------------------------------------------------------- content

def read_page(path):
    text = open(path, encoding="utf-8").read()
    _, fm, body = text.split("---\n", 2)
    meta = {}
    for line in fm.strip().splitlines():
        k, v = line.split(":", 1)
        v = v.strip()
        meta[k.strip()] = json.loads(v) if v.startswith('"') else v
    meta["slug"] = os.path.splitext(os.path.basename(path))[0]
    meta["body"] = body
    meta["name"] = re.sub(r"\s*\([^)]*\)\s*$", "", meta["title"]).strip()  # "QUEEN (Q1.3)" -> "QUEEN"
    return meta


def ref_key(ref):
    """F1 < F5 < Q1 < Q1.1 < Q1.12 < Q2 ..."""
    m = re.match(r"([FQ])(\d+)(?:\.(\d+))?", ref or "")
    if not m:
        return (9, 0, 0)
    letter, a, b = m.groups()
    return (0, int(a), 0) if letter == "F" else (int(a), 0 if b is None else 1, int(b or 0))


def section_of(page):
    for s in SECTIONS:
        if page["ref"] and re.match(rf"{s['prefix']}(\b|\.|\d)", page["ref"]) and (s["prefix"] != "Q1" or not page["ref"].startswith("Q1") or True):
            if s["prefix"] == "F" and page["ref"].startswith("F"):
                return s
            if s["prefix"] != "F" and (page["ref"] == s["prefix"] or page["ref"].startswith(s["prefix"] + ".")):
                return s
    return None


# ---------------------------------------------------------------- Markdown
# The page files use a small part of Markdown: headings, paragraphs, lists,
# **bold**, *italic*, links and images. This renders exactly that.

ESCAPED = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|>~])")


def inline(text):
    keep = []

    def hold(s):
        keep.append(s)
        return f"\x00{len(keep) - 1}\x00"
    text = ESCAPED.sub(lambda m: hold(esc(m.group(1))), text)
    text = esc(text)

    def img(alt, src):
        if not alt:
            alt = esc(POSTER_ALT.get(image_id(html.unescape(src)), IMAGE_ALT))
        return f'<img src="{src}" alt="{alt}" loading="lazy">'
    text = re.sub(r"\[!\[([^\]]*)\]\(([^)\s]+)\)\]\(([^)\s]+)\)",
                  lambda m: hold(f'<a class="img-link" href="{m.group(3)}">{img(m.group(1), m.group(2))}</a>'), text)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: hold(img(m.group(1), m.group(2))), text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?: &quot;[^&]*&quot;)?\)",
                  lambda m: hold(f'<a href="{m.group(2)}">{m.group(1)}</a>'), text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*(?![\s*])(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", text)
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], text)
    return text


# Pictures in the page files have no alt text of their own. Each QPoint's
# poster gets "QUEEN (Q1.3) poster" wherever it appears; any other picture gets
# IMAGE_ALT, set to the page being rendered. Both are filled in by main().
POSTER_ALT = {}
IMAGE_ALT = ""


def plain(md):
    """Markdown -> plain text, for descriptions."""
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = ESCAPED.sub(r"\1", t).replace("**", "").replace("*", "")
    return re.sub(r"\s+", " ", t).strip()


def describe(bl, limit=155):
    """The opening of a page's text, cut at a word, for its meta description."""
    text = ""
    for b in bl:
        chunk = plain(b[1]) if b[0] == "p" else " ".join(plain(i) for i in b[1]) if b[0] in ("ul", "ol") else ""
        if chunk:
            text = f"{text} {chunk}".strip()
        if len(text) > limit:
            break
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:–—-")
    return cut + "…"


LIST_ITEM = re.compile(r"^(-|\*|\d+\.)\s+(.*)$")


def blocks(md):
    """Markdown -> list of (kind, data): ("h", level, text) / ("p", text) / ("ul"|"ol", [items])."""
    out = []
    para = []

    def flush():
        if para:
            out.append(("p", " ".join(para)))
            para.clear()
    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            flush()
            continue
        h = re.match(r"^(#{1,6})\s+(.*)$", line)
        li = LIST_ITEM.match(line.strip())
        if h:
            flush()
            out.append(("h", len(h.group(1)), h.group(2).strip()))
        elif li and not para:
            kind = "ol" if li.group(1)[0].isdigit() else "ul"
            if out and out[-1][0] == kind:
                out[-1][1].append(li.group(2))
            else:
                out.append((kind, [li.group(2)]))
        else:
            para.append(line.strip())
    flush()
    # Drop headings with nothing under them (e.g. an empty "Additional Resources").
    keep = []
    for i, b in enumerate(out):
        if b[0] == "h":
            nxt = out[i + 1] if i + 1 < len(out) else None
            if nxt is None or (nxt[0] == "h" and nxt[1] <= b[1]):
                continue
        keep.append(b)
    return keep


HEADING_TAG = {1: "h2", 2: "h2", 3: "h2", 4: "h3", 5: "h4", 6: "h5"}


def render(bl):
    html_out = []
    for b in bl:
        if b[0] == "h":
            tag = HEADING_TAG[b[1]]
            html_out.append(f"<{tag}>{inline(b[2])}</{tag}>")
        elif b[0] == "p":
            t = b[1]
            cls = ""
            only_img = re.fullmatch(r"(\[?!\[[^\]]*\]\([^)]+\)(\]\([^)]+\))?\s*)+", t)
            if only_img:
                cls = ' class="figure"'
            html_out.append(f"<p{cls}>{inline(t)}</p>")
        else:
            items = "".join(f"<li>{inline(i)}</li>" for i in b[1])
            html_out.append(f"<{b[0]}>{items}</{b[0]}>")
    return "\n".join(html_out)


def split_study(md):
    """Split a page into the main text and its "Additional Study Materials"
    column (poster, Socratic, Spur, podcasts, resources)."""
    bl = blocks(md)
    at = next((i for i, b in enumerate(bl) if b[0] == "h" and re.fullmatch(r"additional study materials|materiales de estudio adicionales", b[2], re.I)), None)
    if at is None:
        return bl, []
    # The QPoint's poster image sits just before that heading on some pages.
    if at > 0 and bl[at - 1][0] == "p" and re.fullmatch(r"!\[[^\]]*\]\([^)]+\)", bl[at - 1][1]):
        at -= 1
    return bl[:at], bl[at:]


# ---------------------------------------------------------------- podcasts
# SoundCloud players for the current version's QPoints. Which episode goes on
# which page is in content/qsource/podcasts.json. Each player sits right after
# the link to its episode under "Podcasts", so the page's own links and year
# headings stay as they are.

PODCASTS_FILE = os.path.join(CONTENT, "podcasts.json")
SOUNDCLOUD_PLAYER = ("https://w.soundcloud.com/player/?url=https%3A%2F%2Fapi.soundcloud.com%2Ftracks%2F{track_id}"
                     "&auto_play=false&show_comments=false&show_artwork=false&show_user=false")


def load_podcasts(page_slugs):
    """podcasts.json -> {page slug: [episode, ...]}, checked so a typo stops the build."""
    data = json.load(open(PODCASTS_FILE, encoding="utf-8"))["pages"]
    seen = set()
    for slug, entry in data.items():
        if slug not in page_slugs:
            raise SystemExit(f"podcasts.json: no page content/qsource/{slug}.md")
        for ep in entry["episodes"]:
            if not re.fullmatch(r"\d+", ep["track_id"]) or ep["track_id"] in seen:
                raise SystemExit(f"podcasts.json: {slug}: bad or repeated track_id {ep['track_id']!r}")
            seen.add(ep["track_id"])
    return {slug: entry["episodes"] for slug, entry in data.items()}


def podcast_player(ep, page_title):
    """One compact SoundCloud player (loads when scrolled near, never autoplays)
    with a plain link to the episode in case the player can't load."""
    year = f' ({ep["year"]})' if ep.get("year") else ""
    label = f'{T("podcast_for").format(page_title)}: {ep["title"]}{year}'
    src = SOUNDCLOUD_PLAYER.format(track_id=ep["track_id"])
    return (f'<figure class="podcast" data-pagefind-ignore>'
            f'<iframe src="{esc(src)}" title="{esc(label)}" loading="lazy" width="100%" height="166" '
            f'scrolling="no" frameborder="no"></iframe>'
            f'<figcaption><a href="{esc(ep["url"])}" target="_blank" rel="noopener">{T("listen")}'
            f'<span class="visually-hidden"> {T("new_tab")}</span> <span aria-hidden="true">&#8599;</span></a></figcaption>'
            f'</figure>')


def render_study(bl, episodes, page):
    """The study column, with each episode's player after the link to it."""
    out, placed = [], set()
    for b in bl:
        out.append(render([b]))
        if b[0] == "p":
            for ep in episodes:
                if ep["track_id"] not in placed and f'({ep["url"]})' in b[1]:
                    out.append(podcast_player(ep, page["title"]))
                    placed.add(ep["track_id"])
    missing = [ep["url"] for ep in episodes if ep["track_id"] not in placed]
    if missing:
        raise SystemExit(f'{page["slug"]}.md: podcasts.json has episodes not linked on the page: {", ".join(missing)}')
    return "\n".join(out)


def first_image(bl):
    for b in bl:
        if b[0] == "p":
            m = re.search(r"!\[[^\]]*\]\(([^)\s]+)\)", b[1])
            if m:
                return m.group(1)
    return None


def image_id(src):
    """media file "668bfb55...-c9a9a5f761.webp" -> "668bfb55..." (same picture, other copy)."""
    return re.sub(r"-[0-9a-f]{10}$", "", os.path.splitext(os.path.basename(src or ""))[0])


# ---------------------------------------------------------------- page shell

# Changes whenever style.css changes, so browsers never pair new pages with an
# old cached stylesheet (/assets is cached for an hour, see firebase.json).
import hashlib
CSS_VERSION = hashlib.sha1(open(os.path.join(ROOT, "assets", "style.css"), "rb").read()).hexdigest()[:10]
JS_VERSION = hashlib.sha1(open(os.path.join(ROOT, "assets", "lightbox.js"), "rb").read()).hexdigest()[:10]
MEDIA_JS_VERSION = hashlib.sha1(open(os.path.join(ROOT, "assets", "media.js"), "rb").read()).hexdigest()[:10]


def counterpart(path):
    """The same page in the other language, or None if it has none."""
    if LANG == "es":
        return path[len("/es"):] if path.startswith("/es/") else None
    return "/es" + path if path in TWINS else None


def page(title, body, desc, path, crumbs="", head_extra=""):
    title = re.sub(r" — QSource$", " | F3 QSource", title)
    url = BASE_URL + path
    P = PREFIX
    nav = f'<a href="{P}/about/">{T("about")}</a>' + "".join(f'<a href="{P}/{s["slug"]}/">{esc(sec_name(s))}</a>' for s in SECTIONS) + f'<a href="/media/">{T("media")}</a>'
    # The language switch goes to the same page in the other language, or to
    # its home page when this page has no translation (the earlier versions).
    other = counterpart(path)
    switch_href = other or ("/" if LANG == "es" else "/es/")
    switch = (f'<a class="lang-switch" href="{switch_href}" hreflang="{T("switch_lang")}" lang="{T("switch_lang")}" '
              f'title="{T("switch_title")}"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/>'
              f'<path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z" fill="none" stroke="currentColor" stroke-width="2"/></svg>{T("switch_label")}</a>')
    alternates = ""
    if other and not ES_DRAFT:
        en_path, es_path = (path, other) if LANG == "en" else (other, path)
        alternates = (f'<link rel="alternate" hreflang="en" href="{BASE_URL}{en_path}">\n'
                      f'<link rel="alternate" hreflang="es" href="{BASE_URL}{es_path}">\n'
                      f'<link rel="alternate" hreflang="x-default" href="{BASE_URL}{en_path}">\n')
    robots = '<meta name="robots" content="noindex">\n' if LANG == "es" and ES_DRAFT else ""
    draft = ('<div class="draft-note"><div class="wrap">Borrador de traducción: este texto está en revisión. '
             f'<a href="{other or "/"}" lang="en">Read the original in English</a>.</div></div>\n') if LANG == "es" and ES_DRAFT else ""
    return f"""<!DOCTYPE html>
<html lang="{LANG}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE_URL}/assets/img/og.png">
{alternates}{robots}
<meta name="theme-color" content="#000000">
<link rel="icon" href="/assets/img/f3-logo.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,400;0,600;0,700;1,400&family=Inter:wght@400;500;600;700&family=Oswald:wght@500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css?v={CSS_VERSION}">
{head_extra}</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{P}/"><img src="/assets/img/f3-logo-white.svg" width="44" height="44" alt=""><span class="brand-text"><b>QSource</b><span>{T("tagline")}</span></span></a>
    <nav class="top-nav" aria-label="Main">
      {nav}
      <a class="search-link" href="{P}/search/" aria-label="{T("search")}"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg><span>{T("search")}</span></a>
      {switch}
      <a class="f3-link" href="https://f3nation.com/">F3 Nation <span aria-hidden="true">&#8599;</span></a>
    </nav>
  </div>
</header>
{draft}{crumbs}
<main>
{body}
</main>
<footer class="site-footer">
  <div class="wrap">
    <a class="footer-logo" href="https://f3nation.com/"><img src="/assets/img/f3-logo.svg" width="40" height="40" alt="F3 Nation"></a>
    <p>{T("footer").format(book=BOOK_URL)}</p>
    <a class="footer-kit" href="/media/">{T("media_library")}</a>
    <a class="footer-kit" href="/media-kit/">{T("media_kit")}</a>
    <a class="button f3-back" href="https://f3nation.com/">{T("back")}</a>
  </div>
</footer>
<script src="/assets/lightbox.js?v={JS_VERSION}" defer></script>
</body>
</html>
"""


def crumbs_html(items):
    parts = [f'<a href="{esc(h)}">{esc(t)}</a>' if h else f"<span>{esc(t)}</span>" for t, h in items]
    return '<nav class="crumbs wrap">' + " &rsaquo; ".join(parts) + "</nav>"


def tile(p, poster):
    img = f'<img src="{esc(poster)}" alt="" loading="lazy" width="988" height="1394">' if poster else '<span class="no-img"></span>'
    return (f'<li><a class="tile" href="{PREFIX}/{p["slug"]}/">{img}'
            f'<span class="ref">{esc(p["ref"])}</span><span class="t">{esc(p["name"])}</span></a></li>')


def tiles(pages, posters):
    return '<ul class="tiles">' + "".join(tile(p, posters.get(p["slug"])) for p in pages) + "</ul>"


# ---------------------------------------------------------------- pages

def qpoint_page(p, sec, order, posters, children, earlier=(), episodes=(), media_link=""):
    global IMAGE_ALT
    IMAGE_ALT = f'Ilustración de {p["title"]}' if LANG == "es" else f'Illustration for {p["title"]}'
    main_bl, study_bl = split_study(p["body"])
    i = order.index(p)
    prev_p = order[i - 1] if i > 0 else None
    next_p = order[i + 1] if i + 1 < len(order) else None
    is_section = p["ref"] == sec["prefix"]
    pager = (
        (f'<a class="prev" href="{PREFIX}/{prev_p["slug"]}/"><small>{T("previous")}</small>{esc(prev_p["ref"])} {esc(prev_p["name"])}</a>' if prev_p else "<span></span>")
        + (f'<a class="next" href="{PREFIX}/{next_p["slug"]}/"><small>{T("next")}</small>{esc(next_p["ref"])} {esc(next_p["name"])}</a>' if next_p else "<span></span>"))
    study = f'<aside class="study" data-pagefind-body>{render_study(study_bl, episodes, p)}{media_link}</aside>' if study_bl else ""
    in_section = ""
    if is_section and children:
        in_section = f'<section class="in-section"><h2>{esc(T("in_section").format(sec_name(sec)))}</h2>{tiles(children, posters)}</section>'
    earlier_html = ""
    if earlier:
        links = "".join(f'<a href="{esc(h)}">{esc(ed)}: {esc(code)}</a>' for ed, h, code in earlier)
        earlier_html = f'<p class="other-versions"><b>{T("earlier")}</b>{links}</p>'
    body = f"""<div class="wrap qp">
<nav class="pager pager-top" aria-label="{T("pager_label")}">{pager}</nav>
<header class="qp-head">
<p class="code">{esc(p["ref"])}</p>
<h1 data-pagefind-meta="title:{esc(p["ref"])} {esc(p["name"])}">{esc(p["name"])}</h1>
{f'<p class="subtitle">{esc(p["subtitle"])}</p>' if p["subtitle"] else ""}
{earlier_html}
</header>
<div class="qp-grid">
<article class="essay" data-pagefind-body data-pagefind-filter="Section:{esc(sec_name(sec))}">
{render(main_bl)}
</article>
{study}
</div>
{in_section}
<nav class="pager" aria-label="Previous and next QPoint">{pager}</nav>
</div>"""
    desc = describe(main_bl) or p["subtitle"] or f'{p["name"]}, {sec_name(sec)}, QSource.'
    path = f'{PREFIX}/{p["slug"]}/'
    crumbs = [("QSource", f"{PREFIX}/")] + ([] if is_section else [(sec_name(sec), f'{PREFIX}/{sec["slug"]}/')]) + [(f'{p["ref"]} {p["name"]}', None)]
    title = f'{p["title"]}: {p["subtitle"]}' if p["subtitle"] else p["title"]
    IMAGE_ALT = ""
    return path, page(f'{title} | F3 QSource', body, desc, path, crumbs_html(crumbs))


def foundations_page(sec, pages, posters):
    body = f"""<div class="wrap qp">
<header class="qp-head"><p class="code">F</p><h1>{T("foundations")}</h1></header>
{tiles(pages, posters)}
</div>"""
    path = f"{PREFIX}/foundations/"
    return path, page(f'{T("foundations")} — QSource', body, sec_blurb(sec), path,
                      crumbs_html([("QSource", f"{PREFIX}/"), (T("foundations"), None)]))


def home_page(intro, by_section, posters, section_pages, versions_html=""):
    poster_ids = {image_id(v) for v in posters.values()}
    # The f3nation.com Q Source page ends with every QPoint's poster; the
    # index below shows those, linked, so they are left out of the intro.
    intro_bl = []
    for b in blocks(intro["body"]):
        if b[0] == "p":
            imgs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", b[1])
            if imgs and all(image_id(s) in poster_ids for s in imgs) and re.fullmatch(r"(!\[[^\]]*\]\([^)]+\)\s*)+", b[1]):
                continue
        intro_bl.append(b)
    groups = []
    for sec in SECTIONS:
        pages = by_section[sec["name"]]
        lead = section_pages.get(sec["name"])
        link = f'{PREFIX}/{sec["slug"]}/'
        groups.append(f'<section class="home-group"><h2><a href="{link}">{esc(sec_name(sec))}</a>'
                      f'{f" <span>{esc(lead["subtitle"])}</span>" if lead and lead["subtitle"] else ""}</h2>'
                      f'{tiles(pages, posters)}</section>')
    es = LANG == "es"
    book_alt = ("Portada de QSource: The F3 Manual of Virtuous Leadership, de David &ldquo;Dredd&rdquo; Redding" if es else
                "Cover of QSource: The F3 Manual of Virtuous Leadership, by David &ldquo;Dredd&rdquo; Redding")
    book_lead = ("Todos los QPoints, de Foundations a Leave Right, en papel. El libro está en inglés." if es else
                 "Every QPoint from Foundations to Leave Right, in print.")
    buy = "Cómpralo en Amazon" if es else "Click here to buy on Amazon"
    kindle = "Consíguelo en Kindle" if es else "Get it on Kindle"
    kindle_soon = "Edición Kindle próximamente" if es else "Kindle edition coming soon"
    body = f"""<header class="hero hero-video">
<video class="hero-bg" autoplay muted loop playsinline preload="metadata" poster="/assets/video/hero-poster.jpg" aria-hidden="true">
<source src="/assets/video/hero.webm" type="video/webm">
<source src="/assets/video/hero.mp4" type="video/mp4">
</video>
<div class="wrap hero-grid">
<img class="hero-logo" src="/assets/img/f3-logo-white.svg" width="160" height="160" alt="F3 Nation logo">
<div>
<p class="eyebrow">F3 Nation</p>
<h1>QSource</h1>
<p class="sub">{esc(intro["subtitle"])}</p>
<form class="hero-search" action="{PREFIX}/search/" method="get" role="search">
<label class="visually-hidden" for="q">{T("search_qsource")}</label>
<input id="q" name="q" type="search" placeholder="{T("search_qsource")}" autocomplete="off">
<button type="submit">{T("search")}</button>
</form>
</div>
</div></header>
<div class="wrap">
<aside class="book">
<a href="{BOOK_URL}"><img src="{BOOK_COVER}" alt="{book_alt}" width="691" height="1033"></a>
<div><p class="eyebrow">{"El libro" if es else "The book"}</p><h2>QSource: The F3 Manual of Virtuous Leadership</h2>
<p>{book_lead}</p>
<div class="book-buttons"><a class="button" href="{BOOK_URL}">{buy}</a>
{f'<a class="button button-alt" href="{KINDLE_URL}">{kindle}</a>' if KINDLE_URL else f'<span class="button button-soon" aria-disabled="true">{kindle_soon}</span>'}</div></div>
</aside>
{"".join(groups)}
{versions_html}
</div>"""
    if es:
        home = ("/es/", page("QSource — El Manual F3 de Liderazgo Virtuoso", body,
                             "QSource, el Manual F3 de Liderazgo Virtuoso, en español: Fundamentos, Get Right, Live Right, Lead Right y Leave Right.", "/es/"))
    else:
        home = ("/", page("QSource — The F3 Manual of Virtuous Leadership", body,
                          "QSource, the F3 Manual of Virtuous Leadership: Foundations, Get Right, Live Right, Lead Right and Leave Right.", "/"))
    return home, about_page(intro, intro_bl)


def about_page(intro, intro_bl):
    """The introduction from the f3nation.com Q Source page, linked from the menu."""
    global IMAGE_ALT
    es = LANG == "es"
    IMAGE_ALT = "Imagen de QSource" if es else "Picture from QSource"
    heading = "Acerca de QSource" if es else "About QSource"
    more = ('<a href="/versions/">Otras versiones de QSource (en inglés) &rarr;</a> &nbsp;·&nbsp; <a href="/about-the-author/">Acerca del autor (en inglés) &rarr;</a>' if es else
            '<a href="/versions/">Other versions of QSource &rarr;</a> &nbsp;·&nbsp; <a href="/about-the-author/">About the author &rarr;</a>')
    body = f"""<div class="wrap qp">
<header class="qp-head"><p class="code">QSource</p><h1>{heading}</h1>
{f'<p class="subtitle">{esc(intro["subtitle"])}</p>' if intro["subtitle"] else ""}</header>
<article class="essay intro" data-pagefind-body>
<span data-pagefind-meta="title:{heading}"></span>
{render(intro_bl)}
</article>
<p class="more about-more">{more}</p>
</div>"""
    IMAGE_ALT = ""
    path = f"{PREFIX}/about/"
    return path, page(f"{heading} — QSource", body, describe(intro_bl) or "What QSource is and how to use it.", path,
                      crumbs_html([("QSource", f"{PREFIX}/"), (T("about"), None)]))


def search_page():
    head = ('<link rel="stylesheet" href="/pagefind/pagefind-ui.css">\n'
            '<script src="/pagefind/pagefind-ui.js"></script>\n')
    es = LANG == "es"
    lede = ("Busca en el texto de todas las páginas de QSource en español, incluidas las preguntas Socratic y los Spurs." if es else
            "Search the text of every QSource page, including the Socratic questions and Spurs.")
    noscript = ('La búsqueda necesita JavaScript. Puedes navegar desde la <a href="/es/">página de inicio</a>.' if es else
                'Search needs JavaScript. You can browse from the <a href="/">home page</a> instead.')
    unavailable = ("El índice de búsqueda se crea al publicar el sitio, así que no está disponible en esta copia." if es else
                   "The search index is built when the site is deployed, so it isn&rsquo;t available in this copy.")
    body = f"""<div class="wrap narrow search-page">
<h1>{T("search_qsource")}</h1>
<p class="lede">{lede}</p>
<div id="search"></div>
<noscript><p>{noscript}</p></noscript>
</div>""" + """

<script>
window.addEventListener("DOMContentLoaded", function () {
  if (!window.PagefindUI) {
    document.getElementById("search").innerHTML = "<p>UNAVAILABLE</p>";
    return;
  }
  var ui = new PagefindUI({ element: "#search", showSubResults: true, resetStyles: false,
                            translations: { placeholder: "PLACEHOLDER" } });
  var q = new URLSearchParams(location.search).get("q");
  if (q) ui.triggerSearch(q);
  var input = document.querySelector("#search input");
  if (input) input.focus();
});
</script>""".replace("UNAVAILABLE", unavailable).replace("PLACEHOLDER", T("search_qsource"))
    path = f"{PREFIX}/search/"
    return path, page(f'{T("search")} — QSource', body,
                      "Busca en el texto completo de QSource en español." if es else "Search the full text of QSource.", path,
                      crumbs_html([("QSource", f"{PREFIX}/"), (T("search"), None)]), head)


def load_old():
    """The earlier editions' builder (scripts/build_2017_2018.py), using this site's page shell."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("old", os.path.join(ROOT, "scripts", "build_2017_2018.py"))
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    old.page = page
    old.BASE_URL = BASE_URL
    return old


def old_edition_pages(old, eds, by_name):
    """Every page of the 2017 Handbook and 2018 Manual at /2017/... and /2018/...,
    each linking to the matching page of the current version."""
    out = [toc for e in eds for toc in [old.toc_page(e)]]
    for e in eds:
        if e.get("lexicon_rows"):
            out.append(old.lexicon_page(e, eds))
        for i, s in enumerate(e["sections"]):
            path, text = old.section_page(e, i, eds)
            cur = by_name.get(squash(s["key"]))
            if cur:
                link = (f'<p class="current-link">Read this in the current version: '
                        f'<a href="/{cur["slug"]}/">{esc(cur["ref"])} {esc(cur["name"])}</a></p>')
                i_badge = text.index('<div class="edition-badge">')
                i_end = text.index("</div>", i_badge) + len("</div>")
                text = text[:i_end] + link + text[i_end:]
            # Label search results with the version they come from.
            text = re.sub(r'data-pagefind-meta="title:([^"]*)"',
                          lambda m: f'data-pagefind-meta="title:{m.group(1)} ({esc(e["short"])})"', text, count=1)
            out.append((path, text))
    out.append(old.author_page(eds))
    return out


def load_media():
    """The Media Library's builder (scripts/build_media.py)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("media", os.path.join(ROOT, "scripts", "build_media.py"))
    media = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(media)
    return media


def earlier_versions(eds):
    """squashed QPoint name -> [(edition short name, path)] in the earlier editions."""
    found = {}
    for e in eds:
        for s in e["sections"]:
            found.setdefault(squash(s["key"]), []).append((e["short"], f'/{e["id"]}/{s["slug"]}/', s["code"]))
    return found


def versions_section(eds):
    cards = [f'<a class="ed-card" href="/"><span class="tag">Current</span>'
             f'<b>QSource: The F3 Manual of Virtuous Leadership</b>'
             f'<span>The current version, based on f3nation.com and open to future edits, with all five parts: Foundations, Get Right, Live Right, Lead Right and Leave Right.</span>'
             f'<span class="count">You are here</span></a>']
    for e in sorted(eds, key=lambda e: e["id"], reverse=True):
        cards.append(f'<a class="ed-card" href="/{e["id"]}/"><span class="tag">{esc(e["short"])}</span>'
                     f'<b>{esc(e["title"])}</b><span>{esc(e["note"])}</span>'
                     f'<span class="count">{len(e["sections"])} sections &rarr;</span></a>')
    return f"""<section class="home-group versions-home" id="versions"><h2>Other versions</h2>
<p class="lede">QSource has been published more than once. The earlier versions are here too, each reproduced exactly as written.</p>
<div class="ed-grid">{"".join(cards)}</div>
<p class="more"><a href="/versions/">How the versions differ &rarr;</a> &nbsp;·&nbsp; <a href="/about-the-author/">About the author &rarr;</a></p>
</section>"""


def versions_page(eds, count):
    rows = [f'<tr><th scope="row"><a href="/">Current</a></th><td><i>QSource: The F3 Manual of Virtuous Leadership</i></td><td>{count}</td>'
            f'<td>The version published on f3nation.com, with the editors&rsquo; corrections. Covers all four quadrants.</td></tr>']
    for e in sorted(eds, key=lambda e: e["id"], reverse=True):
        rows.append(f'<tr><th scope="row"><a href="/{e["id"]}/">{esc(e["short"])}</a></th><td><i>{esc(e["title"])}</i></td><td>{len(e["sections"])}</td><td>{esc(e["note"])}</td></tr>')
    body = f"""<div class="wrap narrow"><h1>About these versions</h1>
<p>QSource has been published in several versions. Every page on this site says which version its text comes from.</p>
<div class="table-wrap"><table class="versions"><thead><tr><th>Version</th><th>Title</th><th>Pages</th><th>Notes</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<h2>How the versions differ</h2>
<p>The <b>2017 Handbook</b> came first (the PDF was saved in January 2017). It opens with a StartEx introduction (QSource, Groups, Leadership Development Process, Four Quadrants), begins Quadrant 1 with a QPoint on the Q himself, and covers all four quadrants, including <i>Group Leadership</i> and <i>Legacy</i>. Each QPoint has a Statement, Scripture, Socratic questions, a Synthesis and a Spur.</p>
<p>The <b>2018 Manual</b> (May 2018) reworks the opening into a five-part Foundation (Disruption, Language, Group, LDP, Preparedness), renames the first two quadrants <i>Get Right</i> and <i>Live Right</i>, and covers those two quadrants only. It adds red highlighting for new terms and an appendix lexicon.</p>
<p>The <b>current version</b> grew out of the 2018 Manual. It began as the text published on f3nation.com and is kept up to date with approved edits. It covers all four quadrants (Get Right, Live Right, Lead Right and Leave Right) with Socratics, Spurs and podcasts for each QPoint.</p>
<p>The 2017 and 2018 texts are reproduced exactly as written, mistakes included. Where the same QPoint appears in more than one version, its pages link to each other.</p>
</div>"""
    return "/versions/", page("About these versions — QSource", body, "Which versions of QSource are on this site and how they differ.", "/versions/",
                              crumbs_html([("QSource", "/"), ("Versions", None)]))


def squash(name):
    return re.sub(r"[^A-Z0-9]", "", name.upper())


# ---------------------------------------------------------------- media kit
# /media-kit/: every QPoint's poster and its Questions and Challenges cards,
# one at a time or all at once in a ZIP. The cards follow the poster on the
# page, always Questions first, then Challenges.

KIT_KINDS = ["poster", "questions", "challenges"]
KIT_DATE = (2024, 1, 1, 0, 0, 0)  # fixed, so the ZIPs only change when a picture does


def kit_images(p, poster):
    """[(kind, src)] for one QPoint: the poster, then its cards."""
    out, seen = [], set()
    for src in [poster] + re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", p["body"]):
        i = image_id(src)
        if src and i not in seen:
            seen.add(i)
            out.append(src)
    return list(zip(KIT_KINDS, out))


def kit_name(p, kind, src):
    return f'{p["ref"]} {p["name"]} - {kind.capitalize()}{os.path.splitext(src)[1]}'


def write_zip(name, files):
    import zipfile
    path = os.path.join(OUT, "media-kit", name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:  # pictures are compressed already
        for arc, src in files:
            info = zipfile.ZipInfo(arc, KIT_DATE)
            info.external_attr = 0o644 << 16
            z.writestr(info, open(os.path.join(ROOT, src.lstrip("/")), "rb").read())
    return os.path.getsize(path)


def media_kit(qpages, sec_of, posters):
    groups, all_files, poster_files = [], [], []
    for sec in SECTIONS:
        items = []
        for p in qpages:
            if sec_of[p["slug"]] is not sec:
                continue
            imgs = kit_images(p, posters[p["slug"]])
            folder = f'QSource images/{sec["name"]}/'
            for kind, src in imgs:
                all_files.append((folder + kit_name(p, kind, src), src))
                if kind == "poster":
                    poster_files.append(("QSource posters/" + kit_name(p, kind, src), src))
            cards = "".join(
                f'<figure><img src="{esc(src)}" alt="{esc(p["title"])} {kind}" loading="lazy" width="988" height="1394">'
                f'<figcaption><a class="dl" href="{esc(src)}" download="{esc(kit_name(p, kind, src))}">Download {kind}</a></figcaption></figure>'
                for kind, src in imgs)
            items.append(f'<li><h3><a href="/{p["slug"]}/">{esc(p["ref"])} {esc(p["name"])}</a></h3><div class="kit-imgs">{cards}</div></li>')
        groups.append(f'<section><h2>{esc(sec["name"])}</h2><ul class="kit-list">{"".join(items)}</ul></section>')

    def mb(n):
        return f"{n / 1e6:.1f} MB"
    all_size = write_zip("qsource-images.zip", all_files)
    poster_size = write_zip("qsource-posters.zip", poster_files)
    body = f"""<div class="wrap kit">
<header class="qp-head"><p class="code">QSource</p><h1>Media kit</h1>
<p class="subtitle">Every QPoint poster, with the Questions and Challenges cards, free to download and share.</p></header>
<div class="kit-all">
<a class="button" href="/media-kit/qsource-images.zip" download>Download everything</a>
<span>{len(all_files)} images, ZIP, {mb(all_size)}</span>
<a class="button" href="/media-kit/qsource-posters.zip" download>Download the posters</a>
<span>{len(poster_files)} posters, ZIP, {mb(poster_size)}</span>
</div>
<p class="kit-note">Click a picture to see it full size, or use its Download link to save that one. Each picture is 988 &times; 1394 pixels.</p>
{"".join(groups)}
</div>"""
    path = "/media-kit/"
    return path, page("Media kit — QSource", body,
                      "Download every QSource poster, with the Questions and Challenges cards, one at a time or all at once.",
                      path, crumbs_html([("QSource", "/"), ("Media kit", None)]))


def write(path, text):
    out = os.path.join(OUT, path.strip("/"), "index.html") if path != "/" else os.path.join(OUT, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)


def load_content(folder):
    """One language's pages: (intro, QPoints in order, by section name, section of each slug, section pages, posters)."""
    all_pages = [read_page(os.path.join(folder, f)) for f in sorted(os.listdir(folder)) if f.endswith(".md")]
    intro = next(p for p in all_pages if p["slug"] == "q-source")
    qpages = sorted((p for p in all_pages if p is not intro), key=lambda p: ref_key(p["ref"]))
    by_section = {s["name"]: [] for s in SECTIONS}
    sec_of = {}
    for p in qpages:
        s = section_of(p)
        if not s:
            raise SystemExit(f'{p["slug"]}.md: reference "{p["ref"]}" does not belong to any section')
        sec_of[p["slug"]] = s
        by_section[s["name"]].append(p)
    section_pages = {s["name"]: next((p for p in by_section[s["name"]] if p["ref"] == s["prefix"]), None) for s in SECTIONS}
    posters = {p["slug"]: first_image(split_study(p["body"])[1]) for p in qpages}
    return intro, qpages, by_section, sec_of, section_pages, posters


def index_and_qpoint_pages(intro, qpages, by_section, sec_of, section_pages, posters, earlier, versions_html="",
                           podcasts=None, library=None):
    """The pages that exist in every language: home, about, search, Foundations and each QPoint."""
    home, about = home_page(intro, by_section, posters, section_pages, versions_html)
    pages = [home, about, search_page()]
    for sec in SECTIONS:
        if not section_pages[sec["name"]]:
            pages.append(foundations_page(sec, by_section[sec["name"]], posters))
    for p in qpages:
        sec = sec_of[p["slug"]]
        children = [c for c in by_section[sec["name"]] if c is not p]
        pages.append(qpoint_page(p, sec, qpages, posters, children, earlier.get(squash(p["name"]), []),
                                 (podcasts or {}).get(p["slug"], []),
                                 library.qpoint_link(p["slug"], LANG) if library else ""))
    return pages


def spanish_ready(en_slugs):
    """True if every English page has its Spanish translation."""
    if not os.path.isdir(CONTENT_ES):
        return False
    have = {f[:-3] for f in os.listdir(CONTENT_ES) if f.endswith(".md")}
    missing = sorted(en_slugs - have)
    if missing:
        print(f"Spanish edition skipped: no translation yet for {', '.join(missing)}")
        return False
    extra = sorted(have - en_slugs)
    if extra:
        raise SystemExit(f"content/qsource-es/ has pages with no English original: {', '.join(extra)}")
    return True


def main():
    global LANG, PREFIX, POSTER_ALT
    intro, qpages, by_section, sec_of, section_pages, posters = load_content(CONTENT)
    podcasts = load_podcasts({p["slug"] for p in qpages})
    POSTER_ALT.update({image_id(src): f'{p["title"]} poster' for p in qpages for src in [posters[p["slug"]]] if src})
    with_es = spanish_ready({p["slug"] for p in qpages} | {intro["slug"]})
    if with_es:
        TWINS.update({"/", "/about/", "/search/", "/foundations/"} | {f'/{p["slug"]}/' for p in qpages})

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(OUT, "assets"))

    old = load_old()
    eds = old.load_editions()
    earlier = earlier_versions(eds)
    by_name = {squash(p["name"]): p for p in qpages}
    library, media_page = load_media().build(CONTENT, qpages, sec_of, posters, SECTIONS, podcasts,
                                             page, crumbs_html, MEDIA_JS_VERSION)
    pages = index_and_qpoint_pages(intro, qpages, by_section, sec_of, section_pages, posters, earlier, versions_section(eds),
                                   podcasts, library)
    pages[3:3] = [media_page, media_kit(qpages, sec_of, posters), versions_page(eds, len(qpages) + 1)]
    for path, text in pages:
        write(path, text)
    old_pages = old_edition_pages(old, eds, by_name)
    for path, text in old_pages:
        write(path, text)
    pages += old_pages

    # The Spanish edition, at /es/...
    es_pages = []
    if with_es:
        LANG, PREFIX = "es", "/es"
        es = load_content(CONTENT_ES)
        POSTER_ALT = {image_id(src): f'Cartel de {p["title"]}' for p in es[1] for src in [es[5][p["slug"]]] if src}
        es_versions = ('<section class="home-group versions-home" id="versions"><h2>Otras versiones</h2>'
                       '<p class="lede">QSource se ha publicado más de una vez. Las versiones anteriores, el Handbook de 2017 '
                       'y el Manual de 2018, están en este sitio en inglés, tal como se escribieron.</p>'
                       '<p class="more"><a href="/versions/" lang="en">About these versions &rarr;</a> &nbsp;·&nbsp; '
                       '<a href="/about-the-author/" lang="en">About the author &rarr;</a></p></section>')
        es_pages = index_and_qpoint_pages(*es, earlier, es_versions, podcasts, library)
        for path, text in es_pages:
            write(path, text)
        LANG, PREFIX = "en", ""

    not_found = page("Page not found — QSource",
                     '<div class="wrap narrow"><h1>Page not found</h1><p>That page isn’t here. Try the <a href="/">home page</a> '
                     'or <a href="/search/">search</a>.</p></div>',
                     "Page not found.", "/404.html")
    with open(os.path.join(OUT, "404.html"), "w", encoding="utf-8") as f:
        f.write(not_found)
    with open(os.path.join(OUT, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")
    listed = pages + ([] if ES_DRAFT else es_pages)
    urls = "".join(f"<url><loc>{BASE_URL}{p}</loc></url>" for p, _ in listed if not p.endswith("/search/"))
    with open(os.path.join(OUT, "sitemap.xml"), "w") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    print(f"wrote {len(pages)} pages to public/" + (f", and {len(es_pages)} Spanish pages under /es/" if es_pages else ""))


if __name__ == "__main__":
    main()
