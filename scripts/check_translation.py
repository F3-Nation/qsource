#!/usr/bin/env python3
"""Check that the Spanish pages match the English ones in shape.

    python3 scripts/check_translation.py            # every page
    python3 scripts/check_translation.py queen m    # some pages

For each content/qsource-es/<page>.md it compares with content/qsource/<page>.md:
the same front-matter keys and ref, the same number of headings at each level,
list items and paragraphs, the same pictures, and the same links (a link to a
page of this site, /queen/, becomes /es/queen/ in Spanish). It prints the
differences and exits with 1 if there are any.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EN = os.path.join(ROOT, "content", "qsource")
ES = os.path.join(ROOT, "content", "qsource-es")


def split(path):
    text = open(path, encoding="utf-8").read()
    _, fm, body = text.split("---\n", 2)
    meta = dict(line.split(":", 1) for line in fm.strip().splitlines())
    return {k.strip(): v.strip() for k, v in meta.items()}, body


def shape(body):
    heads = [len(m) for m in re.findall(r"^(#{1,6})\s", body, re.M)]
    items = len(re.findall(r"^\s*(?:-|\*|\d+\.)\s+\S", body, re.M))
    paras = len([p for p in re.split(r"\n\s*\n", body.strip()) if p.strip()])
    imgs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", body)
    links = re.findall(r"(?<!!)\[(?:[^\[\]]|\\\[|\\\])*\]\(([^)\s]+)", body)
    return heads, items, paras, imgs, links


def es_link(url):
    return "/es" + url if url.startswith("/") and not url.startswith("/assets/") else url


def check(slug):
    problems = []
    en_path, es_path = os.path.join(EN, slug + ".md"), os.path.join(ES, slug + ".md")
    if not os.path.exists(es_path):
        return [f"{slug}: no Spanish page"]
    en_meta, en_body = split(en_path)
    es_meta, es_body = split(es_path)
    if set(en_meta) != set(es_meta):
        problems.append(f"front matter keys differ: {sorted(en_meta)} vs {sorted(es_meta)}")
    if en_meta.get("ref") != es_meta.get("ref"):
        problems.append(f'ref differs: {en_meta.get("ref")} vs {es_meta.get("ref")}')
    eh, ei, ep, eimg, elink = shape(en_body)
    sh, si, sp, simg, slink = shape(es_body)
    if eh != sh:
        problems.append(f"headings differ: {eh} vs {sh}")
    if ei != si:
        problems.append(f"list items: {ei} vs {si}")
    if ep != sp:
        problems.append(f"paragraphs/blocks: {ep} vs {sp}")
    if eimg != simg:
        problems.append(f"pictures differ: {eimg} vs {simg}")
    if [es_link(u) for u in elink] != slink:
        problems.append(f"links differ: {[es_link(u) for u in elink]} vs {slink}")
    if "Additional Study Materials" in en_body and "Materiales de estudio adicionales" not in es_body:
        problems.append('"Additional Study Materials" heading must be "Materiales de estudio adicionales"')
    return [f"{slug}: {p}" for p in problems]


def main():
    slugs = sys.argv[1:] or sorted(f[:-3] for f in os.listdir(EN) if f.endswith(".md"))
    problems = [p for s in slugs for p in check(s)]
    print("\n".join(problems) if problems else f"OK: {len(slugs)} page(s) match")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
