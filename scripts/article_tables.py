"""Work out the few numbers the article's visuals need that the study tables do not hold.

Reads the study's cached data and calls its code unchanged. Writes to docs/article/tables.

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at "www.retrosheet.org".
"""

import argparse
from pathlib import Path

import numpy as np
import polars as pl

from pull_timing import bullpen_study as study
from pull_timing import leverage, october, winexp
from pull_timing.config import data_dir
from pull_timing.game7 import names
from pull_timing.plays import read_table

DOCS = Path(__file__).resolve().parents[1] / "docs"
STUDY_TABLES = DOCS / "leverage-study" / "tables"
OUT = DOCS / "article" / "tables"
SEASON = 2025
CLOSE = 1e-4  # study tables are saved to five decimals
DRAWS = 100_000

# Made-up situations, not taken from any game: words, inning, half, outs, runners (1, 2 and 4
# for first, second and third), home lead. The team pitching is the one described as leading.
EXAMPLES = [
    ("5th inning, 9-1 game", "nobody on, nobody out", 5, 0, 0, 0, 8),
    ("9th inning, three-run lead", "nobody on, nobody out", 9, 0, 0, 0, 3),
    ("4th inning, tie game", "nobody on, nobody out", 4, 0, 0, 0, 0),
    ("7th inning, tie game", "nobody on, nobody out", 7, 0, 0, 0, 0),
    ("9th inning, tie game, bases loaded", "bottom half, two out", 9, 1, 2, 7, 0),
]


def study_table(name: str) -> pl.DataFrame:
    return pl.read_csv(STUDY_TABLES / f"{name}.csv")


def check(name: str, found: float, saved: float) -> None:
    """Stop if a rebuilt number drifts from the one the study published."""
    if abs(found - saved) > CLOSE:
        raise ValueError(f"{name}: rebuilt {found:.5f}, but the study saved {saved:.5f}")


def is_jays() -> pl.Expr:
    return (pl.col("season") == SEASON) & (pl.col("team") == study.JAYS)


def leverage_examples(table: winexp.Table) -> pl.DataFrame:
    rows = []
    for words, detail, inning, half, outs, runners, lead in EXAMPLES:
        swing = table.swing[0, inning - 1, half, outs * 8 + runners, lead + winexp.MAX_LEAD]
        rows.append({"words": words, "detail": detail, "inning": inning, "outs": outs,
                     "lead": lead, "leverage": float(swing / table.average_swing)})  # fmt: skip
    return pl.DataFrame(rows)


def chance_of_losing(led: pl.DataFrame) -> pl.DataFrame:
    """Each led game with its chance of being lost, in the main version and without the control."""
    main = october.expect(led, "won", [*october.GAME_TERMS, "relievers"])
    plain = october.expect(led, "won", october.GAME_TERMS)
    return main.with_columns(
        (1 - pl.col("chance")).alias("chance_lost"),
        (1 - plain["chance"]).alias("chance_lost_no_control"),
        (pl.col("won") == 0).cast(int).alias("lost"),
    )


def jays_led_games(led: pl.DataFrame, plays: pl.DataFrame) -> pl.DataFrame:
    opponents = plays.filter(is_jays()).select("gid", "batteam").unique()
    return led.filter(is_jays()).join(opponents, on="gid").sort("date").select(
        "date", "gid", pl.col("batteam").alias("opponent"), "lead", "lost", "chance_lost",
        "chance_lost_no_control")  # fmt: skip


def at_least(chances: list[float], count: int) -> float:
    """Chance that at least this many of several separate events happen."""
    spread = np.array([1.0])
    for chance in chances:
        spread = np.convolve(spread, [1 - chance, chance])
    return float(spread[count:].sum())


def replay_summary(games: pl.DataFrame) -> pl.DataFrame:
    lost = games["lost"].sum()
    return pl.DataFrame([
        {"version": version, "games": games.height, "lost": lost,
         "expected": games[column].sum(), "this_many_or_more": at_least(games[column], lost)}
        for version, column in (("main", "chance_lost"), ("no control", "chance_lost_no_control"))
    ])  # fmt: skip


def champion_games(led: pl.DataFrame, teams: pl.DataFrame) -> pl.DataFrame:
    return led.join(teams.filter("champion"), on=october.TEAM).group_by(october.TEAM).agg(
        pl.len().alias("led"), pl.col("lost").sum(), pl.col("chance_lost").sum().alias("expected")
    ).sort("season")  # fmt: skip


def lost_groups(led: pl.DataFrame, teams: pl.DataFrame) -> pl.DataFrame:
    """Games lost from ahead against expected, with a range over team postseasons."""
    who = (pl.when(is_jays()).then(pl.lit("Blue Jays, 2025"))
           .when("champion").then(pl.lit("Champions")).otherwise(pl.lit("Other playoff teams")))
    rng = np.random.default_rng(leverage.SEED)
    rows = []
    for (group,), own in led.join(teams, on=october.TEAM).group_by(
            who.alias("group"), maintain_order=True):  # fmt: skip
        lost, chance = own["lost"].sum(), own["chance_lost"].to_numpy()
        made_up = np.zeros(DRAWS, dtype=int)
        for one in chance:
            made_up += rng.random(DRAWS) < one
        tail = min((made_up <= lost).mean(), (made_up >= lost).mean())
        low, high = np.percentile(made_up, [2.5, 97.5])
        rows.append({"group": group, "teams": own.select(october.TEAM).n_unique(),
                     "led": own.height, "lost": lost, "expected": chance.sum(),
                     "ratio": lost / chance.sum(), "chance_low": low, "chance_high": high,
                     "p_value": min(1.0, 2 * tail)})  # fmt: skip
    return pl.DataFrame(rows).sort("group")


def turning_words(row: dict) -> str:
    """How the Jays stood after the play. In the 9th or later on the road, falling behind ends it."""
    if row["lost"] and row["out_runs"] == row["lead"]:
        return "tied"
    is_walk_off = row["vis_home"] == 1 and row["inning"] >= winexp.REGULATION
    return "over" if is_walk_off else "behind"


def win_chance_traces(plays: pl.DataFrame, people: pl.DataFrame
                      ) -> tuple[pl.DataFrame, pl.DataFrame]:  # fmt: skip
    """The Jays' win chance before each batter in the games they lost from ahead, and the turns."""
    games = october.lead_games(plays).filter(is_jays(), "led", pl.col("won") == 0)
    lines, turns = [], []
    for gid, date in games.sort("date").select("gid", "date").rows():
        game = plays.filter(pl.col("gid") == gid).sort("inning", "vis_home", "pa_number")
        home = pl.col("home_win") if gid.startswith(study.JAYS) else 1 - pl.col("home_win")
        game = game.with_row_index("step").with_columns(home.alias("jays_win"))
        after = game.filter("relief", pl.col("team") == study.JAYS)
        line = game.select(pl.lit(str(date)).alias("date"), pl.col("step").cast(int), "inning",
                           pl.col("vis_home").alias("half"), "jays_win")  # fmt: skip
        end = line.tail(1).with_columns(pl.col("step") + 1, jays_win=pl.lit(0.0))
        lines.append(pl.concat([line, end]).with_columns(
            (pl.col("step") == after["step"][0]).alias("starter_left")))  # fmt: skip
        gave_up_tie = (pl.col("lead") == 0) & (pl.col("out_runs") > 0)
        turns.append(after.filter(pl.col("lost") | gave_up_tie).with_columns(
            pl.lit(str(date)).alias("date")))  # fmt: skip
    found = pl.concat(turns)
    for role in ("pitcher", "batter"):
        found = found.join(people.rename({"id": role, "name": f"{role}_name"}), on=role, how="left")
    found = found.sort("date", "step").with_columns(
        pl.struct("lost", "lead", "out_runs", "vis_home", "inning").map_elements(turning_words, pl.String).alias("left"))
    return pl.concat(lines), found.select(
        "date", (pl.col("step").cast(int) + 1).alias("step"), "inning", "outs_pre", "out_kind",
        "out_runs", "pitcher_name", "batter_name", "left")  # fmt: skip


def champions_measure_jays(root: Path) -> pl.DataFrame:
    """The 2025 Jays on the measure used for champions, with a 95% range over games.

    Big-moment results against that year's other playoff teams, without allowing for how good the
    relievers are. Games are resampled the way the primary test does it.
    """
    rows = leverage.load_rows(root)
    level = leverage.expected(rows, rows["woba"].to_numpy(), leverage.WITHOUT_RELIEVER)
    teams = study_table("champions").filter(pl.col("season") == SEASON)
    high = rows.with_columns((pl.col("woba") - pl.Series(level)).alias("miss")).filter(
        pl.col("season") == SEASON, pl.col("gametype") == "regular", pl.col("band") == "high",
        ~pl.col("starter_role"), pl.col("team").is_in(teams["team"].to_list()),
    )  # fmt: skip
    game = high["gid"].rank("dense").to_numpy().astype(int) - 1
    size = int(game.max()) + 1
    weights = np.random.default_rng(leverage.SEED).poisson(1.0, (leverage.DRAWS, size))
    actual, drawn = {}, {}
    for team, saved in teams.select("team", "value").rows():
        own = (high["team"] == team).to_numpy()
        total = np.bincount(game[own], high["miss"].to_numpy()[own], size) / leverage.POINT
        count = np.bincount(game[own], minlength=size)
        actual[team] = total.sum() / count.sum()
        drawn[team] = (weights @ total) / (weights @ count)
        check(f"{SEASON} {team} in big moments", actual[team], saved)
    rest = [team for team in actual if team != study.JAYS]
    difference = actual[study.JAYS] - np.mean([actual[team] for team in rest])
    spread = drawn[study.JAYS] - np.mean([drawn[team] for team in rest], axis=0)
    low, high_end = np.percentile(spread, [2.5, 97.5])
    return pl.DataFrame([{"season": SEASON, "team": study.JAYS, "difference": difference,
                          "low": low, "high": high_end}])  # fmt: skip


def check_october(games: pl.DataFrame, turns: pl.DataFrame) -> None:
    """The rebuilt October rows must match what the study saved."""
    saved = study_table("october_won").filter(is_jays()).row(0, named=True)
    check("expected October wins", games.height - games["chance_lost"].sum(), saved["expected"])
    same = ["date", "inning", "outs_pre", "out_kind", "out_runs", "pitcher_name", "batter_name"]
    points = study_table("turning_points")
    if turns.select(same).rows() != points.select(same).rows():
        raise ValueError("the turning points no longer match turning_points.csv")


def losses_from_ahead(games: pl.DataFrame) -> pl.DataFrame:
    """Every postseason team's losses, and how many began with a lead when the starter left."""
    return games.filter(pl.col("won") == 0).group_by(october.TEAM).agg(
        pl.len().alias("losses"), pl.col("led").sum().alias("ahead")
    ).sort(["ahead", *october.TEAM], descending=[True, False, False])  # fmt: skip


def october_part(root: Path) -> dict[str, pl.DataFrame]:
    plays = october.load_plays(root)
    teams = study_table("playoff_teams").with_columns(pl.col("season").cast(plays["season"].dtype))
    all_games = october.lead_games(plays)
    led = chance_of_losing(all_games.filter("led"))
    games = jays_led_games(led, plays)
    traces, turns = win_chance_traces(plays, names(read_table(root, SEASON, "allplayers")))
    check_october(games, turns)
    return {
        "october_games": games,
        "october_replay": replay_summary(games),
        "october_games_lost": lost_groups(led, teams),
        "october_losses_from_ahead": losses_from_ahead(all_games),
        "champion_games_lost": champion_games(led, teams),
        "win_chance": traces,
        "win_chance_turns": turns,
    }


def jays_october_results(root: Path) -> pl.DataFrame:
    """Every Jays postseason game, with its round and whether they won it."""
    home, away = pl.col("hometeam") == study.JAYS, pl.col("visteam") == study.JAYS
    games = read_table(root, SEASON, "gameinfo").filter(
        (pl.col("gametype") != "regular") & (home | away)).sort("date", "number")  # fmt: skip
    return games.select(
        pl.col("date").str.to_date("%Y%m%d"), "gid", pl.col("gametype").alias("round"),
        pl.when(home).then("visteam").otherwise("hometeam").alias("opponent"),
        (pl.col("wteam") == study.JAYS).cast(int).alias("won"))  # fmt: skip


def relief_average(root: Path) -> pl.DataFrame:
    """Average wOBA over the batters behind the 2015 to 2025 leverage curve."""
    rows = leverage.load_rows(root).filter(
        pl.col("gametype") == "regular", ~pl.col("starter_role"), pl.col("season") <= SEASON)
    curve = study_table("curve").filter(pl.col("span") == "2015 to 2025")
    check("batters behind the curve", rows.height, curve["batters"].sum())
    return rows.select(pl.len().alias("batters"), pl.col("woba").mean().alias("average"))


PARTS = {
    "examples": lambda root: {
        "leverage_examples": leverage_examples(winexp.load_table(root))},
    "october": october_part,
    "results": lambda root: {"jays_october_results": jays_october_results(root)},
    "average": lambda root: {"relief_average": relief_average(root)},
    "champions": lambda root: {"champions_jays": champions_measure_jays(root)},
}  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description="Work out the tables the article adds.")
    parser.add_argument("parts", nargs="*", metavar="part",
                        help=f"which to redo: {', '.join(PARTS)} (default: all)")  # fmt: skip
    chosen = parser.parse_args().parts or list(PARTS)
    if unknown := set(chosen) - set(PARTS):
        parser.error(f"unknown part: {', '.join(sorted(unknown))}")
    OUT.mkdir(parents=True, exist_ok=True)
    for part in chosen:  # one at a time, because each needs a lot of memory
        for name, table in PARTS[part](data_dir()).items():
            table.write_csv(OUT / f"{name}.csv", float_precision=5)
            print(name, table.height)


if __name__ == "__main__":
    main()
