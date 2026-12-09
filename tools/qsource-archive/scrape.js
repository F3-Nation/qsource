#!/usr/bin/env node
/*
 * QSource archiver: makes a portable copy of the QSource pages on f3nation.com
 * (a Genie Rocket / HighLevel site) before that site is switched off.
 *
 * For every QSource page listed in the QSource navigation it saves:
 *   - the fully rendered HTML (as the browser sees it, after scripts run)
 *   - a Markdown version of the page's QSource content, text kept verbatim
 *   - every image, audio and document file the page uses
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
 *     --max-pages <n>       safety limit (default 300)
 *     --delay <ms>          pause between pages (default 1500)
 *     --no-link-check       skip checking that every hyperlink still works
 *     --from-files <dir>    instead of crawling, archive pages already saved
 *                           from a browser (Ctrl+S, "Webpage, Complete") in
 *                           <dir>; no network access to f3nation.com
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
const MAX_PAGES = parseInt(opt('max-pages', '300'), 10);
const DELAY = parseInt(opt('delay', '1500'), 10);
const LINK_CHECK = !argv.includes('--no-link-check') && !opt('from-files', null);
const FROM_FILES = opt('from-files', null);
const SITE_HOST = new URL(START).host.replace(/^www\./, '');

// The five sections. A page goes in the first one its reference number or,
// failing that, its menu group / URL / title matches.
// QSource numbering: F = Foundations, Q1 = Get Right, Q2 = Live Right,
// Q3 = Lead Right, Q4 = Leave Right.
const SECTIONS = [
  { dir: '01-foundations', name: 'Foundations', ref: /^F/i, words: /^foundations?\b|\/foundations?\b/i },
  { dir: '02-get-right', name: 'Get Right', ref: /^Q1/i, words: /get[\s-]?right/i },
  { dir: '03-live-right', name: 'Live Right', ref: /^Q2/i, words: /live[\s-]?right/i },
  { dir: '04-lead-right', name: 'Lead Right', ref: /^Q3/i, words: /lead[\s-]?right/i },
  { dir: '05-leave-right', name: 'Leave Right', ref: /^Q4/i, words: /leave[\s-]?right/i },
];
const OTHER = { dir: '00-overview', name: 'Overview' };

// Reference numbers as the site writes them in titles: "QUEEN (Q1.3)",
// "DISRUPTION (F1)". Bare forms are a fallback ("F3" alone is the brand name,
// so a bare Foundations number needs a dot: "F.3").
const REF_PAREN = /\((Q[1-4](?:\.\d+){0,2}|F\.?\d+(?:\.\d+)?)\)/i;
const REF_BARE = /\b(Q[1-4](?:\.\d+){1,2}|F\.\d+)\b/;
const findRef = (...texts) => {
  for (const t of texts) { const m = t && t.match(REF_PAREN); if (m) return m[1].toUpperCase(); }
  for (const t of texts) { const m = t && t.match(REF_BARE); if (m) return m[1].toUpperCase(); }
  return null;
};

// Every page in the QSource menu as of Dec 2026 (taken from saved copies of
// /queen and /lizard-building). The crawl starts from these, so it does not
// depend on finding the menu; pages it finds in the menu are added too.
const KNOWN_PAGES = [
  'q-source', 'q-source-index',
  'disruption', 'language', 'group', 'ldp', 'preparedness',
  'get-right', 'drp', 'king', 'queen', 'jester', 'm', 'shorties', 'shield-lock', 'whetstone', 'mammon', 'prayer', 'study', 'meeting',
  'live-right', 'impact', 'influence', 'missionality', 'pht', 'accountability', 'correction', 'targeting',
  'lead-right-q3', 'shared-leadership', 'mutual-competence', 'trust', 'vision', 'articulation', 'persuasion', 'exhortation', 'candor', 'commitment', 'consistency', 'contentment', 'courage',
  'leave-right', 'sua', 'schooling', 'apprenticeship', 'opp', 'failure', 'team-development', 'equip', 'accountability-team', 'missionality-team', 'lizard-building',
];

const MEDIA_EXT = /\.(png|jpe?g|gif|webp|svg|avif|bmp|ico|mp3|m4a|wav|ogg|aac|mp4|m4v|webm|mov|pdf|docx?|pptx?|xlsx?|zip|epub)(\?|#|$)/i;
const PODCAST = /(soundcloud|podcasts\.apple|spotify|anchor\.fm|podbean|buzzsprout|libsyn|simplecast|captivate|transistor\.fm|megaphone|stitcher|overcast|pocketcasts|youtube\.com|youtu\.be|vimeo)/i;

// ---------- helpers ----------
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const mkdirp = (d) => fs.mkdirSync(d, { recursive: true });
const write = (f, data) => { mkdirp(path.dirname(f)); fs.writeFileSync(f, data); };
const sha = (s) => crypto.createHash('sha1').update(s).digest('hex').slice(0, 10);
const isSite = (u) => { try { return new URL(u).host.replace(/^www\./, '') === SITE_HOST; } catch { return false; } };

function normalize(u, base) {
  try {
    const x = new URL(u, base);
    x.hash = '';
    if (isSite(x.href)) x.host = SITE_HOST; // www.f3nation.com == f3nation.com
    if (x.pathname.length > 1) x.pathname = x.pathname.replace(/\/+$/, '');
    if (isSite(x.href)) x.pathname = x.pathname.toLowerCase();
    return x.toString();
  } catch { return null; }
}
function slugFromUrl(u) {
  const parts = new URL(u).pathname.split('/').filter(Boolean);
  const p = parts.length ? parts[parts.length - 1] : 'index';
  return p.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '').toLowerCase().slice(0, 100) || 'index';
}
function sectionFor({ ref, url, title, navGroup }) {
  if (ref) for (const s of SECTIONS) if (s.ref.test(ref)) return s;
  for (const text of [navGroup, new URL(url).pathname, title]) {
    if (!text) continue;
    for (const s of SECTIONS) if (s.words.test(text)) return s;
  }
  return OTHER;
}

// ---------- in-page extraction (runs in the browser) ----------
function extractInPage() {
  const abs = (u) => { try { return new URL(u, document.baseURI).href; } catch { return null; } };
  const text = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');
  const refLike = /\((Q[1-4][.\d]*|F\.?\d+)\)/i;

  // --- QSource navigation: the menu whose items carry (F1)/(Q1.3) refs.
  const qnav = [];
  for (const menu of document.querySelectorAll('ul.nav-menu, nav ul, [class*="menu"] > ul')) {
    const links = [...menu.querySelectorAll('a[href]')];
    if (links.filter((a) => refLike.test(text(a))).length < 5) continue;
    for (const a of links) {
      const top = a.closest('li.nav-menu-item, ul.nav-menu > li, nav ul > li');
      const groupA = top && top.querySelector(':scope > a');
      if ((a.getAttribute('href') || '').includes('#')) continue; // menu headings that only open a submenu
      qnav.push({ href: abs(a.getAttribute('href')), text: text(a), group: groupA && groupA !== a ? text(groupA) : text(a) });
    }
    break;
  }

  // --- Content: HighLevel pages are a stack of sections. Keep the ones that
  // are not the site header, QSource menu, signup form or footer.
  const root = document.querySelector('#preview-container') || document.body;
  let sections = [...root.querySelectorAll('[id^="section-"]')].filter((s) => !s.parentElement.closest('[id^="section-"]'));
  const dropped = [];
  const keep = sections.filter((s) => {
    const t = text(s);
    const links = s.querySelectorAll('a[href]').length;
    const navLike = links >= 8 && t.length / links < 12; // a menu: many links, little text
    const isFooter = /all rights reserved/i.test(t) || s.querySelector('form, input[type="email"]');
    const isQnav = [...s.querySelectorAll('a')].filter((a) => refLike.test(text(a))).length >= 5;
    const empty = t.length === 0 && !s.querySelector('img, iframe, video, audio');
    if (navLike || isFooter || isQnav || empty) { dropped.push(s.id); return false; }
    return true;
  });
  let mainHtml, mainText, mainEls;
  if (keep.length) {
    mainEls = keep;
    mainHtml = keep.map((s) => s.outerHTML).join('\n');
    mainText = keep.map((s) => s.innerText).join('\n\n');
  } else {
    // Not a HighLevel page: fall back to the usual containers.
    const el = document.querySelector('main article, article, main, [role="main"]') || document.body;
    mainEls = [el]; mainHtml = el.outerHTML; mainText = el.innerText;
  }
  const inMain = (n) => mainEls.some((m) => m.contains(n));

  const allLinks = [...document.querySelectorAll('a[href]')].map((a) => ({
    href: abs(a.getAttribute('href')), text: text(a), inMain: inMain(a),
  }));

  // Media used by the content (site-wide logos/icons are left out on purpose).
  const media = new Set();
  const add = (u) => { const x = u && abs(u.trim()); if (x && /^(https?|file):/.test(x)) media.add(x); };
  for (const m of mainEls) {
    m.querySelectorAll('img').forEach((i) => {
      add(i.getAttribute('src'));
      ['data-src', 'data-lazy-src', 'data-original'].forEach((k) => add(i.getAttribute(k)));
    });
    m.querySelectorAll('source[src], audio[src], video[src], video[poster], embed[src], object[data]').forEach((e) => {
      add(e.getAttribute('src')); add(e.getAttribute('poster')); add(e.getAttribute('data'));
    });
    m.querySelectorAll('[style*="url("]').forEach((e) => {
      for (const x of e.getAttribute('style').matchAll(/url\(\s*['"]?([^'")]+)['"]?\s*\)/g)) add(x[1]);
    });
    m.querySelectorAll('a[href]').forEach((a) => { const h = a.getAttribute('href'); if (/\.(png|jpe?g|gif|webp|svg|mp3|m4a|wav|mp4|pdf|docx?|pptx?|epub)(\?|#|$)/i.test(h)) add(h); });
  }
  const iframes = [...document.querySelectorAll('iframe')].filter(inMain).map((f) => ({ src: abs(f.getAttribute('src') || ''), title: f.title || '' }));

  const h1s = [...document.querySelectorAll('h1')].filter(inMain).map(text);
  const headings = mainEls.flatMap((m) => [...m.querySelectorAll('h1,h2,h3,h4,h5,h6')].map((h) => ({ level: +h.tagName[1], text: text(h) })));
  // "saved from url" comment left by browsers' Save Page As.
  const saved = (document.documentElement.outerHTML.match(/saved from url=\(\d+\)(\S+)/) || [])[1]
    || [...document.childNodes].filter((n) => n.nodeType === 8).map((n) => (n.textContent.match(/saved from url=\(\d+\)(\S+)/) || [])[1]).find(Boolean) || null;

  // A long title can be split over two headings ("ACCOUNTABILITY." /
  // "TEAM (Q4.8)"); the browser tab title has it whole.
  let title = h1s[0] || document.title, subtitle = h1s[1] || '';
  if (!refLike.test(title) && refLike.test(document.title) && h1s.length > 1 && refLike.test(h1s[1])) {
    title = document.title.trim(); subtitle = h1s[2] || '';
  }
  return {
    title, subtitle,
    docTitle: document.title,
    canonical: document.querySelector('link[rel="canonical"]')?.href || '',
    savedFrom: saved,
    mainHtml, mainText,
    sectionsKept: keep.map((s) => s.id), sectionsDropped: dropped,
    headings, qnav, allLinks, media: [...media], iframes,
  };
}

// ---------- Markdown ----------
function makeTurndown(baseUrl, mediaMap) {
  const td = new TurndownService({ headingStyle: 'atx', codeBlockStyle: 'fenced', bulletListMarker: '-', emDelimiter: '*' });
  td.use(gfm);
  td.remove(['script', 'style', 'noscript', 'template', 'button', 'form']);
  const absu = (u) => { try { return new URL(u, baseUrl).href; } catch { return u; } };
  // HighLevel wraps every heading in <strong>; a heading is already bold.
  td.addRule('plainHeadings', {
    filter: ['h1', 'h2', 'h3', 'h4', 'h5', 'h6'],
    replacement: (_c, node) => {
      const t = node.textContent.replace(/\s+/g, ' ').trim();
      return t ? `\n\n${'#'.repeat(+node.nodeName[1])} ${t}\n\n` : '';
    },
  });
  td.addRule('localImages', {
    filter: 'img',
    replacement: (_c, node) => {
      const src = node.getAttribute('src') || node.getAttribute('data-src') || '';
      if (!src) return '';
      const alt = (node.getAttribute('alt') || '').replace(/\n/g, ' ');
      // A saved page's "_files/" image that was not uploaded with it: keep
      // the saved path so it is clear which file is missing.
      const fallback = /^(\.\/|[^:/]+_files\/)/.test(src) ? src : absu(src);
      return `![${alt}](${mediaMap(src) || fallback})`;
    },
  });
  td.addRule('absoluteLinks', {
    filter: (node) => node.nodeName === 'A' && node.getAttribute('href'),
    replacement: (content, node) => {
      const u = absu(node.getAttribute('href'));
      const local = MEDIA_EXT.test(u) ? mediaMap(u) : null;
      return content.trim() ? `[${content}](${local || u})` : '';
    },
  });
  td.addRule('embeds', {
    filter: ['iframe', 'audio', 'video'],
    replacement: (_c, node) => {
      const src = node.getAttribute('src') || node.querySelector?.('source')?.getAttribute('src') || '';
      if (!src || src.startsWith('./') || src.startsWith('file:')) return ''; // saved-page placeholder; the credit link next to it is kept
      let label = node.getAttribute('title') || 'Embedded player';
      let link = absu(src);
      // SoundCloud players: link to the track itself.
      const sc = link.match(/[?&]url=([^&]+)/);
      if (/w\.soundcloud\.com\/player/.test(link) && sc) { link = decodeURIComponent(sc[1]); label = 'SoundCloud player'; }
      return `\n\n[${label}](${link})\n\n`;
    },
  });
  return td;
}

// ---------- page loading ----------
// Cloudflare shows a check page first, then reloads the real page a moment
// after the check passes. So: open each page in a fresh tab (a late reload
// can't disturb the next page), wait until the real page is on screen and
// has stopped changing, and retry if a reload still cuts in.
async function settled(page, url) {
  const want = new URL(url).pathname.replace(/\/+$/, '').toLowerCase() || '/';
  const limit = Date.now() + (HEADED ? 300000 : 90000);
  let told = false, lastKey = '', stableSince = 0;
  while (Date.now() < limit) {
    const t = (await page.title().catch(() => '')) || '';
    const here = (() => { try { return new URL(page.url()).pathname.replace(/\/+$/, '').toLowerCase() || '/'; } catch { return ''; } })();
    const challenged = /just a moment|attention required|verify you are human|security check/i.test(t)
      || !!(await page.$('#challenge-form, #cf-challenge-running, iframe[src*="challenges.cloudflare.com"]').catch(() => null));
    const ready = !challenged && here === want
      && !!(await page.$('#preview-container, main, h1').catch(() => null));
    if (challenged && !told) {
      told = true;
      console.log('  Cloudflare check showing.' + (HEADED ? ' Tick the box in the browser window if asked.' : ' If it never clears, run again with --headed.'));
    }
    const key = `${ready}|${here}|${t}`;
    if (key !== lastKey) { lastKey = key; stableSince = Date.now(); }
    if (ready && Date.now() - stableSince >= 2500) return true;
    await sleep(500);
  }
  return false;
}

async function loadLive(context, url) {
  let lastErr;
  for (let attempt = 1; attempt <= 3; attempt++) {
    const page = await context.newPage();
    try {
      const resp = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch((e) => {
        if (/interrupted by another navigation|ERR_ABORTED/i.test(e.message)) return null; // the check reloading; keep waiting
        throw e;
      });
      if (!(await settled(page, url))) throw new Error('page did not finish loading (Cloudflare check not cleared?)');
      await page.waitForLoadState('networkidle', { timeout: 20000 }).catch(() => {});
      await page.evaluate(async () => { // trigger lazy images
        for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); }
        window.scrollTo(0, 0);
      });
      await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {});
      const html = await page.content();
      const data = await page.evaluate(extractInPage);
      // After a Cloudflare check the first response is the check page (403);
      // what matters is the page that ended up loaded.
      let status = resp ? resp.status() : 200;
      if (status === 403 || status === 503) status = 200;
      if (/page not found|^404\b/i.test(data.docTitle)) status = 404;
      const finalUrl = normalize(page.url());
      await page.close();
      return { status, finalUrl, html, data };
    } catch (e) {
      lastErr = e;
      await page.close().catch(() => {});
      if (!/context was destroyed|interrupted by another navigation|navigat/i.test(String(e.message))) break;
      console.log(`  page changed while reading it; retrying (${attempt}/3)`);
      await sleep(2000);
    }
  }
  throw lastErr;
}

// ---------- main ----------
(async () => {
  mkdirp(OUT);
  const startedAt = new Date().toISOString();
  const log = [];
  const say = (m) => { console.log(m); log.push(m); };

  const browser = await chromium.launch({ headless: !HEADED });
  const context = await browser.newContext({ viewport: { width: 1366, height: 900 } });
  const pages = [];
  const failures = [];
  const navEntries = new Map(); // url -> {text, group}
  const linkUses = new Map(); // url -> [{fromPage, text}]
  const recordLinks = (from, data) => {
    for (const l of data.allLinks) {
      const u = normalize(l.href);
      if (!u || !/^https?:/.test(u) || !l.inMain) continue; // check links in the content, not the site menus
      if (!linkUses.has(u)) linkUses.set(u, []);
      linkUses.get(u).push({ fromPage: from, text: l.text });
    }
  };
  const recordNav = (data, from) => {
    for (const n of data.qnav) {
      const u = normalize(n.href);
      if (!u || !isSite(u)) continue;
      if (!navEntries.has(u)) navEntries.set(u, { text: n.text, group: n.group, foundOn: from });
    }
  };

  if (FROM_FILES) {
    // ---- archive pages saved by hand ----
    await context.route('**/*', (r) => (r.request().url().startsWith('file:') ? r.continue() : r.abort()));
    const page = await context.newPage();
    const dir = path.resolve(FROM_FILES);
    const files = fs.readdirSync(dir).filter((f) => /\.html?$/i.test(f)).sort();
    for (const f of files) {
      const file = path.join(dir, f);
      say(`[file] ${f}`);
      await page.goto('file://' + file, { waitUntil: 'domcontentloaded' });
      const data = await page.evaluate(extractInPage);
      const url = normalize(data.savedFrom || data.canonical || '') || null;
      if (!url) { failures.push({ type: 'page', url: f, error: 'no original URL in the saved file ("saved from url" comment missing)' }); }
      const html = fs.readFileSync(file);
      recordNav(data, url || f);
      recordLinks(url || f, data);
      pages.push({ url: url || 'file:' + f, finalUrl: url || 'file:' + f, status: 200, html, data, sourceFile: f });
    }
  } else {
    // ---- crawl: start page, then every page in the QSource menu ----
    const origin = new URL(START).origin;
    const queue = [...new Set([normalize(START), ...KNOWN_PAGES.map((p) => normalize(origin + '/' + p))])];
    const seen = new Set(queue);
    const enqueue = (u) => { if (u && isSite(u) && !seen.has(u)) { seen.add(u); queue.push(u); } };
    while (queue.length && pages.length < MAX_PAGES) {
      const url = queue.shift();
      say(`[${pages.length + 1}] ${url}`);
      let st;
      try { st = await loadLive(context, url); } catch (e) {
        failures.push({ type: 'page', url, error: String(e.message || e).split('\n')[0] });
        say(`  FAILED: ${e.message}`); continue;
      }
      if (st.status >= 400) { failures.push({ type: 'page', url, status: st.status }); say(`  FAILED: HTTP ${st.status}`); continue; }
      const { html, data } = st;
      recordNav(data, url);
      recordLinks(url, data);
      // Follow: QSource menu items, and on the index/list pages any link to
      // a page whose text carries a QSource reference.
      for (const n of data.qnav) enqueue(normalize(n.href));
      if (/q-?source/i.test(new URL(url).pathname)) {
        for (const l of data.allLinks) if (l.inMain && /\((Q[1-4][.\d]*|F\.?\d+)\)/i.test(l.text)) enqueue(normalize(l.href));
        for (const l of data.allLinks) if (/q-?source/i.test(l.href || '') && isSite(l.href)) enqueue(normalize(l.href));
      }
      pages.push({ url, finalUrl: st.finalUrl, status: st.status, html, data });
      await sleep(DELAY);
    }
    if (queue.length) say(`Stopped at --max-pages ${MAX_PAGES}; ${queue.length} QSource URLs not visited.`);
  }

  // ---------- media ----------
  const mediaIndex = new Map(); // remote/local url -> {local, ...}
  const allMedia = new Set(pages.flatMap((p) => p.data.media));
  say(`Saving ${allMedia.size} media files...`);
  for (const u of allMedia) {
    const pth = decodeURIComponent(new URL(u).pathname);
    const ext = (pth.match(/\.[a-z0-9]{2,5}$/i) || [''])[0].toLowerCase();
    const base = path.basename(pth, ext).replace(/[^a-z0-9._-]+/gi, '-').slice(0, 60) || 'file';
    let local = `media/${base}-${sha(u)}${ext}`;
    try {
      let body, info = {};
      if (u.startsWith('file:')) {
        body = fs.readFileSync(pth);
      } else {
        const r = await context.request.get(u, { timeout: 60000 });
        if (!r.ok()) { mediaIndex.set(u, { local: null, status: r.status() }); failures.push({ type: 'media', url: u, status: r.status() }); continue; }
        body = await r.body();
        info = { status: r.status(), contentType: r.headers()['content-type'] || '' };
        if (!ext) {
          const g = { 'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp', 'image/gif': '.gif', 'image/svg+xml': '.svg', 'audio/mpeg': '.mp3', 'application/pdf': '.pdf' }[info.contentType.split(';')[0]];
          if (g) local += g;
        }
      }
      write(path.join(OUT, local), body);
      mediaIndex.set(u, { local, bytes: body.length, ...info });
    } catch (e) {
      mediaIndex.set(u, { local: null, error: String(e.message || e).split('\n')[0] });
      failures.push({ type: 'media', url: u, error: String(e.message || e).split('\n')[0] });
    }
  }

  // ---------- write pages ----------
  const index = [];
  const usedNames = new Set();
  for (const p of pages) {
    const d = p.data;
    const ne = navEntries.get(p.finalUrl) || navEntries.get(p.url) || {};
    const ref = findRef(d.title, ne.text, d.docTitle);
    const sec = sectionFor({ ref, url: p.finalUrl.startsWith('file:') ? 'http://x/' : p.finalUrl, title: d.title, navGroup: ne.group });
    let name = p.finalUrl.startsWith('file:') ? slugFromUrl('http://x/' + p.sourceFile.replace(/\.html?$/i, '')) : slugFromUrl(p.finalUrl);
    if (ref) name = ref.toLowerCase().replace(/\./g, '-') + '-' + name;
    while (usedNames.has(sec.dir + '/' + name)) name += '-' + sha(p.finalUrl).slice(0, 4);
    usedNames.add(sec.dir + '/' + name);

    const dir = path.join(OUT, sec.dir);
    const rel = (f) => path.relative(dir, path.join(OUT, f)).split(path.sep).join('/');
    const base = p.sourceFile ? 'file://' + path.join(path.resolve(FROM_FILES), p.sourceFile) : p.finalUrl;
    const mediaMap = (src) => {
      let u; try { u = new URL(src, base).href; } catch { return null; }
      const m = mediaIndex.get(u);
      return m && m.local ? rel(m.local) : null;
    };

    write(path.join(dir, name + '.html'), p.html);

    // Links in the content are resolved against the original page URL.
    const td = makeTurndown(p.finalUrl.startsWith('file:') ? base : p.finalUrl, mediaMap);
    const md = td.turndown(d.mainHtml).replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
    const fm = [
      '---',
      `title: ${JSON.stringify(d.title)}`,
      d.subtitle ? `subtitle: ${JSON.stringify(d.subtitle)}` : null,
      `qsource_ref: ${JSON.stringify(ref || '')}`,
      `section: ${JSON.stringify(sec.name)}`,
      `original_url: ${JSON.stringify(p.finalUrl)}`,
      p.finalUrl !== p.url ? `requested_url: ${JSON.stringify(p.url)}` : null,
      p.sourceFile ? `archived_from_file: ${JSON.stringify(p.sourceFile)}` : null,
      `archived_at: ${JSON.stringify(startedAt)}`,
      '---',
      '',
    ].filter((x) => x !== null).join('\n');
    write(path.join(dir, name + '.md'), fm + md + '\n');

    const has = (re) => d.headings.some((h) => re.test(h.text));
    const podcastLinks = [...new Set(d.allLinks.filter((l) => l.inMain && PODCAST.test(l.href || '')).map((l) => l.href)
      .concat(d.iframes.filter((f) => PODCAST.test(f.src)).map((f) => f.src)))];
    const upd = (d.mainText.match(/updated:\s*([0-9.\-\/]+)/i) || [])[1] || null;
    index.push({
      title: d.title,
      subtitle: d.subtitle || null,
      qsource_ref: ref,
      section: sec.name,
      original_url: p.finalUrl,
      requested_url: p.url !== p.finalUrl ? p.url : undefined,
      nav_label: ne.text || null,
      nav_group: ne.group || null,
      updated: upd,
      html_file: `${sec.dir}/${name}.html`,
      markdown_file: `${sec.dir}/${name}.md`,
      source_file: p.sourceFile,
      media_files: d.media.map((u) => mediaIndex.get(u)?.local).filter(Boolean),
      has_socratic: has(/socratic/i),
      has_spur: has(/\bspurs?\b/i),
      has_podcasts_heading: has(/podcast/i),
      podcast_links: podcastLinks,
      word_count: (d.mainText.match(/\S+/g) || []).length,
      sections_kept: d.sectionsKept,
    });
  }

  // ---------- link check ----------
  const brokenLinks = [];
  if (LINK_CHECK) {
    const visited = new Map(pages.map((p) => [p.url, p.status]));
    const toCheck = [...linkUses.keys()].filter((u) => !visited.has(u) && !mediaIndex.has(u));
    say(`Checking ${toCheck.length} hyperlinks...`);
    for (const u of toCheck) {
      let status = 0, error = null;
      try {
        let r = await context.request.fetch(u, { method: 'HEAD', timeout: 20000, maxRedirects: 10 });
        if ([403, 405, 501].includes(r.status())) r = await context.request.get(u, { timeout: 20000, maxRedirects: 10 });
        status = r.status();
      } catch (e) { error = String(e.message || e).split('\n')[0]; }
      if (error || status >= 400) brokenLinks.push({ url: u, status: status || null, error, used_on: linkUses.get(u) });
      await sleep(200);
    }
  }

  // ---------- completeness ----------
  const captured = new Set(pages.flatMap((p) => [p.url, p.finalUrl]));
  const missingNav = [...navEntries.entries()].filter(([u]) => !captured.has(u)).map(([u, v]) => ({ url: u, ...v }));

  // ---------- index + report ----------
  const order = [...SECTIONS, OTHER].map((s) => s.name);
  const refKey = (r) => (r || '~').replace(/^F/, 'Q0.').split(/[.Q]/).filter(Boolean).map((n) => n.padStart(3, '0')).join('.');
  index.sort((a, b) => (order.indexOf(a.section) - order.indexOf(b.section)) || refKey(a.qsource_ref).localeCompare(refKey(b.qsource_ref)) || a.title.localeCompare(b.title));
  write(path.join(OUT, 'index.json'), JSON.stringify({
    source: FROM_FILES ? `saved files in ${FROM_FILES}` : START,
    archived_at: startedAt,
    page_count: index.length,
    qsource_menu_count: navEntries.size,
    sections: [...SECTIONS, OTHER].map((s) => ({ name: s.name, folder: s.dir, pages: index.filter((i) => i.section === s.name).length })),
    pages: index,
    qsource_menu: Object.fromEntries(navEntries),
    media: Object.fromEntries(mediaIndex),
  }, null, 2));

  const lines = [];
  const L = (s = '') => lines.push(s);
  L('# QSource migration report'); L();
  L(`- Source: ${FROM_FILES ? 'pages saved by hand (' + FROM_FILES + ')' : START}`); L(`- Archived: ${startedAt}`);
  L(`- Pages captured: ${pages.length} (QSource menu lists ${navEntries.size} pages)`);
  L(`- Media files: ${[...mediaIndex.values()].filter((m) => m.local).length} saved, ${[...mediaIndex.values()].filter((m) => !m.local).length} failed`);
  L(`- Hyperlinks in content checked: ${LINK_CHECK ? linkUses.size : 'skipped'}; broken: ${LINK_CHECK ? brokenLinks.length : 'n/a'}`); L();
  L('## Pages by section'); L();
  for (const s of [...SECTIONS, OTHER]) {
    const ps = index.filter((i) => i.section === s.name);
    L(`### ${s.name} (${ps.length})`); L();
    if (!ps.length) { L('No pages captured for this section.'); L(); continue; }
    L('| Ref | Title | Words | Socratic | Spur | Podcasts | Updated | File |'); L('|---|---|---|---|---|---|---|---|');
    for (const p of ps) L(`| ${p.qsource_ref || ''} | [${p.title.replace(/\|/g, '\\|')}](${p.original_url}) | ${p.word_count} | ${p.has_socratic ? 'yes' : '—'} | ${p.has_spur ? 'yes' : '—'} | ${p.podcast_links.length || '—'} | ${p.updated || ''} | ${p.markdown_file} |`);
    L();
  }
  L('## Possible missing content'); L();
  const qpoints = index.filter((p) => p.qsource_ref);
  const issues = [
    ...missingNav.map((m) => `- In the QSource menu but not captured: ${m.url} ("${m.text}")`),
    ...qpoints.filter((p) => p.word_count < 150).map((p) => `- Very little text (${p.word_count} words): ${p.original_url}`),
    ...qpoints.filter((p) => !p.has_socratic).map((p) => `- No Socratic heading found: ${p.original_url}`),
    ...qpoints.filter((p) => !p.has_spur).map((p) => `- No Spur heading found: ${p.original_url}`),
    ...index.filter((p) => p.has_podcasts_heading && !p.podcast_links.length).map((p) => `- Podcasts heading but no podcast link found: ${p.original_url}`),
  ];
  lines.push(...(issues.length ? issues : ['None detected.'])); L();
  L('## Failed downloads'); L();
  lines.push(...(failures.length ? failures.map((f) => `- ${f.type}: ${f.url} — ${f.status ? 'HTTP ' + f.status : f.error}`) : ['None.'])); L();
  L('## Broken links'); L();
  if (!LINK_CHECK) L(FROM_FILES ? 'Not checked when archiving saved files.' : 'Link check skipped (--no-link-check).');
  else if (!brokenLinks.length) L('None.');
  else for (const b of brokenLinks) L(`- ${b.url} — ${b.status ? 'HTTP ' + b.status : b.error}; used on ${[...new Set(b.used_on.map((x) => x.fromPage))].join(', ')}`);
  L(); L('Note: some sites (social media, podcast apps) answer automated checks with 403/429 even when the link works in a browser. Check those by hand before treating them as broken.');
  write(path.join(OUT, 'MIGRATION-REPORT.md'), lines.join('\n') + '\n');
  write(path.join(OUT, 'crawl-log.txt'), log.join('\n') + '\n');

  await browser.close();
  for (const f of failures) say(`  failed: ${f.type} ${f.url} ${f.status ? 'HTTP ' + f.status : f.error}`);
  say(`Done. ${pages.length} pages, ${failures.length} failures${LINK_CHECK ? ', ' + brokenLinks.length + ' broken links' : ''}. See ${path.join(OUT, 'MIGRATION-REPORT.md')}`);
})().catch((e) => { console.error(e); process.exit(1); });
