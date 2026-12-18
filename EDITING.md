# Editing the QSource site

You can do everything below in a web browser on github.com. You don't need to
install anything. After every change, GitHub rebuilds the site for you.

> **Before changing any QSource text:** only the current version
> (`content/qsource/`) can be edited, and wording changes there should be
> approved ones. The 2017 Handbook and 2018 Manual (`content/*.json`) are kept
> exactly as written, typos included: don't change them.

## How a change goes live

1. Make the change on GitHub (steps below).
2. When GitHub asks how to save, choose **"Create a new branch… and start a
   pull request"**, then click **Propose changes** and **Create pull request**.
3. After a minute or two a comment appears on the pull request with a
   **preview link**. Open it and check your change.
4. If it looks right, click **Merge pull request**. The live site
   (https://qsource.f3nation.com) updates in about two minutes.

If anything looks wrong, close the pull request without merging. The live
site is not affected.

## Fix a word or sentence

Each page has its own file in the `content/qsource` folder, named after the
page's address: `queen.md` is https://qsource.f3nation.com/queen/,
`get-right.md` is the Get Right page, `q-source.md` is the introduction on
the home page.

1. Open the file on GitHub and click the **pencil** icon (Edit).
2. Press **Ctrl+F** (**Cmd+F** on a Mac) and search for a few words near the
   change.
3. Change only the words. Leave the symbols alone: `#` at the start of a line
   makes a heading, `-` a list item, `**…**` bold, and `[text](link)` a link.
   The lines between the two `---` at the top are the page's title, subtitle
   and reference number.
4. Save as described above.

The page's poster is the picture just before the "Additional Study Materials"
heading; everything from that heading down is the column beside the text
(Socratic, Spur, podcasts, resources).

## Fix the Spanish translation

The Spanish pages (https://qsource.f3nation.com/es/…) have their own files in
the `content/qsource-es` folder, with the same names as the English ones:
`content/qsource-es/queen.md` is https://qsource.f3nation.com/es/queen/. Edit
them the same way as above. Keep the page's shape the same as the English
file (the same headings, paragraphs, list items and pictures), and leave the
`title` and `ref` lines at the top as they are.

Which F3 words stay in English, and the Spanish used for each F3 term, are in
`content/qsource-es-glossary.md`. If you change a term there, change it on
every page that uses it.

When the English text changes, the matching Spanish file should be updated
too. To check that the two still match in shape, run
`python3 scripts/check_translation.py` (or ask Claude to).

While the translation is being reviewed, `ES_DRAFT = True` near the top of
`scripts/build.py` puts a "Borrador de traducción" note on every Spanish page
and keeps them out of Google. Change it to `False` once the reviewers have
approved the translation.

## Podcast players

The SoundCloud players under **Podcasts** come from
`content/qsource/podcasts.json`. Each player appears right after the episode
link in the page file, so if you change or remove an episode's link, change
that episode in `podcasts.json` the same way, or the site won't build (the
pull request will show a red ✗ with the reason). See README.md for adding a
new episode.

## Replace a picture

Pictures are in two folders. `assets/qsource/` holds the posters and other
pictures used in the pages (a page file names its pictures, e.g.
`/assets/qsource/668bfb55….webp`; to swap one, upload a new picture and change
that name in the page file). `assets/img/` holds the site's own pictures:

| File | Where it shows |
|---|---|
| `f3-logo-white.svg` | logo in the black header and on the home page |
| `f3-logo.svg` | logo in the footer and the browser tab icon |
| `og.png` | preview image when someone shares a link (1200 × 630) |
| `apple-touch-icon.png` | icon when someone adds the site to their phone's home screen (180 × 180) |

To replace one, upload a new file with **exactly the same name**:

1. Open the `assets/img` folder on GitHub.
2. Click **Add file → Upload files** and drag in your picture, renamed to
   match the one you're replacing (e.g. `author.jpg`).
3. Save as described above.

## Change the colours

Open `assets/style.css`. The colours are listed at the top, each with a note
saying what it's used for, for example:

```
--accent: #c8102e;      /* F3 red: tags, highlights, buttons */
```

Change the six-character code after `#` (any "hex colour picker" website will
give you one) and save as described above.

## Change wording around the text (home page, footer, menu)

These are in `scripts/build.py`. Search it for the words you want to change
(for example "Click here to buy" or "leadership manual of"), edit them, and
save as above. Change only the words between the quote marks. If you're
unsure, ask someone comfortable with code to look over the pull request.
