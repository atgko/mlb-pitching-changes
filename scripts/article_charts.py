"""Draw the article's charts, and the share image, from site/article/data (needs Chrome).

Each chart has a wide and a narrow drawing for the page, plus light and dark images to share.

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at "www.retrosheet.org".
"""

import base64
import subprocess
import tempfile
import textwrap
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

from article_text import NOTICE, SOURCE, WORDS, Words, group, ordinal, points, span, turn_words
from export_article_data import ROOT, load
from league_chart import CHROME

OUT = ROOT / "site" / "article" / "charts"
WIDE, NARROW = 860, 350
SHARE = (1200, 630)
YELLOW = "#ffe600"
# "Chad Green and club" on Wikimedia Commons, cropped to fit. The license asks for credit.
PHOTO = ROOT / "site" / "article" / "src" / "share-photo.jpg"
PHOTO_CREDIT = "Photo: Johnmaxmena2, Wikimedia Commons, CC BY 4.0, cropped."
ARTICLE_TITLE = "Did the Blue Jays bullpen choke when it mattered?"
SHARE_ALT = f"{ARTICLE_TITLE} Beside the title, Blue Jays players gather on the mound for a pitching change."
FONT = "Segoe UI, Arial, sans-serif"
LETTER = 0.53  # average letter width as a share of the font size


@dataclass(frozen=True)
class Theme:
    surface: str
    ink: str
    soft: str
    quiet: str
    grid: str
    band: str
    strip: str
    blue: str


LIGHT = Theme("#ffffff", "#191919", "#595959", "#8c8c8c", "#e1e1e1", "#eef1f4", "#cfd6dd", "#1f6fc9")
# The article page: white panels and the Blog blue from athavan.gg
PAGE = Theme("#ffffff", "#15101a", "#4a5268", "#7b849c", "#dde1e8", "#eaecf0", "#cbd0d9", "#2468e0")
# White on the Blog blue, for the link preview
BLOG = Theme("#2468e0", "#ffffff", "#ffffff", "#ffffff", "#ffffff", "#0b2350", "#0b2350", "#ffffff")
DARK = Theme("#101018", "#ececf1", "#b4b4c0", "#8d8d9d", "#30303c", "#242433", "#46465a", "#5aa9ff")


@dataclass
class Drawing:
    width: int
    theme: Theme
    height: float = 0
    parts: list[str] = field(default_factory=list)

    @property
    def is_wide(self) -> bool:
        return self.width > NARROW

    def line(self, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 1,
             dash: str = "") -> None:  # fmt: skip
        dashes = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                          f'stroke="{color}" stroke-width="{width}"{dashes}/>')  # fmt: skip

    def box(self, x: float, y: float, width: float, height: float, fill: str, round_: float = 0
            ) -> None:  # fmt: skip
        self.parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" '
                          f'height="{height:.1f}" rx="{round_}" fill="{fill}"/>')  # fmt: skip

    def path(self, places: list[tuple[float, float]], color: str, width: float = 2) -> None:
        joined = " ".join(f"{x:.1f},{y:.1f}" for x, y in places)
        self.parts.append(f'<polyline points="{joined}" fill="none" stroke="{color}" '
                          f'stroke-width="{width}" stroke-linejoin="round"/>')  # fmt: skip

    def area(self, places: list[tuple[float, float]], fill: str) -> None:
        joined = " ".join(f"{x:.1f},{y:.1f}" for x, y in places)
        self.parts.append(f'<polygon points="{joined}" fill="{fill}"/>')

    def dot(self, x: float, y: float, color: str, size: float = 5) -> None:
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size}" fill="{color}" '
                          f'stroke="{self.theme.surface}" stroke-width="2"/>')  # fmt: skip

    def text(self, x: float, y: float, words: str, size: float = 14, color: str = "",
             weight: int = 400, anchor: str = "start") -> None:  # fmt: skip
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color or self.theme.ink}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(words)}</text>')  # fmt: skip

    def paragraph(self, x: float, y: float, words: str, room: float, size: float = 14,
                  color: str = "", weight: int = 400, anchor: str = "start") -> float:  # fmt: skip
        """Wrapped text. Returns where the next line would go."""
        for line in textwrap.wrap(words, max(8, int(room / (size * LETTER)))):
            self.text(x, y, line, size, color, weight, anchor)
            y += size * 1.35
        return y

    def badge(self, x: float, y: float, number: int, color: str = "") -> None:
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="{self.theme.ink}" '
                          f'stroke="{self.theme.surface}" stroke-width="2"/>')  # fmt: skip
        self.text(x, y + 4, str(number), 12, color or self.theme.surface, 700, "middle")


def scale(low: float, high: float, start: float, end: float) -> Callable[[float], float]:
    return lambda value: start + (value - low) / (high - low) * (end - start)


def draw_curve(data: dict, art: Drawing) -> None:
    """Leverage steps across, points from expected up. The examples teach what leverage means."""
    found, look = data["curve"], art.theme
    steps = found["league"]
    left, right, top, bottom = 46, art.width - 8, 34, 330 if art.is_wide else 270
    y = scale(-20, 20, bottom, top)
    column = (right - left) / len(steps)
    middles = [left + column * (i + 0.5) for i in range(len(steps))]
    small = sum(step["to"] is not None and step["to"] <= found["small_below"] for step in steps)
    big = next(i for i, step in enumerate(steps) if step["from"] == found["big_from"])
    size = 15 if art.is_wide else 13
    for first, last, words in ((0, small, "Small moments"), (big, len(steps), "Big moments")):
        art.box(left + column * first, top, column * (last - first), bottom - top, look.band)
        art.text(left + column * (first + last) / 2, top - 11, words, size, weight=600,
                 anchor="middle")  # fmt: skip
    for tick in (-20, -10, 0, 10, 20):
        art.line(left, y(tick), right, y(tick), look.soft if tick == 0 else look.grid)
        art.text(left - 8, y(tick) + 5, points(tick), 13, look.soft, anchor="end")
    than = " than expected" if art.is_wide else ""
    art.text(left + 8, top + 19, f"↑ Worse{than}", 13, look.soft)
    art.text(left + 8, bottom - 9, f"↓ Better{than}", 13, look.soft)
    upper = [(x, y(s["miss"] + s["margin"])) for x, s in zip(middles, steps, strict=True)]
    lower = [(x, y(s["miss"] - s["margin"])) for x, s in zip(middles, steps, strict=True)]
    art.area([*upper, *reversed(lower)], look.strip)
    art.line(left, y(0), right, y(0), look.soft)
    line = [(x, y(s["miss"])) for x, s in zip(middles, steps, strict=True)]
    art.path(line, look.ink, 2.5)
    for place in line:
        art.dot(*place, look.ink)
    for i, step in enumerate(steps[1:], 1):
        x = left + column * i
        is_cut = step["from"] in (found["small_below"], found["big_from"])
        if is_cut:
            art.line(x, top, x, bottom + 6, look.soft, 1.5, "5 4")
        art.text(x, bottom + 22, f"{step['from']:g}", 14 if is_cut else 13,
                 look.ink if is_cut else look.soft, 700 if is_cut else 400, "middle")  # fmt: skip
    below = art.paragraph((left + right) / 2, bottom + 46,
                          "Leverage: how much the next batter can swing the game (1 is average)",
                          right - left, 14, weight=600, anchor="middle")  # fmt: skip
    draw_examples(data, art, middles, below + 14)


def draw_examples(data: dict, art: Drawing, middles: list[float], y: float) -> None:
    steps, look = data["curve"]["league"], art.theme
    column, lowest = middles[1] - middles[0], y
    for number, example in enumerate(data["leverage_examples"], 1):
        place = max(i for i, step in enumerate(steps) if step["from"] <= example["leverage"])
        if art.is_wide:
            art.line(middles[place], y - 14, middles[place], y - 4, look.soft)
            end = art.paragraph(middles[place], y + 12, example["words"], column, 13,
                                anchor="middle")  # fmt: skip
            art.text(middles[place], end + 2, f"{example['leverage']:.1f}", 15, weight=700,
                     anchor="middle")  # fmt: skip
            lowest = max(lowest, end + 14)
            continue
        art.badge(middles[place], y, number)
        row = y + 34 + 26 * (number - 1)
        art.badge(14, row - 4, number)
        art.text(32, row, example["words"], 13)
        art.text(art.width - 4, row, f"{example['leverage']:.1f}", 14, weight=700, anchor="end")
        lowest = row + 12
    art.height = lowest


def draw_detectable(data: dict, art: Drawing) -> None:
    found, look = data["detectable"], art.theme
    x = scale(-60, 60, 14, art.width - 14)
    jays, size, limit = found["jays"], found["detectable"], found["limit"]
    rows = [
        (f"The Jays’ range: {span(jays['low'], jays['high'])}", jays["low"], jays["high"], look.blue),
        (f"Limit I set before looking: {limit} either way", -limit, limit, look.quiet),
        (f"Smallest gap two seasons can reliably reveal: about {size:.0f} either way", -size, size,
         look.ink),
    ]  # fmt: skip
    gap = 74 if art.is_wide else 84
    bottom = 24 + gap * len(rows)
    for tick in (-60, -40, -20, 0, 20, 40, 60):
        art.line(x(tick), 14, x(tick), bottom, look.soft if tick == 0 else look.grid)
        anchor = {-60: "start", 60: "end"}.get(tick, "middle")
        place = x(tick) + {-60: -12, 60: 12}.get(tick, 0)
        art.text(place, bottom + 20, points(tick), 13, look.soft, anchor=anchor)
    for place, (words, low, high, color) in enumerate(rows):
        y = 34 + gap * place
        lines = textwrap.wrap(words, int((art.width - 28) / (15 * LETTER)))
        art.box(0, y - 15, art.width, 20 * len(lines) + 2, look.surface)
        for i, line in enumerate(lines):
            art.text(14, y + 20 * i, line, 15, weight=600)
        middle = y + 20 * len(lines) + 4
        if place == 0:
            art.box(x(low), middle - 6, x(high) - x(low), 12, color, 4)
            art.dot(x(jays["value"]), middle, look.ink, 7)
            continue
        art.line(x(low), middle, x(high), middle, color, 2.5)
        for end in (low, high):
            art.line(x(end), middle - 8, x(end), middle + 8, color, 2.5)
    art.text(14, bottom + 44, "← Better in big moments", 13, look.soft)
    art.text(art.width - 14, bottom + 44, "Worse in big moments →", 13, look.soft, anchor="end")
    art.height = bottom + 54


def draw_teams(data: dict, art: Drawing) -> None:
    found, look = data["teams"], art.theme
    rows, height, top = found["teams"], 22, 50
    left = 150 if art.is_wide else 112
    x = scale(-80, 80, left, art.width - 12)
    bottom, chance = top + height * len(rows), found["chance_band"]
    art.box(x(-chance), top - 6, x(chance) - x(-chance), bottom - top + 6, look.band)
    for tick in (-60, -30, 0, 30, 60):
        art.line(x(tick), top - 6, x(tick), bottom, look.soft if tick == 0 else look.grid)
        art.text(x(tick), bottom + 18, points(tick), 13, look.soft, anchor="middle")
    better, worse = (("← Better in big moments", "Worse in big moments →") if art.is_wide
                     else ("← Better", "Worse →"))  # fmt: skip
    art.text(left, 14, better, 14, weight=600)
    art.text(art.width - 12, 14, worse, 14, weight=600, anchor="end")
    art.text(x(0), 34, "Grey: what chance alone allows", 13, look.soft, anchor="middle")
    for place, row in enumerate(rows):
        y = top + height * (place + 0.5)
        color, is_edge = look.blue if row["jays"] else look.quiet, place in (0, len(rows) - 1)
        art.parts.append(f'<g data-team="{place}">')
        art.box(0, y - height / 2, art.width, height, "transparent")
        art.text(left - 12, y + 5, row["name"], 14, look.ink if row["jays"] else look.soft,
                 700 if row["jays"] else 400, "end")  # fmt: skip
        art.line(x(row["low"]), y, x(row["high"]), y, color, 3 if row["jays"] else 1.5)
        art.dot(x(row["gap"]), y, color, 7 if row["jays"] else 5)
        if art.is_wide and (row["jays"] or is_edge):
            rank = f", {ordinal(row['rank'])} of {len(rows)}"
            art.text(x(row["high"]) + 8, y + 5, points(row["gap"]) + (rank if row["jays"] else ""),
                     13, weight=600)  # fmt: skip
        art.parts.append("</g>")
    end = "1st, at the top, is the biggest drop-off in big moments."
    art.height = art.paragraph(0 if not art.is_wide else left, bottom + 42, end,
                               art.width - 10, 13, look.soft) - 8  # fmt: skip


def draw_game(art: Drawing, game: dict, left: float, top: float, width: float) -> float:
    """One game's win probability line. Returns where its notes end."""
    look, wins = art.theme, game["win"]
    x = scale(0, len(wins) - 1, left + 40, left + width - 12)
    y = scale(0, 1, top + 170, top + 26)
    art.text(left, top + 8, game["place"], 16, weight=700)
    for tick in (0, 0.5, 1):
        art.line(x(0), y(tick), x(len(wins) - 1), y(tick), look.grid)
        art.text(left + 34, y(tick) + 5, f"{tick:.0%}", 12, look.soft, anchor="end")
    every = 1 if len(game["innings"]) <= 11 else 3
    for inning, step in game["innings"]:
        if (inning - 1) % every == 0:
            art.text(x(step), y(0) + 18, str(inning), 12, look.soft, anchor="middle")
    places = [(x(i), y(win)) for i, win in enumerate(wins)]
    out = game["starter_left"]
    art.path(places[: out + 1], look.quiet, 2)
    art.path(places[out:], look.blue, 2.5)
    art.dot(*places[out], look.blue, 5)
    below = y(0) + 44
    for number, turn in enumerate(game["turns"], 1):
        art.badge(*places[turn["step"]], number)
        art.badge(left + 10, below - 5, number)
        below = art.paragraph(left + 26, below, turn_words(turn), width - 30, 13) + 6
    return below


def draw_losses(data: dict, art: Drawing) -> None:
    games, look = data["october"]["losses"], art.theme
    art.line(2, 10, 26, 10, look.quiet, 2)
    art.text(34, 15, "Starter pitching", 13, look.soft)
    art.line(160, 10, 184, 10, look.blue, 2.5)
    art.text(192, 15, "After he left", 13, look.soft)
    top = 48.0
    across = 2 if art.is_wide else 1
    width = (art.width - 30 * (across - 1)) / across
    for first in range(0, len(games), across):
        ends = [draw_game(art, game, (width + 30) * i, top, width)
                for i, game in enumerate(games[first:first + across])]  # fmt: skip
        top = max(ends) + 22
    art.text(0, top - 8, "Numbers along the bottom of each chart are innings.", 13, look.soft)
    art.height = top + 2


def draw_lost_from_ahead(data: dict, art: Drawing) -> None:
    look, jays = art.theme, group(data, "Blue Jays")
    rows = [(f"{r['season']} {r['name']}", r) for r in data["october_champions"]["champions"]]
    left, right, height, top = (150 if art.is_wide else 112), art.width - 66, 26, 62
    x = scale(0, 4.2, left + 8, right)
    art.dot(8, 12, look.ink, 6)
    art.text(20, 17, "Games lost", 13, look.soft)
    art.line(112, 4, 112, 20, look.quiet, 3)
    art.text(122, 17, "Expected", 13, look.soft)
    art.text(art.width, 46, "Lost, of led", 13, look.soft, anchor="end")
    bottom = top + height * (len(rows) + 1) + 16
    for tick in range(5):
        art.line(x(tick), top - 8, x(tick), bottom, look.grid)
        art.text(x(tick), bottom + 18, str(tick), 13, look.soft, anchor="middle")
    art.line(0, bottom - height - 10, art.width, bottom - height - 10, look.soft)
    for place, (name, row) in enumerate([*rows, ("2025 Blue Jays", jays)]):
        is_jays = row is jays
        y = top + height * (place + 0.5) + (12 if is_jays else 0)
        color = look.blue if is_jays else look.ink
        art.text(left - 8, y + 5, name, 14 if art.is_wide else 13, look.ink if is_jays else look.soft,
                 700 if is_jays else 400, "end")  # fmt: skip
        art.line(x(row["lost"]), y, x(row["expected"]), y, look.quiet, 1.5)
        art.line(x(row["expected"]), y - 11, x(row["expected"]), y + 11, look.quiet, 3)
        art.dot(x(row["lost"]), y, color, 7)
        art.text(art.width, y + 5, f"{row['lost']} of {row['led']}", 14, anchor="end")
    art.text((left + right) / 2, bottom + 42, "Games lost after leading when the starter left", 14,
             weight=600, anchor="middle")  # fmt: skip
    art.height = bottom + 54


DRAW = {"chart-1-leverage-curve": draw_curve, "chart-2-detectable-gap": draw_detectable,
        "chart-3-all-teams": draw_teams, "chart-4-october-losses": draw_losses,
        "chart-5-lost-from-ahead": draw_lost_from_ahead}  # fmt: skip


def for_page(name: str, data: dict, width: int) -> str:
    """The bare chart for the article page, which adds the title and caption itself."""
    art = Drawing(width, PAGE)
    DRAW[name](data, art)
    return (f'<svg viewBox="0 0 {width} {art.height:.0f}" aria-hidden="true" focusable="false">'
            f'{"".join(art.parts)}</svg>')  # fmt: skip


def to_share(name: str, data: dict, words: Words, theme: Theme) -> tuple[str, int, int]:
    """A complete image: title, chart, caption, source and the Retrosheet notice."""
    art = Drawing(WIDE, theme)
    DRAW[name](data, art)
    edge = 40
    head, foot = Drawing(WIDE, theme), Drawing(WIDE, theme)
    top = head.paragraph(0, 34, words.title, WIDE, 28, weight=700) - 8
    y = foot.paragraph(0, 24, words.caption, WIDE, 15, theme.soft)
    y = foot.paragraph(0, y + 6, SOURCE, WIDE, 13, theme.soft)
    y = foot.paragraph(0, y + 2, NOTICE, WIDE, 12, theme.soft)
    width, height = WIDE + 2 * edge, round(edge + top + art.height + y + edge / 2)
    groups = ((head, edge), (art, edge + top), (foot, edge + top + art.height))
    body = "".join(f'<g transform="translate({edge} {at:.1f})">{"".join(part.parts)}</g>'
                   for part, at in groups)  # fmt: skip
    return page_image(body, width, height, theme, words.alt), width, height


def page_image(body: str, width: int, height: int, theme: Theme, alt: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="{FONT}" role="img" '
            f'aria-label="{escape(alt)}"><rect width="100%" height="100%" fill="{theme.surface}"/>'
            f"{body}</svg>\n")  # fmt: skip


def site_fonts() -> str:
    """The article's own typefaces, packed in so the image never falls back to a system font."""
    faces = []
    for family, file in (("Rajdhani", "rajdhani-latin-700-normal"), ("Exo 2", "exo-2-latin-400-normal")):
        packed = base64.b64encode((PHOTO.parent / "fonts" / f"{file}.woff2").read_bytes()).decode()
        faces.append(f"@font-face{{font-family:'{family}';src:url(data:font/woff2;base64,{packed})}}")
    return f"<style>{''.join(faces)}text{{font-family:'Exo 2'}}.title,.title text{{font-family:Rajdhani}}</style>"


def share_image(data: dict) -> str:
    """The link preview: the top of the article, with its title on blue beside the photo."""
    batters = round(sum(step["batters"] for step in data["curve"]["league"]), -3)
    art = Drawing(SHARE[0], BLOG)
    photo = base64.b64encode(PHOTO.read_bytes()).decode()
    art.parts.append(f'{site_fonts()}<image x="480" y="0" width="720" height="{SHARE[1]}" '
                     f'href="data:image/jpeg;base64,{photo}"/>'
                     f'<path d="M0 0H545L489 {SHARE[1]}H0Z" fill="{BLOG.surface}"/>')  # fmt: skip
    art.parts.append('<g class="title">')
    for line, words in enumerate(textwrap.wrap(ARTICLE_TITLE, 16)):
        art.text(44, 104 + line * 70, words, 78, weight=700)
    art.parts.append("</g>")
    art.paragraph(44, 372, f"What {batters:,} batters say about relievers under pressure", 420, 25)
    art.box(44, 436, 262, 50, YELLOW, 6)
    art.parts.append('<text x="64" y="470" font-size="28" font-weight="700" class="title">'
                     "athavan.gg/bullpen</text>")  # fmt: skip
    art.paragraph(44, 526, f"{PHOTO_CREDIT} {NOTICE}", 390, 12.5)
    return page_image("".join(art.parts), *SHARE, BLOG, SHARE_ALT)


def save(name: str, svg: str, width: int, height: int, sharpness: int = 2) -> None:
    """Write a chart as SVG and PNG. An image whose drawing has not changed is left alone."""
    drawing, picture = OUT / f"{name}.svg", OUT / f"{name}.png"
    if picture.exists() and drawing.exists() and drawing.read_text(encoding="utf8") == svg:
        return
    picture.unlink(missing_ok=True)  # so a failed run is never mistaken for a finished one
    drawing.write_text(svg, encoding="utf8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        page = Path(folder) / "chart.html"
        page.write_text(f'<meta charset="utf8"><body style="margin:0">{svg}', encoding="utf8")
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={folder}/profile",
                        f"--force-device-scale-factor={sharpness}",
                        f"--window-size={width},{height}", f"--screenshot={picture}",
                        page.as_uri()], check=True, capture_output=True, timeout=90)  # fmt: skip


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = load()
    jobs = [("share", share_image(data), *SHARE, 1)]
    for name, words in WORDS.items():
        for look, theme in (("light", LIGHT), ("dark", DARK)):
            jobs.append((f"{name}-{look}", *to_share(name, data, words(data), theme)))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job: save(*job), jobs))
    print(f"{len(jobs)} images are up to date")


if __name__ == "__main__":
    main()
