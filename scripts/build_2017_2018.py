#!/usr/bin/env python3
"""Generate the static QSource site from the JSON in content/.

    python3 scripts/build.py          # writes into the repo root

Each edition gets /<edition>/ (table of contents) and /<edition>/<slug>/ (one
page per section). Every page is labelled with the edition it comes from and
links to the same section in the other editions.
"""
import html
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
SITE_NAME = "QSource"
# Canonical URL for pages, sitemap and robots.txt. Switch to
# https://f3qsource.com when that domain goes live (see README, "Custom domains").
BASE_URL = "https://qsource.f3nation.com"

EDITIONS = [
    dict(id="2017", file="2017-handbook.json",
         title="QSource: The F3 Leadership Handbook",
         short="2017 Handbook",
         note="Original, unedited text of the complete handbook (all four quadrants), saved January 2017. "
              "The earliest version on this site.",
         groups=[("I", "StartEx"), ("Q1", "The First Quadrant: DRP"),
                 ("Q2", "The Second Quadrant: IMPACT"),
                 ("Q3", "The Third Quadrant: Group Leadership"),
                 ("Q4", "The Fourth Quadrant: Legacy"), ("EndEx", "EndEx")]),
    dict(id="2018", file="2018-manual.json",
         title="QSource: The F3 Manual Of Leadership",
         short="2018 Manual",
         note="Original, unedited text of the May 2018 manual (Foundation, Quadrant 1 and Quadrant 2), a rework of the 2017 Handbook. "
              "New terms appear in red, as in the original.",
         groups=[("F", "Foundation"), ("Q1", "The First Quadrant: Get Right"),
                 ("Q2", "The Second Quadrant: Live Right")],
         lexicon="2018-lexicon.json"),
]

# Section names that differ between editions but are the same QPoint.
ALIASES = {
    "GROUPS": "GROUP", "THE VIRTUOUS LEADER": "VIRTUOUS LEADER",
    "DEVELOPING TEAMS": "TEAM DEVELOPMENT", "SUA SPONTE LEADERSHIP": "SUA SPONTE LEADER",
    "LEADERSHIP DEVELOPMENT PROCESS": "LDP", "MAMMOM": "MAMMON",
}

PART_TITLES = [("scripture", "Scripture"), ("socratic", "Socratic"),
               ("synthesis", "Synthesis"), ("spur", "Spur")]


def esc(s):
    return html.escape(s, quote=True)


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def match_key(name):
    n = re.sub(r"\s+", " ", name.upper().replace("§", "")).strip()
    return ALIASES.get(n, n)


def display_name(name):
    if name in ("EndEx",):
        return name
    small = {"and", "of", "the", "a", "to"}
    words = name.replace("(TEAM)", "(Team)").split()
    out = []
    for i, w in enumerate(words):
        if w == "QSOURCE":
            w = "QSource"
        elif w.isupper() and len(w) > 1 and w not in ("DRP", "LDP", "IMPACT", "M"):
            w = w.capitalize() if not (i and w.lower() in small) else w.lower()
        out.append(w)
    return " ".join(out)


def group_of(code):
    if code == "EndEx":
        return "EndEx"
    if code.startswith("I."):
        return "I"
    if code.startswith("F"):
        return "F"
    return code.split(".")[0]


def load_editions():
    eds = []
    for e in EDITIONS:
        secs = json.load(open(os.path.join(CONTENT, e["file"]), encoding="utf-8"))
        for s in secs:
            s["slug"] = slugify(f'{s["code"]} {s["name"]}') if s["code"] != "EndEx" else "endex"
            s["title"] = display_name(s["name"])
            s["key"] = match_key(s["name"])
            s["group_id"] = group_of(s["code"])
        e = dict(e, sections=secs)
        if e.get("lexicon"):
            e["lexicon_rows"] = json.load(open(os.path.join(CONTENT, e["lexicon"]), encoding="utf-8"))
        eds.append(e)
    return eds


def page(title, body, desc, path, crumbs="", head_extra=""):
    title = re.sub(r" — QSource$", " | F3 QSource", title)
    url = BASE_URL + path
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
    <a class="brand" href="/"><img src="/assets/img/f3-logo-white.svg" width="44" height="44" alt=""><span class="brand-text"><b>QSource</b><span>The F3 leadership manual</span></span></a>
    <nav class="top-nav" aria-label="Main">
      <a href="/2017/">2017 Handbook</a>
      <a href="/2018/">2018 Manual</a>
      <a href="/about-the-author/">Author</a>
      <a href="/versions/">Versions</a>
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
    <p>QSource is the leadership manual of <a href="https://f3nation.com/">F3 Nation</a>. Text is reproduced exactly as it appears in each version; see <a href="/versions/">About these versions</a>.</p>
    <a class="footer-kit" href="/media-kit/">Media kit</a>
  </div>
</footer>
<script src="/assets/lightbox.js" defer></script>
</body>
</html>
"""


def crumbs_html(items):
    parts = [f'<a href="{esc(h)}">{esc(t)}</a>' if h else f"<span>{esc(t)}</span>" for t, h in items]
    return '<nav class="crumbs wrap">' + " &rsaquo; ".join(parts) + "</nav>"


def tidy(text):
    """Merge formatting runs split across PDF text items (e.g. <dfn>P</dfn><dfn>urpose</dfn>)."""
    for tag in ("dfn", "em"):
        text = re.sub(rf"</{tag}>(\s*)<{tag}>", r"\1", text)
    return text


def render_part(items):
    out, in_list = [], False
    for kind, text in items:
        text = tidy(text)
        if kind == "li":
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{text}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if kind == "h":
            out.append(f"<h3>{text}</h3>")
        elif kind == "cite":
            out.append(f'<p class="cite">{text}</p>')
        else:
            out.append(f"<p>{text}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def edition_badge(e):
    return (f'<div class="edition-badge"><span class="tag">{esc(e["short"])}</span>'
            f'<span>From <i>{esc(e["title"])}</i>. {esc(e["note"])}</span></div>')


def opening(statement, body_html, limit=155):
    """Meta description: the statement, then the opening of the Synthesis
    (or of the first part with text), cut at a word."""
    m = re.search(r'<section class="part part-synthesis">(.*?)</section>', body_html, re.S) \
        or re.search(r'<section class="part [^"]*">(.*?)</section>', body_html, re.S)
    paras = re.findall(r"<p>(.*?)</p>", m.group(1), re.S) if m else []
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", "", p)) for p in paras)
    if statement:
        text = statement.rstrip(".") + ". " + text
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:–—-") + "…"


def section_page(e, idx, eds):
    s = e["sections"][idx]
    secs = e["sections"]
    others = []
    for o in eds:
        if o is e:
            continue
        for t in o["sections"]:
            if t["key"] == s["key"]:
                others.append(f'<a href="/{o["id"]}/{t["slug"]}/">{esc(o["short"])}: {esc(t["code"])} {esc(t["title"])}</a>')
    other_html = ('<aside class="other-versions"><b>This section in other versions</b>'
                  + "".join(others) + "</aside>") if others else ""
    prev_s = secs[idx - 1] if idx > 0 else None
    next_s = secs[idx + 1] if idx + 1 < len(secs) else None
    quick = quick_nav((f'/{e["id"]}/{prev_s["slug"]}/', f'{prev_s["code"]} {prev_s["title"]}') if prev_s else None,
                      (f'/{e["id"]}/{next_s["slug"]}/', f'{next_s["code"]} {next_s["title"]}') if next_s else None,
                      "Previous", "Next")
    body = [f'<article class="qpoint" data-pagefind-body data-pagefind-filter="Version:{esc(e["short"])}">', quick, edition_badge(e),
            f'<p class="code">{esc(s["code"]) if s["code"] != "EndEx" else ""}</p>',
            f'<h1 data-pagefind-meta="title:{esc(s["code"]) + " " if s["code"] != "EndEx" else ""}{esc(s["title"])}">{esc(s["title"])}</h1>']
    if s["statement"]:
        body.append(f'<p class="statement"><span>Statement</span>{esc(s["statement"])}</p>')
    body.append(other_html)
    for key, label in PART_TITLES:
        items = s["parts"].get(key)
        if not items:
            continue
        if key == "synthesis" and len(s["parts"]) == 1:
            body.append(f'<section class="part part-{key}">{render_part(items)}</section>')
        else:
            body.append(f'<section class="part part-{key}"><h2>{label}</h2>{render_part(items)}</section>')
    if s["footnotes"]:
        fns = "".join(f'<li id="fn{esc(n)}" value="{esc(n)}">{t} <a href="#r{esc(n)}" class="back" aria-label="Back to text">&#8617;</a></li>'
                      for n, t in s["footnotes"])
        body.append(f'<section class="footnotes"><h2>Notes</h2><ol>{fns}</ol></section>')
    prev_l = f'<a class="prev" href="/{e["id"]}/{secs[idx-1]["slug"]}/"><small>Previous</small>{esc(secs[idx-1]["code"])} {esc(secs[idx-1]["title"])}</a>' if idx > 0 else "<span></span>"
    next_l = f'<a class="next" href="/{e["id"]}/{secs[idx+1]["slug"]}/"><small>Next</small>{esc(secs[idx+1]["code"])} {esc(secs[idx+1]["title"])}</a>' if idx + 1 < len(secs) else "<span></span>"
    body.append(f'<nav class="pager">{prev_l}{next_l}</nav></article>')
    title = f'{s["code"]} {s["title"]} — {e["short"]} — QSource' if s["code"] != "EndEx" else f'EndEx — {e["short"]} — QSource'
    desc = opening(s["statement"], "\n".join(body)) or f'{s["title"]} from {e["title"]}.'
    path = f'/{e["id"]}/{s["slug"]}/'
    cr = crumbs_html([("QSource", "/"), (e["short"], f'/{e["id"]}/'), (f'{s["code"]} {s["title"]}' if s["code"] != "EndEx" else "EndEx", None)])
    return path, page(title, "\n".join(body), desc, path, cr)


def toc_page(e):
    groups = []
    for gid, gname in e["groups"]:
        items = [s for s in e["sections"] if s["group_id"] == gid]
        if not items:
            continue
        lis = "".join(
            f'<li><a href="/{e["id"]}/{s["slug"]}/"><span class="c">{esc(s["code"]) if s["code"] != "EndEx" else ""}</span>'
            f'<span class="t">{esc(s["title"])}</span>'
            f'{"<span class=s>" + esc(s["statement"]) + "</span>" if s["statement"] else ""}</a></li>'
            for s in items)
        groups.append(f'<section class="toc-group"><h2>{esc(gname)}</h2><ul class="toc">{lis}</ul></section>')
    if e.get("lexicon_rows"):
        groups.append(f'<section class="toc-group"><h2>Appendix</h2><ul class="toc"><li><a href="/{e["id"]}/lexicon/"><span class="c">A</span><span class="t">Lexicon</span><span class="s">Every defined term and the QPoint where it first appears</span></a></li></ul></section>')
    body = f'<div class="wrap narrow">{edition_badge(e)}<h1>{esc(e["title"])}</h1>{"".join(groups)}</div>'
    path = f'/{e["id"]}/'
    return path, page(f'{e["short"]} — QSource', body, e["note"], path,
                      crumbs_html([("QSource", "/"), (e["short"], None)]))


def lexicon_page(e, eds):
    by_code = {s["code"]: s for s in e["sections"]}
    def code_link(c):
        k = c if c in by_code else c.replace("F", "F") if False else c
        s = by_code.get(k)
        return f'<a href="/{e["id"]}/{s["slug"]}/">{esc(c)}</a>' if s else esc(c)
    rows = "".join(f'<tr><th scope="row">{esc(w)}</th><td>{code_link(c)}</td><td>{esc(d)}</td></tr>'
                   for w, c, d in e["lexicon_rows"])
    body = (f'<div class="wrap" data-pagefind-body data-pagefind-filter="Version:{esc(e["short"])}">{edition_badge(e)}<h1>Lexicon</h1>'
            f'<p class="lede">Appendix A of the 2018 manual: each word, the QPoint where it is first defined, and its definition.</p>'
            f'<div class="table-wrap"><table class="lexicon"><thead><tr><th>Word</th><th>First QPoint</th><th>Definition</th></tr></thead><tbody>{rows}</tbody></table></div></div>')
    path = f'/{e["id"]}/lexicon/'
    return path, page(f'Lexicon — {e["short"]} — QSource', body, "The QSource lexicon of defined terms.", path,
                      crumbs_html([("QSource", "/"), (e["short"], f'/{e["id"]}/'), ("Lexicon", None)]))


# Passages in which the author describes himself, quoted verbatim from the 2017 Handbook.
AUTHOR_QUOTES = [
    ("EndEx", "When I left that small town of my feckless youth to find my fortune"),
    ("EndEx", "It would have been easier. For if I had been in search"),
    ("I.1", "If that is your first reaction, it would be a fair one."),
    ("Q4.10", "F3 could not function without Q"),
    ("Q4.10", "We didn’t realize it at the time, because we lacked a Leadership philosophy"),
    ("Q3.5", "When I was a young infantry lieutenant"),
]


def author_page(eds):
    hb = next(e for e in eds if e["id"] == "2017")
    by_code = {s["code"]: s for s in hb["sections"]}
    quotes = []
    for code, start in AUTHOR_QUOTES:
        s = by_code[code]
        para = next(t for k, v in s["parts"].items() for kind, t in v
                    if kind == "p" and re.sub(r"<[^>]+>", "", t).startswith(start))
        label = "EndEx" if code == "EndEx" else f'{code} {s["title"]}'
        quotes.append(f'<figure class="author-quote"><blockquote><p>{tidy(para)}</p></blockquote>'
                      f'<figcaption>From <a href="/{hb["id"]}/{s["slug"]}/">{esc(label)}</a>, {esc(hb["short"])}</figcaption></figure>')
    body = f"""<div class="wrap narrow author" data-pagefind-body>
<div class="author-head">
<img src="/assets/img/author.jpg" width="360" height="360" alt="Portrait of David Redding, author of QSource, smiling with arms crossed in front of shelves of law books, wearing an F3 T-shirt">
<div><p class="code">About the author</p><h1>David Redding</h1>
<p class="lede">Author of QSource. Below, in his own words from the books, is how he describes himself.</p></div>
</div>
<h2>In his own words</h2>
{''.join(quotes)}
</div>"""
    return "/about-the-author/", page("About the author — QSource", body,
                                      "David Redding, author of QSource, in his own words.", "/about-the-author/",
                                      crumbs_html([("QSource", "/"), ("About the author", None)]))


def home_page(eds):
    cards = "".join(
        f'<a class="ed-card" href="/{e["id"]}/"><span class="tag">{esc(e["short"])}</span>'
        f'<b>{esc(e["title"])}</b><span>{esc(e["note"])}</span>'
        f'<span class="count">{len(e["sections"])} sections</span></a>' for e in eds)
    body = f"""<header class="hero"><div class="wrap hero-grid">
<img class="hero-logo" src="/assets/img/f3-logo-white.svg" width="160" height="160" alt="F3 Nation logo">
<div>
<p class="eyebrow">F3 Nation</p>
<h1>QSource</h1>
<p class="sub">The F3 manual of leadership: getting right, living right, leading right and leaving right.</p>
<form class="hero-search" action="/search/" method="get" role="search">
<label class="visually-hidden" for="q">Search QSource</label>
<input id="q" name="q" type="search" placeholder="Search QSource" autocomplete="off">
<button type="submit">Search</button>
</form>
</div>
</div></header>
<div class="wrap">
<section class="home-section"><h2>Choose a version</h2>
<p class="lede">QSource has been published in more than one version. Each is reproduced here exactly as written and clearly labelled, so you can read the original and compare.</p>
<div class="ed-grid">{cards}</div>
<p class="more"><a href="/versions/">About these versions &rarr;</a> &nbsp;·&nbsp; <a href="/about-the-author/">About the author &rarr;</a></p>
</section></div>"""
    return "/", page("QSource — The F3 Manual Of Leadership", body,
                     "QSource, the F3 leadership manual, in its original 2017 and 2018 versions.", "/")


def versions_page(eds):
    rows = []
    for e in eds:
        rows.append(f'<tr><th scope="row"><a href="/{e["id"]}/">{esc(e["short"])}</a></th><td><i>{esc(e["title"])}</i></td><td>{len(e["sections"])}</td><td>{esc(e["note"])}</td></tr>')
    body = f"""<div class="wrap narrow"><h1>About these versions</h1>
<p>Every page on this site says which version its text comes from. The text is reproduced exactly as it appears in that version: wording, capitalization and punctuation are unchanged. Only page layout (line breaks and page numbers) has been removed.</p>
<p><b>Mistakes are kept on purpose.</b> Misspellings, typos and slips in the originals (for example &ldquo;Ecclesiastics 4:12&rdquo; or &ldquo;TGalations 5:22-23&rdquo;) are part of the author&rsquo;s voice and are preserved exactly as written. Please do not correct them.</p>
<div class="table-wrap"><table class="versions"><thead><tr><th>Version</th><th>Title</th><th>Sections</th><th>Notes</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<h2>How the versions differ</h2>
<p>The <b>2017 Handbook</b> came first (the PDF was saved in January 2017). It opens with a StartEx introduction (QSource, Groups, Leadership Development Process, Four Quadrants), begins Quadrant 1 with a QPoint on the Q himself, and covers all four quadrants, including <i>Group Leadership</i> and <i>Legacy</i>. Each QPoint has a Statement, Scripture, Socratic questions, a Synthesis and a Spur.</p>
<p>The <b>2018 Manual</b> (May 2018) reworks the opening into a five-part Foundation (Disruption, Language, Group, LDP, Preparedness), renames the first two quadrants <i>Get Right</i> and <i>Live Right</i>, and covers those two quadrants only. It adds red highlighting for new terms and an appendix lexicon. The 2025 web edits on f3nation.com were made from this text.</p>
<p>Where the same QPoint appears in more than one version, its page links to the others under <i>This section in other versions</i>.</p>
</div>"""
    return "/versions/", page("About these versions — QSource", body, "Which versions of QSource are on this site and how they differ.", "/versions/",
                              crumbs_html([("QSource", "/"), ("Versions", None)]))


def search_page():
    head = ('<link rel="stylesheet" href="/pagefind/pagefind-ui.css">\n'
            '<script src="/pagefind/pagefind-ui.js"></script>\n')
    body = """<div class="wrap narrow search-page">
<h1>Search QSource</h1>
<p class="lede">Search every section of both versions, the lexicon and the author page.</p>
<div id="search"></div>
<noscript><p>Search needs JavaScript. You can browse the <a href="/2017/">2017 Handbook</a> or the <a href="/2018/">2018 Manual</a> instead.</p></noscript>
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


def write(path, text):
    out = os.path.join(ROOT, path.strip("/"), "index.html") if path != "/" else os.path.join(ROOT, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    eds = load_editions()
    for e in eds:
        d = os.path.join(ROOT, e["id"])
        if os.path.isdir(d):
            shutil.rmtree(d)
    pages = [home_page(eds), versions_page(eds), author_page(eds), search_page()]
    for e in eds:
        pages.append(toc_page(e))
        if e.get("lexicon_rows"):
            pages.append(lexicon_page(e, eds))
        for i in range(len(e["sections"])):
            pages.append(section_page(e, i, eds))
    for path, text in pages:
        write(path, text)
    not_found = page("Page not found — QSource",
                     '<div class="wrap narrow"><h1>Page not found</h1><p>That page isn’t here. Try the <a href="/">home page</a>, '
                     '<a href="/search/">search</a>, the <a href="/2017/">2017 Handbook</a> or the <a href="/2018/">2018 Manual</a>.</p></div>',
                     "Page not found.", "/404.html")
    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(not_found)
    with open(os.path.join(ROOT, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{BASE_URL}{p}</loc></url>" for p, _ in pages if p != "/search/")
    with open(os.path.join(ROOT, "sitemap.xml"), "w") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    print(f"wrote {len(pages)} pages")


if __name__ == "__main__":
    main()
