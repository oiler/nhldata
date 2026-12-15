"""The game page's 5v5 lines and pairs (v3.7.0)."""
import sqlite3

import pandas as pd
import pytest

from browser import app  # noqa: F401 — registers pages so they can be imported
from browser import db
import browser.pages.game as game

UNITS = pd.DataFrame([
    {"gameId": 7, "team": "EDM", "kind": "F", "player1": 1, "player2": 2, "player3": 3,
     "seconds": 600, "stints": 9, "longest_stint": 70, "cf": 12, "ca": 8},
    {"gameId": 7, "team": "EDM", "kind": "F", "player1": 1, "player2": 2, "player3": 4,
     "seconds": 90, "stints": 3, "longest_stint": 40, "cf": 0, "ca": 0},
    {"gameId": 7, "team": "EDM", "kind": "D", "player1": 5, "player2": 6, "player3": None,
     "seconds": 900, "stints": 12, "longest_stint": 95, "cf": 15, "ca": 10},
    {"gameId": 7, "team": "SEA", "kind": "D", "player1": 8, "player2": 9, "player3": None,
     "seconds": 800, "stints": 10, "longest_stint": 80, "cf": 9, "ca": 11},
])
NAMES = {1: "McDavid", 2: "Draisaitl", 3: "Podkolzin", 4: "Hyman", 5: "Ekholm", 6: "Bouchard",
         8: "Dunn", 9: "Larsson"}


@pytest.fixture
def league(tmp_path, monkeypatch):
    path = tmp_path / "league.db"
    con = sqlite3.connect(path)
    UNITS.to_sql("units_5v5", con, index=False)
    pd.DataFrame([{"playerId": k, "lastName": v} for k, v in NAMES.items()]).to_sql(
        "players", con, index=False)
    con.close()
    monkeypatch.setattr(db, "league_db", lambda season: path)
    return path


def test_units_for_a_team_are_sorted_by_time_together_with_linked_names(league):
    rows = game.unit_rows(game.load_units(7, "2026"), "EDM", "F")
    assert [r["seconds"] for r in rows] == [600, 90]
    assert rows[0]["players"] == (
        "[McDavid](/player/1) · [Draisaitl](/player/2) · [Podkolzin](/player/3)")
    assert rows[0]["together"] == "10:00"


def test_cf_percent_and_per_60_are_computed_from_time_together(league):
    top = game.unit_rows(game.load_units(7, "2026"), "EDM", "F")[0]
    assert top["cf_pct"] == pytest.approx(0.6)
    assert top["cf60"] == pytest.approx(72.0)
    assert top["ca60"] == pytest.approx(48.0)


def test_per_60_is_blank_under_two_minutes_and_cf_percent_without_attempts(league):
    short = game.unit_rows(game.load_units(7, "2026"), "EDM", "F")[1]
    assert short["cf60"] is None and short["ca60"] is None
    assert short["cf_pct"] is None


def test_pairs_have_two_names(league):
    pair = game.unit_rows(game.load_units(7, "2026"), "EDM", "D")[0]
    assert pair["players"] == "[Ekholm](/player/5) · [Bouchard](/player/6)"


def test_the_section_is_left_out_when_the_table_is_missing(tmp_path, monkeypatch):
    path = tmp_path / "league.db"
    sqlite3.connect(path).close()
    monkeypatch.setattr(db, "league_db", lambda season: path)
    assert game.load_units(7, "2026") is None
    assert game.units_section(None, "EDM") is None


def test_the_section_holds_a_trio_table_and_a_pair_table(league):
    section = game.units_section(game.load_units(7, "2026"), "EDM")
    tables = [c for c in _walk(section) if type(c).__name__ == "DataTable"]
    assert [len(t.data) for t in tables] == [2, 1]


def _walk(component):
    yield component
    children = getattr(component, "children", None)
    for child in children if isinstance(children, list) else [children]:
        if child is not None and not isinstance(child, (str, int, float)):
            yield from _walk(child)
