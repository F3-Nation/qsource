# Editing the QSource site

You can do everything below in a web browser on github.com. You don't need to
install anything. After every change, GitHub rebuilds the site for you.

> **Before changing any QSource text:** the site reproduces the original books
> exactly, including their typos. Only change wording if the original was
> copied wrong, not to improve it.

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

The words live in three files in the `content` folder:

| File | What's in it |
|---|---|
| `content/2017-handbook.json` | the 2017 Handbook |
| `content/2018-manual.json` | the 2018 Manual |
| `content/2018-lexicon.json` | the 2018 lexicon (Appendix A) |

1. Open the file on GitHub and click the **pencil** icon (Edit).
2. Press **Ctrl+F** (**Cmd+F** on a Mac) and search for a few words near the
   change.
3. Change only the words. Leave the punctuation around them alone: the quote
   marks `"`, commas, square brackets `[ ]` and tags like `<em>` or `<dfn>`
   hold the file together.
4. Save as described above. If the preview link doesn't appear and the
   pull request shows a red ✗, a quote mark or comma was probably deleted by
   mistake. Close the pull request and try again.

There are no page files to edit: every page is built from these files
automatically when the site is published.

## Replace a picture

Pictures are in `assets/img/`:

| File | Where it shows |
|---|---|
| `author.jpg` | About the author page (square photo works best) |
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
(for example "Choose a version" or "leadership manual of"), edit them, and
save as above. Change only the words between the quote marks. If you're
unsure, ask someone comfortable with code to look over the pull request.
