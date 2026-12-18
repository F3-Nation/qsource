"""The QSource Media Library (/media/): every podcast, video and conversation
about QSource in one place, with a weekly QPoint, featured and recent
recordings, the series and the creators behind them, and a catalog that can be
searched and filtered.

The recordings come from two files in content/qsource/:

- podcasts.json: the episodes already played on the QPoint pages. They are in
  the library automatically.
- media.json: everything else (series, creators, featured picks, the weekly
  rotation, and any other recording under "items"). See its "_about".

scripts/build.py calls build(); the page uses its page shell. The catalog is
rendered in full, so it works without JavaScript; assets/media.js adds the
filters, the players and the weekly QPoint.
"""
import datetime
import json
import os
import re
from urllib.parse import quote

MEDIA_FILE = "media.json"
FORMATS = {"audio": "Audio", "video": "Video"}
# Every place a recording can be heard or seen. The first source in this order
# that has an "embed" plays in the page; the rest are listed as links.
PLATFORMS = {"soundcloud": "SoundCloud", "youtube": "YouTube", "vimeo": "Vimeo", "spotify": "Spotify",
             "apple": "Apple Podcasts", "rss": "RSS feed", "web": "Website"}
EMBEDDABLE = ["soundcloud", "youtube", "apple", "spotify", "vimeo"]
STATUSES = ["published", "review"]
ISSUE_URL = ("https://github.com/F3-Nation/qsource/issues/new?title="
             + quote("Media Library: add a recording")
             + "&body=" + quote("Title:\nLinks (YouTube, Apple Podcasts, Spotify, SoundCloud, RSS...):\nQPoint(s), Foundation or Quadrant:\n"
                                "How it discusses QSource:\n"
                                "Series or podcast:\nRegion:\nRecorded (year):\n"))


def esc(s):
    import html
    return html.escape(str(s), quote=True)


def episode_number(title):
    m = re.search(r"episode\s*(\d+)", title, re.I)
    return int(m.group(1)) if m else 0


def load(content_dir, pages_by_slug, podcasts, sections):
    """media.json + podcasts.json -> (config, [recording]), checked so a typo stops the build."""
    cfg = json.load(open(os.path.join(content_dir, MEDIA_FILE), encoding="utf-8"))
    creators = {c["id"]: c for c in cfg["creators"]}
    series = {s["id"]: s for s in cfg["series"]}
    for s in cfg["series"]:
        if s["creator"] not in creators:
            raise SystemExit(f'media.json: series {s["id"]}: no creator {s["creator"]!r}')

    recs = []
    for slug, episodes in podcasts.items():
        for ep in episodes:
            o = {**cfg["podcast_defaults"], **cfg.get("podcast_overrides", {}).get(ep["track_id"], {})}
            recs.append(dict(id=ep["track_id"], title=ep["title"], qpoints=[slug], sections=[], general=False,
                             series=o["series"], creator=o["creator"], format="audio", status="published",
                             sources=[dict(platform="soundcloud", url=ep["url"], embed=ep["track_id"])] + o.get("sources", []),
                             date=o.get("date") or (str(ep["year"]) if ep.get("year") else ""),
                             description=o.get("description", "")))
    for it in cfg["items"]:
        recs.append({**dict(description="", qpoints=[], sections=[], general=False, status="published"), **it})

    seen = set()
    section_slugs = {s["slug"] for s in sections}
    for r in recs:
        where = f'media.json: {r["id"]}'
        if not re.fullmatch(r"[a-z0-9-]+", r["id"]) or r["id"] in seen:
            raise SystemExit(f"{where}: bad or repeated id")
        seen.add(r["id"])
        for q in r["qpoints"]:
            if q not in pages_by_slug:
                raise SystemExit(f"{where}: no page content/qsource/{q}.md")
        if r["series"] not in series:
            raise SystemExit(f'{where}: no series {r["series"]!r}')
        if r["creator"] not in creators:
            raise SystemExit(f'{where}: no creator {r["creator"]!r}')
        for sec in r["sections"]:
            if sec not in section_slugs:
                raise SystemExit(f"{where}: no section {sec!r} (one of {', '.join(sorted(section_slugs))})")
        if not (r["qpoints"] or r["sections"] or r["general"]):
            raise SystemExit(f"{where}: give qpoints, sections or general: true")
        if r["format"] not in FORMATS:
            raise SystemExit(f"{where}: format must be audio or video")
        if r["status"] not in STATUSES:
            raise SystemExit(f"{where}: status must be published or review")
        if not r["sources"]:
            raise SystemExit(f"{where}: no sources")
        for src in r["sources"]:
            if src["platform"] not in PLATFORMS or not src.get("url", "").startswith("https://"):
                raise SystemExit(f"{where}: each source needs a platform ({', '.join(PLATFORMS)}) and an https url")
            src["url"] = src["url"].replace("https://m.soundcloud.com/", "https://soundcloud.com/")
        if len({s["platform"] for s in r["sources"]}) != len(r["sources"]):
            raise SystemExit(f"{where}: one source per platform")
        r["sources"].sort(key=lambda s: list(PLATFORMS).index(s["platform"]))
        r["player"] = next((s for p in EMBEDDABLE for s in r["sources"] if s["platform"] == p and player_src(s)), None)
        if r["date"] and not re.fullmatch(r"\d{4}(-\d{2}-\d{2})?", r["date"]):
            raise SystemExit(f"{where}: date must be YYYY or YYYY-MM-DD")
        r["year"] = r["date"][:4]
        r["region"] = creators[r["creator"]]["region"]
    published = {r["id"] for r in recs if r["status"] == "published"}
    for f in cfg["featured"]:
        if f not in published:
            raise SystemExit(f"media.json: featured {f!r} is not a published recording")
    # Recordings flagged for editorial review are checked like the rest but
    # never shown on the site.
    review = [r for r in recs if r["status"] == "review"]
    recs = [r for r in recs if r["status"] == "published"]
    # Only series and creators with a published recording appear on the page.
    cfg["series"] = [x for x in cfg["series"] if any(r["series"] == x["id"] for r in recs)]
    cfg["creators"] = [x for x in cfg["creators"] if any(r["creator"] == x["id"] for r in recs)]
    datetime.date.fromisoformat(cfg["this_week_start"])
    # Newest first: by date, then episode number; undated last.
    recs.sort(key=lambda r: (r["date"] or "0", episode_number(r["title"])), reverse=True)
    return cfg, creators, series, recs, review


def player_src(src):
    """The in-page player for a source, worked out from its address (or its
    "embed": a SoundCloud track ID, YouTube or Vimeo video ID), or "" if the
    source can't be played in the page (a show page, a website, a feed)."""
    if not src:
        return ""
    url, e, plat = src["url"], src.get("embed"), src["platform"]
    if plat == "soundcloud" and "/sets/" not in url:
        track = (f"https%3A%2F%2Fapi.soundcloud.com%2Ftracks%2F{quote(e)}" if e
                 else quote(url.split("?")[0], safe=""))
        return (f"https://w.soundcloud.com/player/?url={track}"
                "&auto_play=true&show_comments=false&show_artwork=false&show_user=false&color=%23c8102e")
    if plat == "youtube":
        m = re.search(r"[?&]v=([\w-]{11})|youtu\.be/([\w-]{11})", url)
        vid = e or (m and (m.group(1) or m.group(2)))
        return f"https://www.youtube-nocookie.com/embed/{quote(vid)}?rel=0&autoplay=1" if vid else ""
    if plat == "spotify":
        m = re.search(r"open\.spotify\.com/episode/(\w+)", url)
        return f"https://open.spotify.com/embed/episode/{m.group(1)}" if m else ""
    if plat == "apple":  # an episode (…?i=…), not a whole show
        return url.replace("https://podcasts.apple.com/", "https://embed.podcasts.apple.com/") if re.search(r"[?&]i=\d+", url) else ""
    if plat == "vimeo":
        m = re.search(r"vimeo\.com/(\d+)", url)
        vid = e or (m and m.group(1))
        return f"https://player.vimeo.com/video/{vid}?dnt=1&autoplay=1" if vid else ""
    return ""


ICON_PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>'
ICON_AUDIO = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 13v-1a8 8 0 0 1 16 0v1" fill="none" stroke="currentColor" stroke-width="2"/>'
              '<rect x="3" y="13" width="5" height="7" rx="1.5" fill="currentColor"/><rect x="16" y="13" width="5" height="7" rx="1.5" fill="currentColor"/></svg>')
ICON_VIDEO = ('<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="6" width="14" height="12" rx="2" fill="currentColor"/>'
              '<path d="M17 10l5-3v10l-5-3z" fill="currentColor"/></svg>')


class Library:
    def __init__(self, cfg, creators, series, recs, review, pages_by_slug, sec_of, posters, sections):
        self.cfg, self.creators, self.series, self.recs, self.review = cfg, creators, series, recs, review
        self.by_id = {r["id"]: r for r in recs}
        self.pages, self.sec_of, self.posters, self.sections = pages_by_slug, sec_of, posters, sections

    def qp_label(self, slug):
        p = self.pages[slug]
        return f'{p["ref"]} {p["name"]}'

    def sections_of(self, r):
        """Section slugs for the Foundation/Quadrant filter; "general" for general QSource."""
        out = {self.sec_of[q]["slug"] for q in r["qpoints"]} | set(r["sections"])
        return sorted(out) + (["general"] if r["general"] else [])

    def tags(self, r):
        """The labels at the top of a card: QPoint codes, then sections, then General."""
        by_slug = {s["slug"]: s for s in self.sections}
        out = [f'<a class="m-ref" href="/{q}/">{esc(self.pages[q]["ref"])}</a>' for q in r["qpoints"]]
        out += [f'<a class="m-ref" href="/{sl}/">{esc(by_slug[sl]["name"])}</a>' for sl in r["sections"]]
        if r["general"]:
            out.append('<a class="m-ref" href="/about/">QSource</a>')
        return "".join(out)

    def art(self, r):
        """The picture on a card: a video's thumbnail, or the QPoint's poster."""
        yt = next((s for s in r["sources"] if s["platform"] == "youtube"), None)
        m = yt and re.search(r"embed/([\w-]{11})", player_src(yt))
        if m:
            return f'https://i.ytimg.com/vi/{m.group(1)}/hqdefault.jpg'
        for q in r["qpoints"]:
            if self.posters.get(q):
                return self.posters[q]
        return ""

    def card(self, r, big=False):
        """One recording. The play button is a link to the recording, so it
        works without JavaScript; assets/media.js swaps in the player."""
        fmt = FORMATS[r["format"]]
        first = r["player"] or r["sources"][0]
        plat = PLATFORMS[first["platform"]]
        ser = self.series[r["series"]]
        cre = self.creators[r["creator"]]
        refs = self.tags(r)
        art = self.art(r)
        img = f'<img src="{esc(art)}" alt="" loading="lazy">' if art else '<span class="m-noart"></span>'
        reads = " ".join(f'<a href="/{q}/">Read {esc(self.qp_label(q))}</a>' for q in r["qpoints"])
        text = " ".join([r["title"], r["description"], ser["title"], cre["name"], cre["region"], r["year"]]
                        + [self.qp_label(q) for q in r["qpoints"]]
                        + [s["name"] for s in self.sections if s["slug"] in r["sections"]]
                        + (["general qsource"] if r["general"] else [])
                        + [PLATFORMS[s["platform"]] for s in r["sources"]]).lower()
        data = (f'data-id="{esc(r["id"])}" data-section="{" ".join(self.sections_of(r))}" '
                f'data-qpoint="{" ".join(r["qpoints"])}" data-series="{esc(r["series"])}" '
                f'data-region="{esc(r["creator"])}" data-format="{r["format"]}" data-year="{r["year"] or "undated"}" '
                f'data-src="{esc(player_src(r["player"]))}" data-text="{esc(text)}"')
        sources = "".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{PLATFORMS[s["platform"]]}'
                          f'<span class="visually-hidden"> (opens in a new tab)</span> <span aria-hidden="true">&#8599;</span></a>'
                          for s in r["sources"])
        verb = "Watch" if r["format"] == "video" else "Listen"
        desc = f'<p class="m-desc">{esc(r["description"])}</p>' if r["description"] else ""
        return f"""<li class="m-card{' m-card-big' if big else ''} m-{r['format']}" {data}>
<a class="m-art" href="{esc(first["url"])}" target="_blank" rel="noopener" aria-label="Play {esc(r["title"])} ({fmt.lower()}, {plat})">{img}<span class="m-play">{ICON_PLAY}</span></a>
<div class="m-body">
<p class="m-meta">{refs}<span class="m-fmt">{ICON_AUDIO if r['format'] == 'audio' else ICON_VIDEO}{fmt}</span>{f'<span>{esc(r["year"])}</span>' if r["year"] else ''}</p>
<h3>{esc(r["title"])}</h3>
<p class="m-by">{esc(ser["title"])} &middot; {esc(cre["name"])}</p>
{desc}<p class="m-links">{reads}</p>
<p class="m-sources"><span>{verb} on</span>{sources}</p>
</div>
<div class="m-player" hidden></div>
</li>"""

    def cards(self, recs, cls="m-grid", big=False):
        return f'<ul class="{cls}">' + "".join(self.card(r, big) for r in recs) + "</ul>"

    # ------------------------------------------------------------ the weekly QPoint

    def rotation(self, qpages):
        """The QPoints in reading order, without the four quadrant overview pages."""
        return [p for p in qpages if re.fullmatch(r"F\d+|Q\d+\.\d+", p["ref"] or "")]

    def week_index(self, rot, today):
        start = datetime.date.fromisoformat(self.cfg["this_week_start"])
        return ((today - start).days // 7) % len(rot)

    def this_week(self, p):
        ids = [r["id"] for r in self.recs if p["slug"] in r["qpoints"]]
        poster = self.posters.get(p["slug"]) or ""
        sec = self.sec_of[p["slug"]]
        listen = (f'<ul class="m-list">' + "".join(self.card(self.by_id[i]) for i in ids) + "</ul>") if ids else (
            f'<p class="m-none">No recordings of {esc(p["name"])} yet. Has your region talked it through? '
            f'<a href="{ISSUE_URL}">Send in a recording</a>.</p>')
        return f"""<div class="m-week-poster">{f'<a href="/{p["slug"]}/"><img src="{esc(poster)}" alt="{esc(p["title"])} poster" width="988" height="1394"></a>' if poster else ''}</div>
<div class="m-week-body">
<p class="eyebrow">This week&rsquo;s QPoint <span class="m-week-sec">{esc(sec["name"])}</span></p>
<h2 id="this-week-h"><span class="m-week-ref">{esc(p["ref"])}</span> {esc(p["name"])}</h2>
{f'<p class="m-week-sub">{esc(p["subtitle"])}</p>' if p["subtitle"] else ''}
<p class="m-week-actions"><a class="button" href="/{p["slug"]}/">Read {esc(p["name"])}</a>{f' <a class="button button-ghost" href="/media/?qpoint={p["slug"]}#catalog">All recordings ({len(ids)})</a>' if ids else ''}</p>
{listen}
</div>"""

    # ------------------------------------------------------------ the page

    def options(self, values, label_all, counts, selected=None):
        opts = [f'<option value="">{esc(label_all)}</option>']
        for v, label in values:
            n = counts.get(v, 0)
            opts.append(f'<option value="{esc(v)}"{" disabled" if not n else ""}>{esc(label)} ({n})</option>')
        return "".join(opts)

    def filters(self, qpages):
        def count(key):
            c = {}
            for r in self.recs:
                vals = self.sections_of(r) if key == "section" else r["qpoints"] if key == "qpoint" else [
                    r["series"] if key == "series" else r["creator"] if key == "region" else r[key] or "undated"]
                for v in vals:
                    c[v] = c.get(v, 0) + 1
            return c
        sec_opts = self.options([(s["slug"], s["name"] if s["prefix"] == "F" else f'{s["prefix"]} {s["name"]}') for s in self.sections]
                                + [("general", "General QSource")],
                                "All Foundations & Quadrants", count("section"))
        qc = count("qpoint")
        groups = []
        for s in self.sections:
            opts = "".join(f'<option value="{p["slug"]}">{esc(p["ref"])} {esc(p["name"])} ({qc[p["slug"]]})</option>'
                           for p in qpages if self.sec_of[p["slug"]] is s and qc.get(p["slug"]))
            if opts:
                groups.append(f'<optgroup label="{esc(s["name"])}">{opts}</optgroup>')
        qp_opts = '<option value="">All QPoints</option>' + "".join(groups)
        ser_opts = self.options([(s["id"], s["title"]) for s in self.cfg["series"]], "All podcasts & series", count("series"))
        reg_opts = self.options([(c["id"], c["region"]) for c in self.cfg["creators"]], "All regions", count("region"))
        fmt_opts = self.options(list(FORMATS.items()), "Audio & video", count("format"))
        yc = count("year")
        years = sorted((y for y in yc if y != "undated"), reverse=True) + (["undated"] if "undated" in yc else [])
        year_opts = self.options([(y, "Undated" if y == "undated" else y) for y in years], "Any year", yc)

        def sel(name, label, opts):
            return (f'<div class="m-field"><label for="f-{name}">{label}</label>'
                    f'<select id="f-{name}" name="{name}">{opts}</select></div>')
        return f"""<form class="m-filters" id="m-filters" action="/media/" method="get" role="search" aria-label="Filter the catalog">
<div class="m-field m-field-q"><label for="f-q">Search recordings</label>
<input id="f-q" name="q" type="search" placeholder="Title, QPoint, podcast, region…" autocomplete="off"></div>
{sel("section", "Foundation or Quadrant", sec_opts)}
{sel("qpoint", "QPoint", qp_opts)}
{sel("series", "Podcast or series", ser_opts)}
{sel("region", "F3 region", reg_opts)}
{sel("format", "Format", fmt_opts)}
{sel("year", "Year", year_opts)}
<div class="m-field m-field-btns"><button type="submit" class="button m-apply">Filter</button>
<button type="reset" class="m-reset">Clear filters</button></div>
</form>"""

    def collections(self):
        out = []
        for s in self.cfg["series"]:
            recs = [r for r in self.recs if r["series"] == s["id"]]
            years = sorted({r["year"] for r in recs if r["year"]})
            span = f'{years[0]}–{years[-1]}' if len(years) > 1 else (years[0] if years else "")
            qps = {q for r in recs for q in r["qpoints"]}
            out.append(f"""<li class="m-col">
<p class="m-col-by">{esc(self.creators[s["creator"]]["name"])}</p>
<h3>{esc(s["title"])}</h3>
<p class="m-col-stats"><b>{len(recs)}</b> recording{'s' if len(recs) != 1 else ''} &middot; <b>{len(qps)}</b> QPoint{'s' if len(qps) != 1 else ''}{f' &middot; {span}' if span else ''}</p>
<p>{esc(s["description"])}</p>
<p class="m-col-links"><a class="button" href="/media/?series={esc(s["id"])}#catalog">Browse the series</a> <a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(PLATFORMS.get("soundcloud") if "soundcloud" in s["url"] else "Website")} <span aria-hidden="true">&#8599;</span></a></p>
</li>""")
        return '<ul class="m-cols">' + "".join(out) + "</ul>"

    def creator_cards(self):
        out = []
        for c in self.cfg["creators"]:
            recs = [r for r in self.recs if r["creator"] == c["id"]]
            ser = [s for s in self.cfg["series"] if s["creator"] == c["id"]]
            out.append(f"""<li class="m-creator">
<span class="m-avatar" aria-hidden="true">{esc("".join(w[0] for w in c["name"].split()[:2]).upper())}</span>
<div><h3>{esc(c["name"])}</h3><p class="m-region">{esc(c["region"])}</p>
<p>{esc(c["description"])}</p>
<p class="m-col-stats"><b>{len(recs)}</b> recordings &middot; <b>{len(ser)}</b> series</p>
<p class="m-col-links"><a href="/media/?region={esc(c["id"])}#catalog">Their recordings</a> <a href="{esc(c["url"])}" target="_blank" rel="noopener">Visit <span aria-hidden="true">&#8599;</span></a></p></div>
</li>""")
        out.append(f"""<li class="m-creator m-join">
<span class="m-avatar" aria-hidden="true">+</span>
<div><h3>Your region here</h3><p class="m-region">Every AO, every region</p>
<p>Has your region recorded a podcast, video or conversation about a QPoint? Send it in and it will be added to the library, next to the QSource text it brings to life.</p>
<p class="m-col-links"><a class="button" href="{ISSUE_URL}">Send in a recording</a></p></div>
</li>""")
        return '<ul class="m-creators">' + "".join(out) + "</ul>"

    def page_body(self, qpages, today):
        rot = self.rotation(qpages)
        featured = [self.by_id[i] for i in self.cfg["featured"]]
        recent = self.recs[:6]
        n_qp = len({q for r in self.recs for q in r["qpoints"]})
        now = self.week_index(rot, today)
        # Every week's block is in the page; assets/media.js shows the one for
        # the reader's own date, so the page needn't be rebuilt each week.
        weeks = "".join(f'<template data-week="{i}">{self.this_week(p)}</template>' for i, p in enumerate(rot))
        return f"""<header class="m-hero">
<div class="wrap">
<p class="eyebrow">QSource Media Library</p>
<h1>The voices of F3 Nation</h1>
<p class="sub">The written QSource is the foundation. The podcasts, videos and conversations of PAX across the Nation bring it to life.</p>
<ul class="m-stats">
<li><b>{len(self.recs)}</b> recordings</li>
<li><b>{n_qp}</b> QPoints covered</li>
<li><b>{len(self.cfg["series"])}</b> podcasts &amp; series</li>
<li><b>{len(self.cfg["creators"])}</b> creator{'s' if len(self.cfg["creators"]) != 1 else ''}</li>
</ul>
<p class="m-hero-actions"><a class="button" href="#catalog">Browse the catalog</a> <a class="button button-ghost" href="#this-week">This week&rsquo;s QPoint</a></p>
</div>
</header>
<div class="wrap media">
<section class="m-week" id="this-week" aria-labelledby="this-week-h" data-start="{esc(self.cfg["this_week_start"])}" data-weeks="{len(rot)}" data-now="{now}">
<div class="m-week-inner" id="m-week">{self.this_week(rot[now])}</div>
{weeks}
</section>

<section class="m-sec" aria-labelledby="featured-h">
<h2 id="featured-h">Featured recordings</h2>
{self.cards(featured, "m-grid m-grid-featured", big=True)}
</section>

<section class="m-sec" aria-labelledby="recent-h">
<h2 id="recent-h">Recently published</h2>
{self.cards(recent, "m-grid m-grid-recent")}
</section>

<section class="m-sec" aria-labelledby="cols-h">
<h2 id="cols-h">Podcast collections</h2>
{self.collections()}
</section>

<section class="m-sec" aria-labelledby="creators-h">
<h2 id="creators-h">Regional content creators</h2>
<p class="lede">QSource is written once and lived out in every region. These are the PAX putting it into words and pictures.</p>
{self.creator_cards()}
</section>

<section class="m-sec m-catalog" id="catalog" aria-labelledby="catalog-h">
<h2 id="catalog-h">The catalog</h2>
{self.filters(qpages)}
<p class="m-count" id="m-count" role="status" aria-live="polite">{len(self.recs)} recordings</p>
<ul class="m-grid m-all" id="m-all">{"".join(self.card(r) for r in self.recs)}</ul>
<p class="m-empty" id="m-empty" hidden>No recordings match. <button type="button" class="m-reset-link">Clear the filters</button> or <a href="{ISSUE_URL}">send one in</a>.</p>
</section>
</div>"""

    def qpoint_link(self, slug, lang="en"):
        """A link from a QPoint page's study column to its recordings here
        (the library is in English; the Spanish pages link to it too)."""
        n = sum(1 for r in self.recs if slug in r["qpoints"])
        if not n:
            return ""
        if lang == "es":
            text = (f'{"La grabación" if n == 1 else f"Las {n} grabaciones"} '
                    f'en la Biblioteca multimedia (en inglés) &rarr;')
        else:
            text = f'All {n} recording{"s" if n != 1 else ""} in the Media Library &rarr;'
        return f'<p class="media-link"><a href="/media/?qpoint={slug}#catalog">{text}</a></p>'


def build(content_dir, qpages, sec_of, posters, sections, podcasts, page, crumbs_html, js_version, today=None):
    """-> (Library, (path, html)) for /media/."""
    pages_by_slug = {p["slug"]: p for p in qpages}
    lib = Library(*load(content_dir, pages_by_slug, podcasts, sections), pages_by_slug, sec_of, posters, sections)
    if lib.review:
        print(f"media.json: {len(lib.review)} recording(s) flagged for editorial review, not published")
    today = today or datetime.date.today()
    body = lib.page_body(qpages, today)
    head = f'<script src="/assets/media.js?v={js_version}" defer></script>\n'
    path = "/media/"
    html = page("Media Library — QSource", body,
                "The QSource Media Library: podcasts, videos and conversations from across F3 Nation on every "
                "Foundation, Quadrant and QPoint, searchable and playable in one place.",
                path, crumbs_html([("QSource", "/"), ("Media Library", None)]), head)
    return lib, (path, html)
