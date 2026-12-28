"""Tests for the article scripts, on small made-up inputs and the saved tables."""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import article_charts
import article_tables
import article_text
import build_article
import export_article_data
import verify_article_numbers as verify

ARTICLE = (ROOT / "article.md").read_text(encoding="utf8")


@pytest.fixture(scope="module")
def data():
    return json.loads(json.dumps(export_article_data.build()))


@pytest.mark.parametrize(("value", "words"), [(23.1, "+23"), (-10.9, "−11"), (-0.3, "0")])
def test_points_always_carry_a_sign(value, words):
    assert article_text.points(value) == words


@pytest.mark.parametrize(("number", "words"), [(1, "1st"), (11, "11th"), (22, "22nd"), (23, "23rd")])
def test_ordinals(number, words):
    assert article_text.ordinal(number) == words


def test_chance_of_several_separate_events():
    assert article_tables.at_least([0.5, 0.5], 1) == pytest.approx(0.75)
    assert article_tables.at_least([1.0, 0.0, 0.2], 2) == pytest.approx(0.2)


def test_a_drifted_number_stops_the_tables():
    article_tables.check("same", 1.00001, 1.0)
    with pytest.raises(ValueError, match="rebuilt 1.1"):
        article_tables.check("moved", 1.1, 1.0)


def test_only_a_run_on_the_road_late_ends_the_game():
    turn = {"lost": False, "lead": 0, "out_runs": 1, "vis_home": 1, "inning": 18}
    assert article_tables.turning_words(turn) == "over"
    assert article_tables.turning_words(turn | {"vis_home": 0}) == "behind"
    assert article_tables.turning_words(turn | {"lost": True, "lead": 1}) == "tied"


def test_every_article_number_matches_the_tables(data):
    assert verify.failures(ARTICLE, verify.all_checks(data)) == []


def test_a_wrong_article_number_is_caught(data):
    wrong = ARTICLE.replace("-11 points, range", "-21 points, range")
    failed = verify.failures(wrong, verify.all_checks(data))
    assert [check[0] for check in failed] == ["Jays gap (primary test)"]


def test_games_from_ahead_add_up_across_groups(data):
    groups = data["october_champions"]["groups"]
    led = data["october"]["led"]
    assert sum(g["led"] for g in groups) == led["TOR"]["led"] + led["others"]["led"]
    assert sum(g["lost"] for g in groups) == led["TOR"]["led_and_lost"] + led["others"]["led_and_lost"]


def test_markdown_becomes_safe_html():
    html = build_article.inline("**bold** *it* `a_*b*` [x](https://a.b/c?d=1&e=2) <script>")
    assert "<strong>bold</strong> <em>it</em> <code>a_*b*</code>" in html
    assert '<a href="https://a.b/c?d=1&amp;amp;e=2">' not in html
    assert '<a href="https://a.b/c?d=1&amp;e=2">x</a>' in html and "&lt;script&gt;" in html


def test_unfinished_placeholders_are_flagged():
    assert build_article.inline("see [repo link]") == "see <mark>[repo link]</mark>"


def test_page_replaces_every_marker_once(data):
    page = build_article.page(ARTICLE, data)
    assert not re.search(r"\[(CHART|INTERACTIVE|COLLAPSIBLE)", page)
    for name in article_text.WORDS:
        assert page.count(f'data-chart="{name}"') == 1 + (name in "chart-3-all-teams")
    for name in build_article.INTERACTIVES.values():
        assert page.count(f'data-interactive="{name}"') == 1
    assert "copyrighted by Retrosheet" in page


def test_page_stops_when_chart_5_has_no_home(data):
    with pytest.raises(ValueError, match="cannot place Chart 5"):
        build_article.body(ARTICLE.replace(build_article.CHART_5_AFTER, "Moved."), data)


def test_shared_images_carry_the_notice(data):
    svgs = [article_charts.share_image(data)]
    for name, words in article_text.WORDS.items():
        svgs.append(article_charts.to_share(name, data, words(data), article_charts.LIGHT)[0])
    for svg in svgs:
        assert "copyrighted by Retrosheet" in " ".join(re.findall(r">([^<]+)</text>", svg))


def test_no_long_dashes_in_new_files():
    files = [*(ROOT / "scripts").glob("*article*.py"), *(ROOT / "site" / "article").rglob("*.*"),
             *(ROOT / "docs" / "article").rglob("*.*"), Path(__file__)]  # fmt: skip
    readable = [f for f in files if f.suffix in {".py", ".js", ".css", ".html", ".json", ".csv",
                                                 ".svg", ".md"}]  # fmt: skip
    found = [f.name for f in readable if re.search("[\u2013\u2014]", f.read_text(encoding="utf8"))]
    assert found == []


def test_series_match_the_real_october(data):
    rounds = data["october"]["series"]
    assert [(r["name"], sum(g["won"] for g in r["games"]), len(r["games"])) for r in rounds] == [
        ("ALDS", 3, 4), ("ALCS", 4, 7), ("World Series", 3, 7)]  # fmt: skip
    places = [g["led"] for r in rounds for g in r["games"] if g["led"] is not None]
    assert places == list(range(len(data["october"]["led_games"])))
