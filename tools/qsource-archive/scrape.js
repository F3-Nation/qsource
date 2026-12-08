#!/usr/bin/env node
/*
 * QSource archiver: makes a portable copy of the QSource pages on f3nation.com.
 *
 * For every QSource page reachable from the QSource navigation it saves:
 *   - the fully rendered HTML (as the browser sees it, after scripts run)
 *   - a Markdown version of the page's main content (text kept verbatim)
 *   - every image, audio, video and document file the page uses
 * and writes index.json plus a migration report.
 *
 * It only reads the site. It never submits forms or logs in.
 *
 * Usage:
 *   node scrape.js [options]
 *     --start <url>         start page (default https://f3nation.com/q-source)
 *     --out <dir>           output folder (default ./qsource-archive)
 *     --headed              show the browser window (use if Cloudflare shows a
 *                           "verify you are human" check: tick it yourself)
 *     --scope <regex>       which URL paths count as QSource pages
 *                           (default: paths containing "q-source" or "qsource")
 *     --max-pages <n>       safety limit (default 500)
 *     --delay <ms>          pause between pages (default 1500)
 *     --no-link-check       skip checking that every hyperlink still works
 *     --content <selector>  CSS selector of the main content area, if the
 *                           automatic choice picks the wrong part of the page
 */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { chromium } = require('playwright');
const TurndownService = require('turndown');
const { gfm } = require('turndown-plugin-gfm');

// ---------- options ----------
const argv = process.argv.slice(2);
function opt(name, def) {
  const i = argv.indexOf('--' + name);
  if (i === -1) return def;
  const v = argv[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
}
const START = opt('start', 'https://f3nation.com/q-source');
const OUT = path.resolve(opt('out', 'qsource-archive'));
const HEADED = argv.includes('--headed');
const SCOPE = new RegExp(opt('scope', 'q-?source'), 'i');
const MAX_PAGES = parseInt(opt('max-pages', '500'), 10);
const DELAY = parseInt(opt('delay', '1500'), 10);
const LINK_CHECK = !argv.includes('--no-link-check');
const CONTENT_SELECTOR = opt('content', null);
const START_HOST = new URL(START).host;

// The five sections. Order matters: the first match wins.
// QSource numbering: F = Foundations, Q1 = Get Right, Q2 = Live Right,
// Q3 = Lead Right, Q4 = Leave Right.
const SECTIONS = [
  { dir: '01-foundations', name: 'Foundations', ref: /^F/i, words: /found(ation|ations)?\b|startex/i },
  { dir: '02-get-right', name: 'Get Right', ref: /^Q1/i, words: /get[\s-]?right/i },
  { dir: '03-live-right', name: 'Live Right', ref: /^Q2/i, words: /live[\s-]?right/i },
  { dir: '04-lead-right', name: 'Lead Right', ref: /^Q3/i, words: /lead[\s-]?right/i },
  { dir: '05-leave-right', name: 'Leave Right', ref: /^Q4/i, words: /leave[\s-]?right/i },
];
const OTHER = { dir: '00-overview-and-other', name: 'Overview / other' };

// Reference numbers like "Q1.3", "Q2.10.1", "F.2". A bare "F3" is the
// brand name, so Foundations numbers need the dot.
const REF_RE = /\b(Q[1-4](?:\.\d+){0,2}|F\.\d+(?:\.\d+)?)(?![\w.]*\w)/;

const MEDIA_EXT = /\.(png|jpe?g|gif|webp|svg|avif|bmp|ico|mp3|m4a|wav|ogg|aac|mp4|m4v|webm|mov|pdf|docx?|pptx?|xlsx?|zip|epub)(\?|#|$)/i;
const PODCAST_HOSTS = /(podcasts\.apple|spotify|anchor\.fm|podbean|buzzsprout|libsyn|soundcloud|simplecast|captivate|transistor\.fm|megaphone|stitcher|overcast|pocketcasts|podcasters\.spotify|feeds\.|rss|youtube\.com|youtu\.be|vimeo)/i;

// ---------- helpers ----------
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const mkdirp = (d) => fs.mkdirSync(d, { recursive: true });
const write = (f, data) => { mkdirp(path.dirname(f)); fs.writeFileSync(f, data); };
const sha = (s) => crypto.createHash('sha1').update(s).digest('hex').slice(0, 10);

function normalize(u, base) {
  try {
    const x = new URL(u, base);
    x.hash = '';
    if (x.pathname.length > 1) x.pathname = x.pathname.replace(/\/+$/, '');
    return x.toString();
  } catch { return null; }
}
function inScope(u) {
  try {
    const x = new URL(u);
    return x.host === START_HOST && /^https?:$/.test(x.protocol) && SCOPE.test(x.pathname) && !MEDIA_EXT.test(x.pathname);
  } catch { return false; }
}
function slugFromUrl(u) {
  // Last path segment only ("/q-source/get-right/q1-1-fitness" -> "q1-1-fitness").
  const parts = new URL(u).pathname.split('/').filter(Boolean);
  const p = parts.length ? parts[parts.length - 1] : 'index';
  return p.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '').toLowerCase().slice(0, 120) || 'index';
}
function sectionFor({ ref, url, title, breadcrumb, navGroup }) {
  if (ref) for (const s of SECTIONS) if (s.ref.test(ref)) return s;
  for (const text of [navGroup, breadcrumb, new URL(url).pathname, title]) {
    if (!text) continue;
    for (const s of SECTIONS) if (s.words.test(text)) return s;
  }
  return OTHER;
}

async function waitPastChallenge(page, label) {
  for (let i = 0; i < 60; i++) {
    const t = (await page.title().catch(() => '')) || '';
    const challenged = /just a moment|attention required|verify you are human/i.test(t)
      || (await page.$('#challenge-form, #cf-challenge-running, iframe[src*="challenges.cloudflare.com"]').catch(() => null));
    if (!challenged) return true;
    if (i === 0) console.log(`  ${label}: Cloudflare check showing.` + (HEADED ? ' Complete it in the browser window if asked.' : ' If this never clears, run again with --headed.'));
    await sleep(2000);
  }
  return false;
}

// ---------- in-page extraction (runs in the browser) ----------
function extractInPage(contentSelector) {
  const abs = (u) => { try { return new URL(u, location.href).href; } catch { return null; } };
  const text = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');

  // Main content: given selector, else the usual containers, else the
  // element with the most paragraph text.
  let main = contentSelector ? document.querySelector(contentSelector) : null;
  if (!main) {
    for (const sel of ['main article', 'article', 'main', '[role="main"]', '#content', '.content', '.page-content', '.entry-content']) {
      const el = document.querySelector(sel);
      if (el && text(el).length > 200) { main = el; break; }
    }
  }
  if (!main) {
    let best = document.body, bestScore = 0;
    for (const el of document.querySelectorAll('div, section')) {
      if (el.closest('header, footer, nav')) continue;
      const score = [...el.querySelectorAll(':scope > p, :scope > h1, :scope > h2, :scope > h3, :scope > ul, :scope > ol, :scope > blockquote')]
        .reduce((n, c) => n + text(c).length, 0);
      if (score > bestScore) { best = el; bestScore = score; }
    }
    main = best;
  }

  // Navigation links, with the heading/group label each sits under, so a
  // page can be placed in Get Right / Live Right etc. from the menu itself.
  const nav = [];
  for (const a of document.querySelectorAll('nav a[href], header a[href], [class*="menu"] a[href], [class*="nav"] a[href], aside a[href], [class*="sidebar"] a[href]')) {
    let group = '';
    let el = a.parentElement;
    for (let depth = 0; el && depth < 6 && !group; depth++, el = el.parentElement) {
      const lab = el.querySelector(':scope > a, :scope > span, :scope > button, :scope > h2, :scope > h3, :scope > h4, :scope > strong');
      if (lab && lab !== a && !lab.contains(a)) group = text(lab);
      // previous heading sibling (sidebar layouts)
      let sib = el.previousElementSibling;
      if (!group && sib && /^H[2-6]$/.test(sib.tagName)) group = text(sib);
    }
    nav.push({ href: abs(a.getAttribute('href')), text: text(a), group });
  }

  const allLinks = [...document.querySelectorAll('a[href]')].map((a) => ({
    href: abs(a.getAttribute('href')), text: text(a), inMain: main.contains(a),
  }));

  // Media used by the page (whole page, so logos etc. are kept too).
  const media = new Set();
  const add = (u) => { const x = u && abs(u.trim()); if (x && /^https?:/.test(x)) media.add(x); };
  document.querySelectorAll('img').forEach((i) => {
    add(i.currentSrc || i.getAttribute('src'));
    ['data-src', 'data-lazy-src', 'data-original'].forEach((k) => add(i.getAttribute(k)));
    (i.getAttribute('srcset') || '').split(',').forEach((s) => add(s.trim().split(/\s+/)[0]));
  });
  document.querySelectorAll('source[src], source[srcset], audio[src], video[src], video[poster], embed[src], object[data]').forEach((e) => {
    add(e.getAttribute('src')); add(e.getAttribute('poster')); add(e.getAttribute('data'));
    (e.getAttribute('srcset') || '').split(',').forEach((s) => add(s.trim().split(/\s+/)[0]));
  });
  document.querySelectorAll('[style*="url("]').forEach((e) => {
    for (const m of e.getAttribute('style').matchAll(/url\(\s*['"]?([^'")]+)['"]?\s*\)/g)) add(m[1]);
  });
  document.querySelectorAll('a[href]').forEach((a) => {
    const h = a.getAttribute('href');
    if (/\.(png|jpe?g|gif|webp|svg|mp3|m4a|wav|mp4|webm|pdf|docx?|pptx?|epub)(\?|#|$)/i.test(h)) add(h);
  });
  const iframes = [...document.querySelectorAll('iframe[src]')].map((f) => ({ src: abs(f.getAttribute('src')), title: f.title || '', inMain: main.contains(f) }));

  const crumbs = document.querySelector('[class*="breadcrumb"], nav[aria-label*="readcrumb"]');
  const h1 = document.querySelector('h1');
  const headings = [...main.querySelectorAll('h1,h2,h3,h4,h5,h6')].map((h) => ({ level: +h.tagName[1], text: text(h) }));

  return {
    title: text(h1) || document.title,
    docTitle: document.title,
    metaDescription: document.querySelector('meta[name="description"]')?.content || '',
    canonical: document.querySelector('link[rel="canonical"]')?.href || '',
    breadcrumb: text(crumbs),
    mainHtml: main.outerHTML,
    mainText: main.innerText,
    mainSelectorUsed: contentSelector || (main.id ? '#' + main.id : main.tagName.toLowerCase() + (main.className ? '.' + String(main.className).trim().split(/\s+/).join('.') : '')),
    headings,
    nav,
    allLinks,
    media: [...media],
    iframes,
  };
}

// ---------- Markdown ----------
function makeTurndown(mediaMap) {
  const td = new TurndownService({ headingStyle: 'atx', codeBlockStyle: 'fenced', bulletListMarker: '-', emDelimiter: '*' });
  td.use(gfm);
  td.remove(['script', 'style', 'noscript', 'template']);
  // Point images at the downloaded copies (relative to the .md file).
  td.addRule('localImages', {
    filter: 'img',
    replacement: (_c, node) => {
      const src = node.getAttribute('src') || node.getAttribute('data-src') || '';
      const alt = (node.getAttribute('alt') || '').replace(/\n/g, ' ');
      let full = src; try { full = new URL(src, td.baseUrl).href; } catch {}
      const local = mediaMap(src);
      return src ? `![${alt}](${local || full})` : '';
    },
  });
  // Make every hyperlink absolute so it still works outside the site.
  td.addRule('absoluteLinks', {
    filter: (node) => node.nodeName === 'A' && node.getAttribute('href'),
    replacement: (content, node) => {
      const href = node.getAttribute('href');
      let u = href;
      try { u = new URL(href, td.baseUrl).href; } catch {}
      const local = MEDIA_EXT.test(u) ? mediaMap(u) : null;
      const title = node.getAttribute('title');
      return `[${content}](${local || u}${title ? ' "' + title.replace(/"/g, '\\"') + '"' : ''})`;
    },
  });
  // Keep embedded players (podcasts, video) as links, not lost.
  td.addRule('iframes', {
    filter: ['iframe', 'audio', 'video'],
    replacement: (_c, node) => {
      const src = node.getAttribute('src') || node.querySelector?.('source')?.getAttribute('src') || '';
      if (!src) return '';
      const label = node.getAttribute('title') || (node.nodeName === 'IFRAME' ? 'Embedded media' : node.nodeName.toLowerCase());
      const local = mediaMap(src);
      return `\n\n[${label}](${local || src})${local ? ` (original: ${src})` : ''}\n\n`;
    },
  });
  return td;
}

// ---------- main ----------
(async () => {
  mkdirp(OUT);
  const startedAt = new Date().toISOString();
  const log = [];
  const say = (m) => { console.log(m); log.push(m); };

  const browser = await chromium.launch({ headless: !HEADED });
  const context = await browser.newContext({
    userAgent: undefined, // the browser's own
    viewport: { width: 1366, height: 900 },
  });
  const page = await context.newPage();

  const queue = [{ url: normalize(START), via: '(start)', navGroup: '', navText: '' }];
  const seen = new Set([queue[0].url]);
  const pages = [];
  const failures = [];
  const navEntries = new Map(); // url -> {text, group}
  const mediaIndex = new Map(); // remote url -> {local, status, error}
  const linkUses = new Map(); // url -> [{fromPage, text}]

  while (queue.length && pages.length < MAX_PAGES) {
    const item = queue.shift();
    say(`[${pages.length + 1}] ${item.url}`);
    let resp;
    try {
      resp = await page.goto(item.url, { waitUntil: 'domcontentloaded', timeout: 60000 });
      await waitPastChallenge(page, item.url);
      await page.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {});
      // Scroll to trigger lazy-loaded images.
      await page.evaluate(async () => {
        for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); }
        window.scrollTo(0, 0);
      });
      await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
    } catch (e) {
      failures.push({ type: 'page', url: item.url, error: String(e.message || e) });
      say(`  FAILED: ${e.message}`);
      continue;
    }
    const status = resp ? resp.status() : 0;
    const finalUrl = normalize(page.url());
    if (status >= 400) {
      failures.push({ type: 'page', url: item.url, status });
      say(`  FAILED: HTTP ${status}`);
      continue;
    }
    if (finalUrl !== item.url && !inScope(finalUrl)) {
      failures.push({ type: 'page', url: item.url, error: `redirected out of QSource scope to ${finalUrl}` });
      continue;
    }

    const html = await page.content();
    const data = await page.evaluate(extractInPage, CONTENT_SELECTOR);

    // Enqueue QSource links found in navigation (and in the page body, so
    // pages linked only from a section landing page are not missed).
    for (const n of data.nav) {
      const u = normalize(n.href);
      if (!u || !inScope(u)) continue;
      if (!navEntries.has(u)) navEntries.set(u, { text: n.text, group: n.group, foundOn: item.url });
    }
    for (const l of data.allLinks) {
      const u = normalize(l.href);
      if (!u) continue;
      if (/^https?:/.test(u)) {
        if (!linkUses.has(u)) linkUses.set(u, []);
        linkUses.get(u).push({ fromPage: item.url, text: l.text });
      }
      if (inScope(u) && !seen.has(u)) {
        seen.add(u);
        const ne = navEntries.get(u) || {};
        queue.push({ url: u, via: item.url, navGroup: ne.group || '', navText: ne.text || '' });
      }
    }

    pages.push({ ...item, finalUrl, status, html, data });
    await sleep(DELAY);
  }
  if (queue.length) say(`Stopped at --max-pages ${MAX_PAGES}; ${queue.length} QSource URLs not visited.`);

  // ---------- media downloads ----------
  const mediaDir = path.join(OUT, 'media');
  const allMedia = new Set(pages.flatMap((p) => p.data.media));
  say(`Downloading ${allMedia.size} media files...`);
  for (const u of allMedia) {
    const ext = (new URL(u).pathname.match(/\.[a-z0-9]{2,5}$/i) || [''])[0].toLowerCase();
    const base = path.basename(new URL(u).pathname, ext).replace(/[^a-z0-9._-]+/gi, '-').slice(0, 60) || 'file';
    let local = `media/${base}-${sha(u)}${ext}`;
    try {
      const r = await context.request.get(u, { timeout: 60000 });
      if (!r.ok()) { mediaIndex.set(u, { local: null, status: r.status() }); failures.push({ type: 'media', url: u, status: r.status() }); continue; }
      const body = await r.body();
      if (!ext) {
        const ct = r.headers()['content-type'] || '';
        const guess = { 'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp', 'image/gif': '.gif', 'image/svg+xml': '.svg', 'audio/mpeg': '.mp3', 'application/pdf': '.pdf' }[ct.split(';')[0]];
        if (guess) local += guess;
      }
      write(path.join(OUT, local), body);
      mediaIndex.set(u, { local, status: r.status(), bytes: body.length, contentType: r.headers()['content-type'] || '' });
    } catch (e) {
      mediaIndex.set(u, { local: null, error: String(e.message || e) });
      failures.push({ type: 'media', url: u, error: String(e.message || e) });
    }
  }

  // ---------- write pages ----------
  const index = [];
  const usedNames = new Set();
  for (const p of pages) {
    const d = p.data;
    const ne = navEntries.get(p.url) || navEntries.get(p.finalUrl) || {};
    const refMatch = (d.title.match(REF_RE) || (ne.text || '').match(REF_RE) || d.mainText.slice(0, 400).match(REF_RE) || [])[0] || null;
    const sec = sectionFor({ ref: refMatch, url: p.finalUrl, title: d.title, breadcrumb: d.breadcrumb, navGroup: ne.group || p.navGroup });
    let name = slugFromUrl(p.finalUrl);
    const refSlug = refMatch ? refMatch.toLowerCase().replace(/\./g, '-') : '';
    if (refSlug && !name.startsWith(refSlug)) name = refSlug + '-' + name;
    while (usedNames.has(sec.dir + '/' + name)) name += '-' + sha(p.finalUrl).slice(0, 4);
    usedNames.add(sec.dir + '/' + name);

    const dir = path.join(OUT, sec.dir);
    const rel = (f) => path.relative(dir, path.join(OUT, f)).split(path.sep).join('/');
    const mediaMap = (src) => {
      const u = normalize(src, p.finalUrl);
      const m = u && (mediaIndex.get(u) || mediaIndex.get(src));
      return m && m.local ? rel(m.local) : null;
    };

    // Raw rendered HTML, untouched.
    write(path.join(dir, name + '.html'), p.html);

    // Markdown: front matter + main content converted verbatim.
    const td = makeTurndown(mediaMap);
    td.baseUrl = p.finalUrl;
    const md = td.turndown(d.mainHtml).replace(/\n{3,}/g, '\n\n').trim();
    const fm = [
      '---',
      `title: ${JSON.stringify(d.title)}`,
      `qsource_ref: ${JSON.stringify(refMatch || '')}`,
      `section: ${JSON.stringify(sec.name)}`,
      `original_url: ${JSON.stringify(p.finalUrl)}`,
      p.finalUrl !== p.url ? `requested_url: ${JSON.stringify(p.url)}` : null,
      `archived_at: ${JSON.stringify(startedAt)}`,
      '---',
      '',
    ].filter((x) => x !== null).join('\n');
    write(path.join(dir, name + '.md'), fm + md + '\n');

    // Content checks for the report.
    const hasHeading = (re) => d.headings.some((h) => re.test(h.text)) || re.test(d.mainText);
    const podcastLinks = d.allLinks.filter((l) => l.inMain && PODCAST_HOSTS.test(l.href || '')).map((l) => l.href)
      .concat(d.iframes.filter((f) => f.inMain && PODCAST_HOSTS.test(f.src || '')).map((f) => f.src));
    index.push({
      title: d.title,
      qsource_ref: refMatch,
      section: sec.name,
      original_url: p.finalUrl,
      requested_url: p.url !== p.finalUrl ? p.url : undefined,
      nav_label: ne.text || null,
      nav_group: ne.group || null,
      html_file: `${sec.dir}/${name}.html`,
      markdown_file: `${sec.dir}/${name}.md`,
      media_files: d.media.map((u) => mediaIndex.get(u)?.local).filter(Boolean),
      has_socratic: hasHeading(/socratic/i),
      has_spur: hasHeading(/\bspurs?\b/i),
      has_discussion_questions: hasHeading(/discussion|questions/i),
      podcast_links: [...new Set(podcastLinks)],
      word_count: (d.mainText.match(/\S+/g) || []).length,
      content_selector: d.mainSelectorUsed,
    });
  }

  // ---------- link check ----------
  const brokenLinks = [];
  if (LINK_CHECK) {
    const toCheck = [...linkUses.keys()].filter((u) => !MEDIA_EXT.test(u) || !mediaIndex.has(u));
    say(`Checking ${toCheck.length} hyperlinks...`);
    const visited = new Map(pages.map((p) => [p.url, p.status]));
    for (const u of toCheck) {
      if (visited.has(u)) continue;
      let status = 0, error = null;
      try {
        let r = await context.request.fetch(u, { method: 'HEAD', timeout: 20000, maxRedirects: 10 });
        if (r.status() === 405 || r.status() === 403 || r.status() === 501) r = await context.request.get(u, { timeout: 20000, maxRedirects: 10 });
        status = r.status();
      } catch (e) { error = String(e.message || e).split('\n')[0]; }
      if (error || status >= 400) brokenLinks.push({ url: u, status: status || null, error, used_on: linkUses.get(u) });
      await sleep(200);
    }
  }

  // ---------- nav pages that were never captured ----------
  const captured = new Set(pages.flatMap((p) => [p.url, p.finalUrl]));
  const missingNav = [...navEntries.entries()].filter(([u]) => !captured.has(u)).map(([u, v]) => ({ url: u, ...v }));

  // ---------- write index + report ----------
  index.sort((a, b) => a.section.localeCompare(b.section) || String(a.qsource_ref || '~').localeCompare(String(b.qsource_ref || '~'), undefined, { numeric: true }) || a.title.localeCompare(b.title));
  write(path.join(OUT, 'index.json'), JSON.stringify({
    source: START,
    archived_at: startedAt,
    page_count: index.length,
    sections: [...SECTIONS, OTHER].map((s) => ({ name: s.name, folder: s.dir, pages: index.filter((i) => i.section === s.name).length })),
    pages: index,
    media: Object.fromEntries(mediaIndex),
  }, null, 2));

  const lines = [];
  const L = (s = '') => lines.push(s);
  L('# QSource migration report'); L();
  L(`- Source: ${START}`); L(`- Archived: ${startedAt}`);
  L(`- Pages captured: ${pages.length}`); L(`- Media files: ${[...mediaIndex.values()].filter((m) => m.local).length} downloaded, ${[...mediaIndex.values()].filter((m) => !m.local).length} failed`);
  L(`- Hyperlinks checked: ${LINK_CHECK ? linkUses.size : 'skipped'}; broken: ${LINK_CHECK ? brokenLinks.length : 'n/a'}`); L();
  L('## Pages by section'); L();
  for (const s of [...SECTIONS, OTHER]) {
    const ps = index.filter((i) => i.section === s.name);
    L(`### ${s.name} (${ps.length})`); L();
    if (!ps.length) { L('**No pages found for this section. Check the navigation manually.**'); L(); continue; }
    L('| Ref | Title | Words | Socratic | Spur | Discussion | Podcast | File |'); L('|---|---|---|---|---|---|---|---|');
    for (const p of ps) L(`| ${p.qsource_ref || ''} | [${p.title.replace(/\|/g, '\\|')}](${p.original_url}) | ${p.word_count} | ${p.has_socratic ? 'yes' : '—'} | ${p.has_spur ? 'yes' : '—'} | ${p.has_discussion_questions ? 'yes' : '—'} | ${p.podcast_links.length || '—'} | ${p.markdown_file} |`);
    L();
  }
  L('## Possible missing content'); L();
  const thin = index.filter((p) => p.word_count < 80);
  const noRef = index.filter((p) => !p.qsource_ref && p.section !== OTHER.name);
  const issues = [
    ...missingNav.map((m) => `- In the navigation but not captured: ${m.url} ("${m.text}")`),
    ...thin.map((p) => `- Very little text (${p.word_count} words), check the content area: ${p.original_url}`),
    ...noRef.map((p) => `- No QSource reference number found: ${p.original_url}`),
    ...index.filter((p) => p.section === OTHER.name).map((p) => `- Could not place in a section (put in ${OTHER.dir}): ${p.original_url}`),
  ];
  lines.push(...(issues.length ? issues : ['None detected.'])); L();
  L('## Failed downloads'); L();
  lines.push(...(failures.length ? failures.map((f) => `- ${f.type}: ${f.url} — ${f.status ? 'HTTP ' + f.status : f.error}`) : ['None.'])); L();
  L('## Broken links'); L();
  if (!LINK_CHECK) L('Link check skipped (--no-link-check).');
  else if (!brokenLinks.length) L('None.');
  else for (const b of brokenLinks) L(`- ${b.url} — ${b.status ? 'HTTP ' + b.status : b.error}; used on ${[...new Set(b.used_on.map((x) => x.fromPage))].join(', ')}`);
  L(); L('Note: some sites (social media, podcast apps) answer automated checks with 403/429 even when the link works in a browser. Check those by hand before treating them as broken.');
  write(path.join(OUT, 'MIGRATION-REPORT.md'), lines.join('\n') + '\n');
  write(path.join(OUT, 'crawl-log.txt'), log.join('\n') + '\n');

  await browser.close();
  say(`Done. ${pages.length} pages, ${failures.length} failures, ${brokenLinks.length} broken links. See ${path.join(OUT, 'MIGRATION-REPORT.md')}`);
})().catch((e) => { console.error(e); process.exit(1); });
