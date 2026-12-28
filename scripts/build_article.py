"""Build the article page from article.md, the exported data and the drawings.

Runs everything that depends on the saved tables: data export, number checks, chart images, page.
The article's words are never changed. Bracketed markers become charts and interactives.

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at "www.retrosheet.org".
"""

import base64
import json
import re
import sys
from html import escape

import article_charts
import export_article_data
import verify_article_numbers
from article_charts import NARROW, WIDE, for_page
from article_text import SOURCE, WORDS
from export_article_data import ROOT, load
from verify_article_numbers import ARTICLE

SITE = ROOT / "site" / "article"
SRC = SITE / "src"
ADDRESS = "https://www.athavan.gg/bullpen"  # the bare domain redirects here
# Shown in the byline. Set to None and the page says "in progress" and hides from search engines.
PUBLISHED = "December 29, 2026"
PHOTO_PAGE = "https://commons.wikimedia.org/wiki/File:Chad_Green_and_club.png"
CHARTS = {name.split("-")[1]: name for name in WORDS}
INTERACTIVES = {"2": "guess-gap", "3": "champions", "4": "replay"}
# Chart 5 has no marker in the article, so it follows the paragraph that starts this way.
CHART_5_AFTER = "But four of the eight losses began with a lead."
MARKER = re.compile(r"^\*\*\[(CHART|INTERACTIVE|COLLAPSIBLE)(?: (\d))?: ([^\]]+)\]\*\*\s*(.*)$", re.DOTALL)
PLACEHOLDER = re.compile(r"\[[^\]]+\](?!\()")
FONTS = [("Exo 2", 400, "exo-2-latin-400-normal"), ("Exo 2", 600, "exo-2-latin-600-normal"),
         ("Rajdhani", 600, "rajdhani-latin-600-normal"),
         ("Rajdhani", 700, "rajdhani-latin-700-normal")]  # fmt: skip


def inline(text: str) -> str:
    """Links, bold, italics and code. Leftover brackets are the author's, so they are flagged."""
    kept: list[str] = []

    def keep(html: str) -> str:
        kept.append(html)
        return f"\0{len(kept) - 1}\0"

    text = escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{m[1]}</code>"), text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  lambda m: keep(f'<a href="{m[2].replace(chr(34), "&quot;")}">') + m[1] + keep("</a>"), text)  # fmt: skip
    text = PLACEHOLDER.sub(lambda m: keep(f"<mark>{m[0]}</mark>"), text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    return re.sub("\0(\\d+)\0", lambda m: kept[int(m[1])], text)


def number_table(headings: list[str], rows: list[list[str]]) -> str:
    head = "".join(f'<th scope="col">{escape(words)}</th>' for words in headings)
    body = "".join(
        f'<tr><th scope="row">{escape(row[0])}</th>'
        + "".join(f"<td>{escape(cell)}</td>" for cell in row[1:]) + "</tr>"
        for row in rows
    )  # fmt: skip
    return (f'<details class="numbers"><summary>See the numbers</summary><table><thead><tr>{head}'
            f"</tr></thead><tbody>{body}</tbody></table></details>")  # fmt: skip


def chart(name: str, data: dict) -> str:
    words = WORDS[name](data)
    drawings = "".join(f'<div class="{size}">{for_page(name, data, width)}</div>'
                       for size, width in (("wide", WIDE), ("narrow", NARROW)))  # fmt: skip
    readout = ('<p class="readout" aria-live="polite">Hover, tap or use the arrow keys for a team’s '
               "numbers.</p>") if name == "chart-3-all-teams" else ""  # fmt: skip
    return (f'<figure data-chart="{name}"><figcaption><h3>{escape(words.title)}</h3>'
            f'<p>{escape(words.caption)}</p></figcaption><p class="sr-only">{escape(words.alt)}</p>'
            f'<div class="drawings">{drawings}</div>{readout}'
            f'{number_table(words.headings, words.rows)}<p class="source">{SOURCE}</p></figure>')  # fmt: skip


def interactive(name: str) -> str:
    picks = "".join(f'<label><input type="radio" name="champions" value="{n}" />{n}</label>'
                    for n in range(12))  # fmt: skip
    return (SRC / f"{name}.html").read_text(encoding="utf8").replace("{{picks}}", picks)


def collapsible(title: str, notes: str) -> str:
    """The article lists what goes inside after 'Contents:', split by semicolons."""
    items = notes.split("Contents:", 1)[1].strip().rstrip(".").split("; ")
    listed = "".join(f"<li>{inline(item[0].upper() + item[1:])}.</li>" for item in items)
    return f'<details class="methods"><summary>{inline(title)}</summary><ul>{listed}</ul></details>'


def marker(found: re.Match, data: dict) -> str:
    kind, number, title, notes = found.groups()
    if kind == "CHART":
        return chart(CHARTS[number], data)
    if kind == "INTERACTIVE":
        return interactive(INTERACTIVES[number])
    return collapsible(title, notes)


def block(text: str, data: dict) -> str:
    if found := MARKER.match(text):
        return marker(found, data)
    if found := re.match(r"^(#{1,3}) (.+)$", text):
        return f"<h{len(found[1])}>{inline(found[2])}</h{len(found[1])}>"
    if text.startswith("- "):
        items = re.split(r"\n- ", text[2:])
        return "<ul>" + "".join(f"<li>{inline(item)}</li>" for item in items) + "</ul>"
    return f"<p>{inline(' '.join(text.splitlines()))}</p>"


def body(article: str, data: dict) -> tuple[str, str]:
    """The title and the page body."""
    blocks = [part.strip() for part in re.split(r"\n\s*\n", article.replace("\r\n", "\n"))]
    title, rest = blocks[0].removeprefix("# "), [part for part in blocks[1:] if part]
    if not any(part.startswith(CHART_5_AFTER) for part in rest):
        raise ValueError(f"cannot place Chart 5: no paragraph starts with {CHART_5_AFTER!r}")
    has_marker = any(part.startswith("**[CHART 5") for part in rest)
    html = []
    for before, part in zip(["", *rest], rest, strict=False):
        piece = block(part, data)
        if before == "## Data notice":
            piece = piece.replace("<p>", '<p class="notice">', 1)
        html.append(piece)
        if part.startswith(CHART_5_AFTER) and not has_marker:
            html.append(chart(CHARTS["5"], data))
    return title, "\n".join(html)


def fonts() -> str:
    faces = []
    for family, weight, file in FONTS:
        packed = base64.b64encode((SRC / "fonts" / f"{file}.woff2").read_bytes()).decode()
        faces.append(f"@font-face{{font-family:'{family}';font-weight:{weight};font-display:swap;"
                     f"src:url(data:font/woff2;base64,{packed}) format('woff2')}}")  # fmt: skip
    return "\n".join(faces)


def page_data(data: dict) -> str:
    """Only what the interactives read, safe to sit inside a script tag."""
    needed = {"gap": data["curve"]["gap"], "champions": data["champions"],
              "games": data["october"]["led_games"], "replay": data["october"]["replay"],
              "series": data["october"]["series"],
              "teams": data["teams"]["teams"]}  # fmt: skip
    return json.dumps(needed, ensure_ascii=False).replace("<", "\\u003c")


def opening_photo() -> str:
    photo = base64.b64encode(article_charts.PHOTO.read_bytes()).decode()
    return (f'<figure class="hero-photo"><img src="data:image/jpeg;base64,{photo}" width="1440" '
            'height="1260" alt="Blue Jays players and their manager gather on the mound for a '
            'pitching change." /><figcaption>A Blue Jays pitching change, July 2025</figcaption>'
            "</figure>")  # fmt: skip


def page(article: str, data: dict) -> str:
    title, content = body(article, data)
    batters = round(sum(step["batters"] for step in data["curve"]["league"]), -3)
    summary = (f"Do relievers get worse when the game is on the line? I checked {batters:,} batters "
               "they faced from 2015 to 2025, and where the Blue Jays fit.")  # fmt: skip
    robots = "" if PUBLISHED else '<meta name="robots" content="noindex" />\n'
    style, script = ((SRC / name).read_text(encoding="utf8") for name in ("style.css", "app.js"))
    name, about = escape(title), escape(summary)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{name} · Athavan Elangko</title>
<meta name="description" content="{about}" />
{robots}<link rel="canonical" href="{ADDRESS}" />
<meta property="og:type" content="article" />
<meta property="og:title" content="{name}" />
<meta property="og:description" content="{about}" />
<meta property="og:url" content="{ADDRESS}" />
<meta property="og:image" content="{ADDRESS}/charts/share.png" />
<meta property="og:image:width" content="{article_charts.SHARE[0]}" />
<meta property="og:image:height" content="{article_charts.SHARE[1]}" />
<meta property="og:image:alt" content="{escape(article_charts.SHARE_ALT)}" />
<meta name="twitter:card" content="summary_large_image" />
<style>
{fonts()}
{style}</style>
</head>
<body>
<header class="bar"><a class="back" href="/blog"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6 4 11l5 5M4 11h10a5 5 0 0 1 0 10h-3"/></svg>Blog</a><a href="/">Athavan Elangko</a></header>
<main>
<div class="hero">
<div class="hero-words">
<h1>{inline(title)}</h1>
<p class="byline">By Athavan Elangko, {PUBLISHED or "in progress"}</p>
</div>
{opening_photo()}
</div>
<article>
{content}
</article>
</main>
<footer>
<p>Written by Athavan Elangko, who builds things and manages technical projects.</p>
<nav aria-label="More from Athavan">
<a href="/">Portfolio</a><a href="https://github.com/atgko">GitHub</a>
<a href="https://www.linkedin.com/in/athavan-elangko">LinkedIn</a>
</nav>
<p class="credit">Photo: <a href="{PHOTO_PAGE}">“Chad Green and club”</a> by Johnmaxmena2, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, cropped.</p>
</footer>
<script type="application/json" id="article-data">{page_data(data)}</script>
<script>
{script}</script>
</body>
</html>
"""


def main() -> int:
    export_article_data.main()
    if verify_article_numbers.main():
        return 1
    article_charts.main()
    article = ARTICLE.read_text(encoding="utf8")
    (SITE / "index.html").write_text(page(article, load()), encoding="utf8")
    print(f"wrote {SITE / 'index.html'}")
    prose = "\n".join(part for part in article.split("\n") if not part.startswith("**["))
    for left in PLACEHOLDER.findall(prose):
        print(f"STILL YOURS TO FILL IN: {left}")
    if not PUBLISHED:
        print("PUBLISHED is not set: the page says 'in progress' and is hidden from search engines")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    sys.exit(main())
