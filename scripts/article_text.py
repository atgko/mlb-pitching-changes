"""Titles, captions, alt text and number tables for the article's charts.

Every number is filled in from the exported data. The wording stays inside PREREG.md: the Jays get
no conclusion of their own, in either direction.

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at "www.retrosheet.org".
"""

from dataclasses import dataclass

NOTICE = (
    "The information used here was obtained free of charge from and is copyrighted by "
    "Retrosheet. Interested parties may contact Retrosheet at “www.retrosheet.org”."
)
SOURCE = "Data: Retrosheet. Independent analysis, not an MLB product. December 2026."
KINDS = {"hr": "homer", "single": "single"}
ACCENTS = {"Dominguez": "Domínguez", "Suarez": "Suárez"}


@dataclass(frozen=True)
class Words:
    title: str
    caption: str
    alt: str
    headings: list[str]
    rows: list[list[str]]


def points(value: float) -> str:
    """Whole points with a sign, such as +23, −11 or 0."""
    whole = round(value)
    return "0" if whole == 0 else f"{whole:+d}".replace("-", "−")


def span(low: float, high: float) -> str:
    return f"{points(low)} to {points(high)}"


def ordinal(number: int) -> str:
    ending = "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{ending}"


def last_name(name: str) -> str:
    last = name.split()[-1]
    return ACCENTS.get(last, last)


def turn_words(turn: dict) -> str:
    """One turning point in a few words, naming the hitter and the pitcher."""
    hit = "grand slam" if turn["out_runs"] == 4 else KINDS[turn["out_kind"]]
    left = {"tied": "tied", "behind": "Jays behind", "over": "game over"}[turn["left"]]
    return (f"{ordinal(turn['inning'])}: {last_name(turn['batter_name'])} {hit} off "
            f"{last_name(turn['pitcher_name'])}, {left}")  # fmt: skip


def step_name(step: dict) -> str:
    if step["from"] == 0:
        return f"Under {step['to']:g}"
    return f"{step['from']:g} and up" if step["to"] is None else f"{step['from']:g} to {step['to']:g}"


def curve(data: dict) -> Words:
    found = data["curve"]
    largest = max(abs(step["miss"]) for step in found["league"])
    rows = [[span_name, step_name(step), points(step["miss"]), f"±{step['margin']:.0f}",
             f"{step['batters']:,}"]
            for span_name, key in (("2015 to 2025", "league"), ("2026", "check_2026"))
            for step in found[key]]  # fmt: skip
    return Words(
        "Relievers don’t get worse as the stakes rise",
        "Hitters’ results against relievers minus what was expected, in wOBA points, 2015 to 2025. "
        f"No step is more than {largest:.0f} points from zero. The shaded strip is the 95% range.",
        "Line chart of seven steps of leverage, from small moments to big ones. The line stays "
        f"within {largest:.0f} points of zero at every step.",
        ["Seasons", "Leverage", "Points from expected", "95% margin", "Batters"], rows,
    )  # fmt: skip


def detectable(data: dict) -> Words:
    found = data["detectable"]
    jays, size, limit = found["jays"], round(found["detectable"]), found["limit"]
    return Words(
        "The question is bigger than the data",
        f"Two seasons can reliably reveal only a gap of about {size} points. My limit for saying "
        f"anything about the Jays was {limit}, so this chart supports no conclusion about them.",
        f"The Jays’ 95% range runs from {points(jays['low'])} to {points(jays['high'])} points, "
        f"around {points(jays['value'])}. The smallest gap two seasons can reliably reveal is "
        f"{size} points either way, wider than the {limit} point limit.",
        ["Measure", "Points"],
        [["Jays against the other 29 teams", points(jays["value"])],
         ["95% range", span(jays["low"], jays["high"])],
         ["Smallest gap found 80% of the time", str(size)],
         ["Limit set before the results", str(limit)]],
    )  # fmt: skip


def teams(data: dict) -> Words:
    found = data["teams"]
    rows = found["teams"]
    jays = next(row for row in rows if row["jays"])
    first, last = rows[0], rows[-1]
    return Words(
        "Most teams land where chance alone would put them",
        "Each team’s gap between big and small moments, in wOBA points against the other teams, "
        f"2025 and 2026. Lines are 95% ranges. {found['outside_band']} of {len(rows)} dots sit "
        "outside the grey band. Chance alone would put one or two there.",
        f"Dot plot of {len(rows)} teams, sorted from the biggest drop-off in big moments, the "
        f"{first['name']} at {points(first['gap'])}, to the {last['name']} at "
        f"{points(last['gap'])}. The Blue Jays are {ordinal(jays['rank'])} at "
        f"{points(jays['gap'])}, inside the band that chance alone produces.",
        ["Team", "Rank, 1st is the biggest drop-off", "Gap", "95% range"],
        [[row["name"], ordinal(row["rank"]), points(row["gap"]), span(row["low"], row["high"])]
         for row in rows],
    )  # fmt: skip


def losses(data: dict) -> Words:
    games = data["october"]["losses"]
    said = [f"{game['place']}. {'. '.join(turn_words(turn) for turn in game['turns'])}."
            for game in games]  # fmt: skip
    return Words(
        "The four October losses that began with a lead",
        "The Jays’ chance of winning before each batter, for two equal teams. The line turns blue "
        "when the starter leaves. Numbers mark each time a lead or a tie was given up after that.",
        "Four win probability charts. " + " ".join(said),
        ["Game", "What happened", "Jays’ win chance after"],
        [[game["place"], turn_words(turn), f"{game['win'][turn['step']]:.0%}"]
         for game in games for turn in game["turns"]],
    )  # fmt: skip


def group(data: dict, name: str) -> dict:
    return next(g for g in data["october_champions"]["groups"] if g["group"].startswith(name))


def lost_from_ahead(data: dict) -> Words:
    title, rest, jays = (group(data, name) for name in ("Champions", "Other", "Blue Jays"))
    rows = [[f"{r['season']} {r['name']}", str(r["led"]), str(r["lost"]), f"{r['expected']:.1f}"]
            for r in data["october_champions"]["champions"]]  # fmt: skip
    rows += [[label, str(g["led"]), str(g["lost"]), f"{g['expected']:.1f}"] for label, g in (
        ("All 11 champions", title), (f"Other {rest['teams']} playoff teams", rest),
        ("2025 Blue Jays", jays))]  # fmt: skip
    return Words(
        "Champions rarely lost a game from ahead",
        f"Together they lost {title['lost']} of the {title['led']} games they led when the starter "
        f"left, against {title['expected']:.1f} expected. That is partly by definition: a team "
        "that loses many of these does not win the title.",
        f"Games lost after leading when the starter left, against expected, for {title['teams']} "
        f"champions and the 2025 Blue Jays. Champions lost {title['lost']} against "
        f"{title['expected']:.1f} expected. The Jays lost {jays['lost']} against "
        f"{jays['expected']:.1f} expected.",
        ["Team", "Games led", "Lost", "Expected"], rows,
    )  # fmt: skip


WORDS = {"chart-1-leverage-curve": curve, "chart-2-detectable-gap": detectable,
         "chart-3-all-teams": teams, "chart-4-october-losses": losses,
         "chart-5-lost-from-ahead": lost_from_ahead}  # fmt: skip
