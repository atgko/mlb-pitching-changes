"""Check every number in article.md that a visual also shows against the saved tables.

Each check builds the article's own wording from the tables and looks for it in the text. A
mismatch stops the build. Neither side is ever changed here.

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at "www.retrosheet.org".
"""

import json
import sys
from collections import Counter

from article_text import last_name, ordinal
from export_article_data import JAYS, ROOT, added, build, load, study

ARTICLE = ROOT / "article.md"
WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 8: "eight"}
Check = tuple[str, str, str]  # what is checked, the wording the tables give, the source


def whole(value: float) -> str:
    """Whole points the way the article writes them: +23, -11."""
    return f"{round(value):+d}"


def league_checks(data: dict) -> list[Check]:
    curve = data["curve"]
    gap, steps = curve["gap"], curve["league"]
    batters = round(sum(step["batters"] for step in steps), -3)
    largest = max(abs(step["miss"]) for step in steps)
    return [
        ("Batters faced", f"about {batters:,} batters faced", "curve"),
        ("Average against relievers", (f"relievers in this study is about "
         f"{curve['average']:.3f}".replace("0.", ".")), "relief_average"),
        ("Big moment cutoff", f"at least {curve['big_from']} times the average", "PREREG"),
        ("Small moment cutoff", f"under {curve['small_below']}", "PREREG"),
        ("League gap", (f"league gap was {whole(gap['value'])} point, with a 95% range of "
         f"{whole(gap['low'])} to {whole(gap['high'])}"), "bands"),
        ("Largest step", f"more than {largest:.0f} points from expected", "curve"),
    ]  # fmt: skip


def jays_checks(data: dict) -> list[Check]:
    found, teams = data["detectable"], data["teams"]
    jays, seasons = found["jays"], teams["jays_seasons"]
    rank = next(row["rank"] for row in teams["teams"] if row["jays"])
    span = f"{whole(jays['low'])} to {whole(jays['high'])}"
    checks = [
        ("Jays gap (primary test)", f"{whole(jays['value'])} points, range {span}", "jays"),
        ("Jays range on Chart 2", f"Jays' range ({span})", "jays"),
        ("Detectable gap and limit", (f"about {found['detectable']:.0f} points, above the "
         f"{found['limit']} I had set"), "feasibility_sizes"),
        ("Jays rank and direction", (f"rank {ordinal(rank)} of {len(teams['teams'])}, where 1st is "
         "the biggest drop-off"), "teams_2025_2026"),
        ("Spread explained by chance", f"about {teams['chance_share']:.0%} of the spread", "spread"),
        ("Odd against even games", f"correlate at {teams['repeat_odd_even']:.2f}", "repeats"),
        ("One season and the next", f"next at {teams['repeat_next_season']:.2f}", "repeats"),
    ]  # fmt: skip
    for year, found_ in seasons.items():
        checks.append((f"Jays, {year}", (f"{year} alone:** {whole(found_['difference'])} (range "
                       f"{whole(found_['low'])} to {whole(found_['high'])})"), "jays"))  # fmt: skip
    return checks


def champion_checks(data: dict) -> list[Check]:
    found = data["champions"]
    low, high = round(-found["chance_low"]), round(found["chance_high"])
    either = f"{low} either way" if low == high else f"{low} to {high}"
    return [
        ("Champions who were better", f"{WORDS[found['better']]} of {len(found['champions'])}",
         "champions"),
        ("Champions' average", (f"{found['average']:.0f} points worse, and chance alone allows "
         f"{either}"), "champions_test"),
    ]  # fmt: skip


def october_checks(data: dict) -> list[Check]:
    found = data["october"]
    jays, others = found["led"][JAYS], found["led"]["others"]
    ahead, wins, relief = found["ahead"], found["conversion"], found["relievers"]
    main = found["replay"]["main"]
    top = added("october_losses_from_ahead").row(0, named=True)
    most = study("october_ahead")["ahead"].item()
    alone = added("october_losses_from_ahead")["ahead"].to_list().count(most) == 1
    is_only = alone and top["team"] == JAYS
    return [
        ("October record", f"went {jays['games'] - jays['losses']}-{jays['losses']}", "october_led"),
        ("Led when the starter left", (f"{jays['led']} of {jays['games']} games and won "
         f"{wins['actual']} of them"), "october_led, october_jays"),
        ("Expected wins", f"about {wins['expected']:.1f} from the same spots", "october_jays"),
        ("Wins against expected", (f"{wins['ratio']:.2f} times expected, with a range of "
         f"{wins['low']:.2f} to {wins['high']:.2f}"), "october_jays"),
        ("Losses that began ahead", (f"{WORDS[ahead['ahead']]} of the {WORDS[ahead['losses']]} losses "
         "began with a lead"), "october_ahead"),
        ("Other teams' share", (f"{ahead['rate']:.0%} ({ahead['other_ahead']} of "
         f"{ahead['other_losses']})"), "october_ahead"),
        ("No other team had four", "no other team had four" if is_only else "(not true)",
         "october_losses_from_ahead"),
        ("How often each led", (f"{jays['led'] / jays['games']:.0%} of their games, against "
         f"{others['led'] / others['games']:.0%}"), "october_led"),
        ("Expected losses from ahead", (f"about {main['expected']:.1f} of {main['games']}. The Jays "
         f"had {main['lost']}"), "october_replay"),
        ("Leads lost by relievers", (f"{relief['actual']} leads against {relief['expected']:.1f} "
         "expected"), "october_jays"),
        ("Its p-value", f"(p-value {relief['p_value']:.3f})", "october_jays"),
        ("After correction", f"({found['relievers_corrected']:.2f})", "tests"),
    ]  # fmt: skip


def turning_checks(data: dict) -> list[Check]:
    """The hitters, pitchers and innings the article names for the four losses."""
    turns = {(game["date"][5:], last_name(turn["batter_name"])): turn
             for game in data["october"]["losses"] for turn in game["turns"]}  # fmt: skip
    said = {("10-07", "Judge"): "Judge tied it off {p} in the {i}",
            ("10-07", "Chisholm"): "Chisholm put them ahead off {p} in the {i}",
            ("10-17", "Raleigh"): "Raleigh tied it off {p} in the {i}",
            ("10-17", "Suárez"): "Suárez hit a grand slam off {p}",
            ("11-01", "Rojas"): "Rojas tied it off {p} in the {i}",
            ("11-01", "Smith"): "Smith won it in the {i} off {p}"}  # fmt: skip
    checks = [
        (f"{key[1]}, {key[0]}", words.format(p=last_name(turns[key]["pitcher_name"]),
                                             i=ordinal(turns[key]["inning"])), "turning_points")
        for key, words in said.items()
    ]  # fmt: skip
    longest = max(len(game["innings"]) for game in data["october"]["losses"])
    games = Counter(name for game in data["october"]["losses"]
                    for name in {last_name(turn["pitcher_name"]) for turn in game["turns"]})
    return [
        *checks,
        ("Freeman, 10-27", (f"{longest} innings (Freeman won it off "
         f"{last_name(turns['10-27', 'Freeman']['pitcher_name'])})"), "turning_points"),
        ("Little's games", (f"Little appears in {WORDS[games['Little']]} of the "
         f"{WORDS[len(data['october']['losses'])]}"), "turning_points"),
        ("Other pitchers", f"{WORDS[len(games) - 1]} other pitchers", "turning_points"),
    ]  # fmt: skip


def all_checks(data: dict) -> list[Check]:
    return [*league_checks(data), *jays_checks(data), *champion_checks(data),
            *october_checks(data), *turning_checks(data)]  # fmt: skip


def failures(article: str, checks: list[Check]) -> list[Check]:
    text = article.lower()
    return [check for check in checks if check[1].lower() not in text]


def main() -> int:
    data = load()
    if data != json.loads(json.dumps(build())):
        print("site/article/data is out of date. Run scripts/export_article_data.py first.")
        return 1
    checks = all_checks(data)
    failed = failures(ARTICLE.read_text(encoding="utf8"), checks)
    for check in checks:
        name, words, source = check
        print(f"{'MISMATCH' if check in failed else 'ok':9}{name:28}{words}  [{source}]")
    print(f"{len(checks) - len(failed)} of {len(checks)} match")
    if failed:
        print("The article and the tables disagree. Fix one by hand, then run this again.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    sys.exit(main())
