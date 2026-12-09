#!/usr/bin/env python3
"""One-time import: archive/f3nation-qsource -> content/qsource + assets/qsource.

    python3 scripts/import_f3nation.py

Takes the Markdown made from the f3nation.com QSource pages (see
archive/README.md) and writes one editable page file per QSource page to
content/qsource/<slug>.md, plus the images those pages use to
assets/qsource/. The wording is copied untouched; only the page title lines
move into the file's header, and image paths are pointed at assets/qsource/.

Running it again overwrites content/qsource/, so only do that to start over
from the archive (edits made since would be lost).
"""
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = os.path.join(ROOT, "archive", "f3nation-qsource")
CONTENT = os.path.join(ROOT, "content", "qsource")
ASSETS = os.path.join(ROOT, "assets", "qsource")

SECTION_SLUGS = {"Overview": "", "Foundations": "foundations", "Get Right": "get-right",
                 "Live Right": "live-right", "Lead Right": "lead-right", "Leave Right": "leave-right"}


def main():
    index = json.load(open(os.path.join(ARCHIVE, "index.json"), encoding="utf-8"))
    os.makedirs(CONTENT, exist_ok=True)
    os.makedirs(ASSETS, exist_ok=True)
    used_media = set()
    for p in index["pages"]:
        text = open(os.path.join(ARCHIVE, p["markdown_file"]), encoding="utf-8").read()
        body = text.split("---\n", 2)[2]
        # Leading "# " lines are the page title (and subtitle) in the source.
        lines = body.lstrip("\n").split("\n")
        heads = []
        while lines and (lines[0].startswith("# ") or not lines[0].strip()):
            if lines[0].startswith("# "):
                heads.append(lines[0][2:].strip())
            lines.pop(0)
        body = "\n".join(lines).strip() + "\n"

        def media(m):
            name = m.group(1)
            used_media.add(name)
            return f"(/assets/qsource/{name})"
        body = re.sub(r"\(\.\./media/([^)\s]+)\)", media, body)

        slug = re.sub(r"[^a-z0-9]+", "-", p["original_url"].rstrip("/").rsplit("/", 1)[-1].lower()).strip("-")
        if p["original_url"].rstrip("/").endswith("/q-source"):
            slug = "q-source"
        # A title split over two lines ("ACCOUNTABILITY." / "TEAM (Q4.8)")
        # is whole in the page title; drop its second half from the subtitle.
        squash = lambda t: re.sub(r"[^A-Z0-9]", "", t.upper())
        if len(heads) > 1 and squash(heads[0] + heads[1]) == squash(p["title"]):
            heads = [p["title"]] + heads[2:]
        meta = {
            "title": p["title"],
            "subtitle": " ".join(heads[1:]) or (p.get("subtitle") or ""),
            "ref": p["qsource_ref"] or "",
            "section": p["section"],
            "original_url": p["original_url"],
        }
        fm = "---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in meta.items()) + "---\n\n"
        with open(os.path.join(CONTENT, slug + ".md"), "w", encoding="utf-8") as f:
            f.write(fm + body)
    for name in sorted(used_media):
        shutil.copy2(os.path.join(ARCHIVE, "media", name), os.path.join(ASSETS, name))
    print(f"wrote {len(index['pages'])} pages and {len(used_media)} images")


if __name__ == "__main__":
    main()
