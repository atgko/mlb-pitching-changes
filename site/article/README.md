# The bullpen article

A single page, `index.html`, with the fonts, charts, data and scripts all inside it. It makes no outside requests.

## Rebuild everything

From the repo root (needs Chrome for the images):

```
uv run python scripts/build_article.py
```

This exports the data, checks the article's numbers against the tables, redraws any chart that changed and writes the page. If a number does not match, it stops before touching the page. It also lists anything still in brackets for you to fill in.

The words come from `article.md` in the repo root. Edit that file, never `index.html`.

## Where things are

| Path | What it holds |
| --- | --- |
| `index.html` | The built page |
| `charts/` | Each chart as SVG and PNG, light and dark, plus `share.png` for link previews |
| `data/` | The JSON the charts and interactives read |
| `src/` | Styles, script, interactives and fonts (Exo 2 and Rajdhani, with their licenses) |
| `../../docs/article/tables/` | Tables the article adds to the study's own |

The added tables need the full data folder and 1.5 to 2.5 GB of free memory. They only need a rerun if the study changes:

```
uv run python scripts/article_tables.py            # everything
uv run python scripts/article_tables.py october    # one part: examples, october or champions
```

## Put it on athavan.gg

1. Fill in the repo link in `article.md`.
2. Set `PUBLISHED` in `scripts/build_article.py`, for example `"December 28, 2026"`. With `None`, the page says "in progress" and asks search engines to skip it.
3. Rebuild.
4. Copy `index.html` and `charts/` to `public/bullpen/` in the site repo.
5. In the site's `vercel.json`, add this line above the catch-all rewrite:

   ```json
   { "source": "/bullpen", "destination": "/bullpen/index.html" },
   ```

6. It is listed on the blog in `src/data/posts.ts` with `isStatic: true`, which makes the link load the page in full.

## Counting completed guesses

Off by default, and nothing is ever sent by the page itself. Add `data-events="on"` to `<body>`, then listen:

```js
document.addEventListener('article:interactive', (event) => {
  // event.detail is { name: 'guess-gap' | 'champions' | 'replay', step: 'locked' | 'played-one' }
})
```

The event never includes what the reader guessed.

## Link preview photo

[Chad Green and club](https://commons.wikimedia.org/wiki/File:Chad_Green_and_club.png) by Johnmaxmena2, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped. Keep the credit on the image and in the page footer.

## Data notice

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".
