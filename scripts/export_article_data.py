"""Turn the saved tables into the small JSON files the article reads (site/article/data).

Every number comes from a CSV in docs/leverage-study/tables or docs/article/tables.

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at "www.retrosheet.org".
"""

import json
from math import sqrt
from pathlib import Path

import polars as pl
from league_chart import NAMES

from pull_timing.bullpen_study import HIGH_FROM, LOW_BELOW
from pull_timing.plays import WOBA

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "docs" / "leverage-study" / "tables"
ADDED = ROOT / "docs" / "article" / "tables"
OUT = ROOT / "site" / "article" / "data"
JAYS, SEASON = "TOR", 2025
WIDE = 1.96  # standard errors in a 95% range
LIMIT = 30  # largest detectable gap allowed before a Jays-specific conclusion, from PREREG.md
PLACES = {"2025-10-07": "Oct 7, at Yankees", "2025-10-17": "Oct 17, at Mariners",
          "2025-10-27": "Oct 27, at Dodgers", "2025-11-01": "Nov 1, Game 7 vs. Dodgers"}  # fmt: skip

# Retrosheet's name for each round, ours, and the wins it takes
ROUNDS = {"divisionseries": ("ALDS", 3), "lcs": ("ALCS", 4), "worldseries": ("World Series", 4)}

def study(name: str) -> pl.DataFrame:
    return pl.read_csv(STUDY / f"{name}.csv")


def added(name: str) -> pl.DataFrame:
    return pl.read_csv(ADDED / f"{name}.csv")


def row(table: pl.DataFrame, **match: object) -> dict:
    """The one row where the given columns have the given values."""
    return table.filter(*[pl.col(name) == value for name, value in match.items()]).row(
        0, named=True)  # fmt: skip


def curve() -> dict:
    table = study("curve").sort("span", "average_leverage")
    edges = (pl.col("step").str.extract_all(r"[\d.]+|inf").list.eval(
        pl.element().replace("inf", None).cast(pl.Float64)))  # fmt: skip
    table = table.with_columns(edges.list.first().alias("from"), edges.list.last().alias("to"))
    keep = ["from", "to", "batters", "miss", "margin", "average_leverage"]
    # The first step runs from minus infinity in the table, which means zero here.
    spans = {span: table.filter(pl.col("span") == span).select(keep).with_columns(
        pl.col("from").fill_null(0.0)).to_dicts() for span in ("2015 to 2025", "2026")}  # fmt: skip
    bands = {r["band"]: r for r in study("bands").filter(pl.col("span") == "2015 to 2025")
             .to_dicts()}  # fmt: skip
    high, low = bands["high"], bands["low"]
    gap = high["miss"] - low["miss"]
    # Big and small moments hold different batters, so their errors combine as independent.
    margin = sqrt(high["margin"] ** 2 + low["margin"] ** 2)
    return {"small_below": LOW_BELOW, "big_from": HIGH_FROM, "league": spans["2015 to 2025"],
            "check_2026": spans["2026"], "average": added("relief_average")["average"][0],
            "gap": {"value": gap, "low": gap - margin, "high": gap + margin,
                    "single": WOBA["single"] * 1000}}  # fmt: skip


def teams() -> dict:
    table = study("teams_2025_2026").sort("worst_rank")
    primary = row(study("jays"), kind="primary")
    rows = [{"team": r["team"], "name": NAMES[r["team"]], "rank": r["worst_rank"],
             "gap": r["against_average"], "low": r["against_average"] - WIDE * r["error"],
             "high": r["against_average"] + WIDE * r["error"], "batters": r["N_high"],
             "jays": r["team"] == JAYS} for r in table.to_dicts()]  # fmt: skip
    # The Jays row shows the primary test itself: the Jays against the other 29 teams.
    test = {"gap": primary["difference"], "low": primary["low"], "high": primary["high"]}
    rows = [r | test if r["jays"] else r for r in rows]
    chance = WIDE * sqrt((table["error"] ** 2).mean())
    repeats = dict(study("repeats").select("check", "correlation").rows())
    single = {r["test"]: {k: r[k] for k in ("difference", "low", "high")}
              for r in study("jays").to_dicts() if r["test"] in ("2025", "2026")}
    return {"teams": rows, "chance_band": chance, "jays_seasons": single,
            "outside_band": sum(abs(r["against_average"]) > chance for r in table.to_dicts()),
            "chance_share": study("spread")["chance_share"].item(),
            "repeat_odd_even": repeats["odd and even games"],
            "repeat_next_season": repeats["one season and the next"]}  # fmt: skip


def detectable() -> dict:
    primary = row(study("jays"), kind="primary")
    size = row(study("feasibility_sizes"), window="2025 and 2026")
    power = study("feasibility_power").filter(pl.col("window") == "2025 and 2026")
    return {"jays": {"value": primary["difference"], "low": primary["low"],
                     "high": primary["high"]},
            "detectable": size["detectable"], "limit": LIMIT,
            "power": [{"gap": r["planted"], "found": r["flagged"]} for r in power.to_dicts()]
            }  # fmt: skip


def champions() -> dict:
    table = study("champions")
    group, own = pl.len().over("season"), pl.col("value")
    against = table.with_columns(
        ((own * group - own.sum().over("season")) / (group - 1)).alias("difference"))
    test = study("champions_test").row(0, named=True)
    rows = [{"season": r["season"], "name": NAMES[r["team"]], "difference": r["difference"],
             "better": r["difference"] < 0}
            for r in against.filter("champion").sort("season").to_dicts()]  # fmt: skip
    if sum(r["better"] for r in rows) != test["better_than_rest"]:
        raise ValueError("the champions' count does not match champions_test.csv")
    jays = added("champions_jays").select("difference", "low", "high").row(0, named=True)
    return {"champions": rows, "better": test["better_than_rest"],
            "average": test["difference"], "chance_low": test["chance_low"],
            "chance_high": test["chance_high"], "jays_2025": jays}  # fmt: skip


def october_champions() -> dict:
    return {"groups": added("october_games_lost").to_dicts(),
            "champions": [r | {"name": NAMES[r["team"]]}
                          for r in added("champion_games_lost").to_dicts()],
            # The study's own rows count leads given up by relievers, not games lost.
            "study_rows": study("october_champions").to_dicts(),
            "study_jays": row(study("october_led"), who=JAYS)}  # fmt: skip


def october_series() -> list[dict]:
    """The Jays' three rounds in playing order. Games they led point at their place in led_games."""
    results, led = added("jays_october_results"), added("october_games")
    place = {gid: n for n, gid in enumerate(led["gid"])}
    lost = dict(zip(led["gid"], led["lost"], strict=True))
    if any(game["won"] == lost.get(game["gid"], 1 - game["won"]) for game in results.to_dicts()):
        raise ValueError("a game's real result does not match october_games.csv")
    rounds = []
    for kind, (name, needed) in ROUNDS.items():
        own = results.filter(pl.col("round") == kind).to_dicts()
        rounds.append({"name": name, "needed": needed, "opponent": NAMES[own[0]["opponent"]],
                       "games": [{"won": bool(game["won"]), "led": place.get(game["gid"])}
                                 for game in own]})  # fmt: skip
    return rounds


def october() -> dict:
    traces, turns = added("win_chance"), added("win_chance_turns")
    games = []
    for date, place in PLACES.items():
        line = traces.filter(pl.col("date") == date).sort("step")
        innings = line.group_by("inning").agg(pl.col("step").min()).sort("inning")
        games.append({"date": date, "place": place, "win": line["jays_win"].to_list(),
                      "innings": innings.rows(),
                      "starter_left": line.filter("starter_left")["step"].item(),
                      "turns": turns.filter(pl.col("date") == date).drop("date").to_dicts()
                      })  # fmt: skip
    led = {r["who"]: r for r in study("october_led").to_dicts()}
    conversion = row(study("october_jays"), test="lead conversion", kind="secondary")
    relievers = row(study("october_jays"), test="leads lost per batter", kind="secondary")
    tests = {r["test"]: r for r in study("tests").to_dicts()}
    keep = ["date", "opponent", "lead", "lost", "chance_lost"]
    return {"led_games": [r | {"opponent": NAMES[r["opponent"]]}
                          for r in added("october_games").select(keep).to_dicts()],
            "series": october_series(),
            "replay": {r["version"]: r for r in added("october_replay").to_dicts()},
            "losses": games, "led": led, "ahead": study("october_ahead").row(0, named=True),
            "conversion": conversion, "relievers": relievers,
            "relievers_corrected": tests["October leads lost per batter"]["holm"],
            "outings": study("jays_october_outings").height}  # fmt: skip


def leverage_examples() -> list[dict]:
    return added("leverage_examples").select("words", "detail", "leverage").to_dicts()


def build() -> dict[str, object]:
    return {"curve": curve(), "teams": teams(), "detectable": detectable(),
            "champions": champions(), "october_champions": october_champions(),
            "october": october(), "leverage_examples": leverage_examples()}  # fmt: skip


def load() -> dict:
    """The exported files, as the charts and the page use them."""
    return {file.stem: json.loads(file.read_text(encoding="utf8")) for file in OUT.glob("*.json")}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in build().items():
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf8")
        print(f"wrote {name}.json")


if __name__ == "__main__":
    main()
