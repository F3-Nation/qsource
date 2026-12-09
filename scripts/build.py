#!/usr/bin/env python3
"""Generate the static QSource site from content/qsource/*.md.

    python3 scripts/build.py          # writes the site into public/

One page per QSource page, at the same address it had on f3nation.com
(/queen/, /get-right/ ...), plus the home page, a Foundations page and
search. The text comes from the Markdown files untouched: see EDITING.md.

The earlier 2017 Handbook and 2018 Manual pages are no longer published.
Their old addresses (/2017/..., /2018/...) now forward to the matching page.
Their text is still in content/*.json and scripts/build_2017_2018.py.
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

# The five parts of QSource, in reading order. `prefix` matches the start of
# a page's reference number (F1, Q1.3 ...). `slug` is the section's page.
SECTIONS = [
    dict(name="Foundations", prefix="F", slug="foundations", blurb="The five Foundations of QSource."),
    dict(name="Get Right", prefix="Q1", slug="get-right", blurb="The first quadrant: the pursuit of proper personal alignment."),
    dict(name="Live Right", prefix="Q2", slug="live-right", blurb="The second quadrant."),
    dict(name="Lead Right", prefix="Q3", slug="lead-right-q3", blurb="The third quadrant."),
    dict(name="Leave Right", prefix="Q4", slug="leave-right", blurb="The fourth quadrant."),
]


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
            cls = ' class="updated"' if re.match(r"updated:", t, re.I) else ""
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
    at = next((i for i, b in enumerate(bl) if b[0] == "h" and re.fullmatch(r"additional study materials", b[2], re.I)), None)
    if at is None:
        return bl, []
    # The QPoint's poster image sits just before that heading on some pages.
    if at > 0 and bl[at - 1][0] == "p" and re.fullmatch(r"!\[[^\]]*\]\([^)]+\)", bl[at - 1][1]):
        at -= 1
    return bl[:at], bl[at:]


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

def page(title, body, desc, path, crumbs="", head_extra=""):
    url = BASE_URL + path
    nav = "".join(f'<a href="/{s["slug"]}/">{esc(s["name"])}</a>' for s in SECTIONS)
    return f"""<!DOCTYPE html>
<html lang="en">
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
<meta name="theme-color" content="#000000">
<link rel="icon" href="/assets/img/f3-logo.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,400;0,600;0,700;1,400&family=Inter:wght@400;500;600;700&family=Oswald:wght@500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css">
{head_extra}</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/"><img src="/assets/img/f3-logo-white.svg" width="44" height="44" alt=""><span class="brand-text"><b>QSource</b><span>The F3 Manual of Virtuous Leadership</span></span></a>
    <nav class="top-nav" aria-label="Main">
      {nav}
      <a class="search-link" href="/search/" aria-label="Search"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg><span>Search</span></a>
    </nav>
  </div>
</header>
{crumbs}
<main>
{body}
</main>
<footer class="site-footer">
  <div class="wrap">
    <a class="footer-logo" href="https://f3nation.com/"><img src="/assets/img/f3-logo.svg" width="40" height="40" alt="F3 Nation"></a>
    <p>QSource is the leadership manual of <a href="https://f3nation.com/">F3 Nation</a>, by David &ldquo;Dredd&rdquo; Redding. The text is reproduced as published on f3nation.com. <a href="{BOOK_URL}">Buy the book</a>.</p>
  </div>
</footer>
</body>
</html>
"""


def crumbs_html(items):
    parts = [f'<a href="{esc(h)}">{esc(t)}</a>' if h else f"<span>{esc(t)}</span>" for t, h in items]
    return '<nav class="crumbs wrap">' + " &rsaquo; ".join(parts) + "</nav>"


def tile(p, poster):
    img = f'<img src="{esc(poster)}" alt="" loading="lazy" width="988" height="1394">' if poster else '<span class="no-img"></span>'
    return (f'<li><a class="tile" href="/{p["slug"]}/">{img}'
            f'<span class="ref">{esc(p["ref"])}</span><span class="t">{esc(p["name"])}</span></a></li>')


def tiles(pages, posters):
    return '<ul class="tiles">' + "".join(tile(p, posters.get(p["slug"])) for p in pages) + "</ul>"


# ---------------------------------------------------------------- pages

def qpoint_page(p, sec, order, posters, children):
    main_bl, study_bl = split_study(p["body"])
    i = order.index(p)
    prev_p = order[i - 1] if i > 0 else None
    next_p = order[i + 1] if i + 1 < len(order) else None
    is_section = p["ref"] == sec["prefix"]
    pager = (
        (f'<a class="prev" href="/{prev_p["slug"]}/"><small>Previous</small>{esc(prev_p["ref"])} {esc(prev_p["name"])}</a>' if prev_p else "<span></span>")
        + (f'<a class="next" href="/{next_p["slug"]}/"><small>Next</small>{esc(next_p["ref"])} {esc(next_p["name"])}</a>' if next_p else "<span></span>"))
    study = f'<aside class="study" data-pagefind-body>{render(study_bl)}</aside>' if study_bl else ""
    in_section = ""
    if is_section and children:
        in_section = f'<section class="in-section"><h2>In {esc(sec["name"])}</h2>{tiles(children, posters)}</section>'
    body = f"""<div class="wrap qp">
<header class="qp-head">
<p class="code">{esc(p["ref"])}</p>
<h1 data-pagefind-meta="title:{esc(p["ref"])} {esc(p["name"])}">{esc(p["name"])}</h1>
{f'<p class="subtitle">{esc(p["subtitle"])}</p>' if p["subtitle"] else ""}
</header>
<div class="qp-grid">
<article class="essay" data-pagefind-body data-pagefind-filter="Section:{esc(sec["name"])}">
{render(main_bl)}
</article>
{study}
</div>
{in_section}
<nav class="pager">{pager}</nav>
</div>"""
    desc = p["subtitle"] or f'{p["name"]}, {sec["name"]}, QSource.'
    path = f'/{p["slug"]}/'
    crumbs = [("QSource", "/")] + ([] if is_section else [(sec["name"], f'/{sec["slug"]}/')]) + [(f'{p["ref"]} {p["name"]}', None)]
    return path, page(f'{p["ref"]} {p["name"]} — QSource', body, desc, path, crumbs_html(crumbs))


def foundations_page(sec, pages, posters):
    body = f"""<div class="wrap qp">
<header class="qp-head"><p class="code">F</p><h1>Foundations</h1></header>
{tiles(pages, posters)}
</div>"""
    path = "/foundations/"
    return path, page("Foundations — QSource", body, sec["blurb"], path,
                      crumbs_html([("QSource", "/"), ("Foundations", None)]))


def home_page(intro, by_section, posters, section_pages):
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
        link = f'/{sec["slug"]}/'
        groups.append(f'<section class="home-group"><h2><a href="{link}">{esc(sec["name"])}</a>'
                      f'{f" <span>{esc(lead["subtitle"])}</span>" if lead and lead["subtitle"] else ""}</h2>'
                      f'{tiles(pages, posters)}</section>')
    body = f"""<header class="hero"><div class="wrap hero-grid">
<img class="hero-logo" src="/assets/img/f3-logo-white.svg" width="160" height="160" alt="F3 Nation logo">
<div>
<p class="eyebrow">F3 Nation</p>
<h1>QSource</h1>
<p class="sub">{esc(intro["subtitle"])}</p>
<form class="hero-search" action="/search/" method="get" role="search">
<label class="visually-hidden" for="q">Search QSource</label>
<input id="q" name="q" type="search" placeholder="Search QSource" autocomplete="off">
<button type="submit">Search</button>
</form>
</div>
</div></header>
<div class="wrap">
<aside class="book">
<a href="{BOOK_URL}"><img src="{BOOK_COVER}" alt="Cover of QSource: The F3 Manual of Virtuous Leadership, by David &ldquo;Dredd&rdquo; Redding" width="691" height="1033"></a>
<div><p class="eyebrow">The book</p><h2>QSource: The F3 Manual of Virtuous Leadership</h2>
<p>Every QPoint from Foundations to Leave Right, in print.</p>
<a class="button" href="{BOOK_URL}">Click here to buy on Amazon</a></div>
</aside>
{"".join(groups)}
<article class="essay intro" data-pagefind-body>
<h2 data-pagefind-meta="title:QSource">About QSource</h2>
{render(intro_bl)}
</article>
</div>"""
    return "/", page("QSource — The F3 Manual of Virtuous Leadership", body,
                     "QSource, the F3 Manual of Virtuous Leadership: Foundations, Get Right, Live Right, Lead Right and Leave Right.", "/")


def search_page():
    head = ('<link rel="stylesheet" href="/pagefind/pagefind-ui.css">\n'
            '<script src="/pagefind/pagefind-ui.js"></script>\n')
    body = """<div class="wrap narrow search-page">
<h1>Search QSource</h1>
<p class="lede">Search the text of every QSource page, including the Socratic questions and Spurs.</p>
<div id="search"></div>
<noscript><p>Search needs JavaScript. You can browse from the <a href="/">home page</a> instead.</p></noscript>
</div>
<script>
window.addEventListener("DOMContentLoaded", function () {
  if (!window.PagefindUI) {
    document.getElementById("search").innerHTML = "<p>The search index is built when the site is deployed, so it isn&rsquo;t available in this copy.</p>";
    return;
  }
  var ui = new PagefindUI({ element: "#search", showSubResults: true, resetStyles: false,
                            translations: { placeholder: "Search QSource" } });
  var q = new URLSearchParams(location.search).get("q");
  if (q) ui.triggerSearch(q);
  var input = document.querySelector("#search input");
  if (input) input.focus();
});
</script>"""
    return "/search/", page("Search — QSource", body, "Search the full text of QSource.", "/search/",
                            crumbs_html([("QSource", "/"), ("Search", None)]), head)


def forward_page(path, to):
    """Small page that sends an old address on to its new one."""
    return path, f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Moved — QSource</title>
<meta name="robots" content="noindex"><link rel="canonical" href="{BASE_URL}{to}">
<meta http-equiv="refresh" content="0; url={to}"></head>
<body><p>This page has moved to <a href="{to}">{BASE_URL}{to}</a>.</p></body></html>
"""


def old_edition_forwards(by_name):
    """/2017/... and /2018/... (the earlier editions) -> matching new page."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("old", os.path.join(ROOT, "scripts", "build_2017_2018.py"))
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    group_home = {"I": "/", "EndEx": "/", "F": "/foundations/", "Q1": "/get-right/",
                  "Q2": "/live-right/", "Q3": "/lead-right-q3/", "Q4": "/leave-right/"}
    out = [forward_page("/versions/", "/"), forward_page("/about-the-author/", "/")]
    for e in old.load_editions():
        out.append(forward_page(f'/{e["id"]}/', "/"))
        if e.get("lexicon"):
            out.append(forward_page(f'/{e["id"]}/lexicon/', "/"))
        for s in e["sections"]:
            new = by_name.get(squash(s["key"]))
            to = f'/{new["slug"]}/' if new else group_home.get(s["group_id"], "/")
            out.append(forward_page(f'/{e["id"]}/{s["slug"]}/', to))
    return out


def squash(name):
    return re.sub(r"[^A-Z0-9]", "", name.upper())


def write(path, text):
    out = os.path.join(OUT, path.strip("/"), "index.html") if path != "/" else os.path.join(OUT, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    all_pages = [read_page(os.path.join(CONTENT, f)) for f in sorted(os.listdir(CONTENT)) if f.endswith(".md")]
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

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(OUT, "assets"))

    pages = [home_page(intro, by_section, posters, section_pages), search_page()]
    for sec in SECTIONS:
        if not section_pages[sec["name"]]:
            pages.append(foundations_page(sec, by_section[sec["name"]], posters))
    for p in qpages:
        sec = sec_of[p["slug"]]
        children = [c for c in by_section[sec["name"]] if c is not p]
        pages.append(qpoint_page(p, sec, qpages, posters, children))
    for path, text in pages:
        write(path, text)
    by_name = {squash(p["name"]): p for p in qpages}
    forwards = old_edition_forwards(by_name)
    for path, text in forwards:
        write(path, text)

    not_found = page("Page not found — QSource",
                     '<div class="wrap narrow"><h1>Page not found</h1><p>That page isn’t here. Try the <a href="/">home page</a> '
                     'or <a href="/search/">search</a>.</p></div>',
                     "Page not found.", "/404.html")
    with open(os.path.join(OUT, "404.html"), "w", encoding="utf-8") as f:
        f.write(not_found)
    with open(os.path.join(OUT, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{BASE_URL}{p}</loc></url>" for p, _ in pages if p != "/search/")
    with open(os.path.join(OUT, "sitemap.xml"), "w") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    print(f"wrote {len(pages)} pages and {len(forwards)} forwarding pages to public/")


if __name__ == "__main__":
    main()
