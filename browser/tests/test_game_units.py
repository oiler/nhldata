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


def _with_starts(league, units_have_starts=True):
    con = sqlite3.connect(league)
    if units_have_starts:
        con.execute("ALTER TABLE units_5v5 ADD COLUMN oz INTEGER DEFAULT 0")
        con.execute("ALTER TABLE units_5v5 ADD COLUMN nz INTEGER DEFAULT 0")
        con.execute("ALTER TABLE units_5v5 ADD COLUMN dz INTEGER DEFAULT 0")
        con.execute("UPDATE units_5v5 SET oz = 4, nz = 2, dz = 1 WHERE player3 = 3")
    pd.DataFrame([{"gameId": 7, "playerId": 1, "oz": 5, "nz": 3, "dz": 2},
                  {"gameId": 8, "playerId": 1, "oz": 9, "nz": 9, "dz": 9}]).to_sql(
        "starts_5v5", con, index=False)
    con.commit()
    con.close()


def _column_names(component):
    table = component.children if hasattr(component, "children") else component
    return [c["name"] for c in table.columns]


def test_units_carry_deployed_starts_when_league_db_has_them(league):
    _with_starts(league)
    units = game.load_units(7, "2026")
    top = game.unit_rows(units, "EDM", "F")[0]
    assert (top["oz"], top["nz"], top["dz"]) == (4, 2, 1)
    tables = [c for c in game.units_section(units, "EDM").children if hasattr(c, "children")
              and hasattr(getattr(c, "children"), "columns")]
    assert {"OZ", "NZ", "DZ"} <= set(_column_names(tables[0]))


def test_units_without_deployed_starts_leave_the_columns_out(league):
    units = game.load_units(7, "2026")
    assert "oz" not in game.unit_rows(units, "EDM", "F")[0]
    tables = [c for c in game.units_section(units, "EDM").children if hasattr(c, "children")
              and hasattr(getattr(c, "children"), "columns")]
    assert "OZ" not in _column_names(tables[0])


def test_load_starts_returns_the_games_starts_or_none(league):
    assert game.load_starts(7, "2026") is None
    _with_starts(league, units_have_starts=False)
    starts = game.load_starts(7, "2026")
    assert starts.set_index("playerId").loc[1].tolist() == [5, 3, 2]


def test_player_tables_show_deployed_starts_with_zero_for_a_skater_with_none(league):
    _with_starts(league, units_have_starts=False)
    players = pd.DataFrame([
        {"playerId": pid, "playerName": name, "team": "EDM", "position": "F", "toi_seconds": 600,
         "toi_share": 0.3, "itoi_pct": 0.8, "comp_fwd": 600, "comp_def": 600, "line_number": 1,
         "deployment_score": 1, "ppi_plus": 100.0, "game_wppi_plus": 100.0}
        for pid, name in ((1, "McDavid"), (2, "Draisaitl"))])
    merged = game.add_starts(players, game.load_starts(7, "2026"))
    assert merged.set_index("playerId")[["oz", "nz", "dz"]].loc[2].tolist() == [0, 0, 0]
    table = game._make_position_table(merged, "F")
    assert {"OZ", "NZ", "DZ"} <= set(_column_names(table))
    assert "OZ" not in _column_names(game._make_position_table(players, "F"))


def test_a_game_with_no_player_rows_is_left_as_it_is():
    starts = pd.DataFrame([{"playerId": 1, "oz": 1, "nz": 0, "dz": 0}])
    assert game.add_starts(pd.DataFrame(), starts).empty


def test_add_inner_counts_and_share():
    # v3.11.2: each skater's inner Fenwick in the game
    players = pd.DataFrame({"playerId": [1, 2, 3]})
    inner = pd.DataFrame({"playerId": [1, 2], "inf": [3, 0], "ina": [1, 0]})
    out = game.add_inner(players, inner).set_index("playerId")
    assert (out.loc[1, "inf"], out.loc[1, "ina"], out.loc[1, "inf_pct"]) == (3, 1, 0.75)
    assert pd.isna(out.loc[2, "inf_pct"])                      # on for none: share blank
    assert (out.loc[3, "inf"], out.loc[3, "ina"]) == (0, 0)    # no on-ice row: 0 and 0


def test_add_inner_leaves_an_older_league_db_alone():
    players = pd.DataFrame({"playerId": [1]})
    assert "inf" not in game.add_inner(players, None).columns


def test_unit_rows_carry_inner_fenwick_when_units_have_it():
    # v3.11.3: a unit's InF, InA, and InF% together
    units = pd.DataFrame([
        {"gameId": 7, "team": "EDM", "kind": "F", "player1": 1, "player2": 2, "player3": 3,
         "seconds": 300, "stints": 5, "longest_stint": 60, "cf": 6, "ca": 4, "inf": 3, "ina": 1,
         "name1": "A", "name2": "B", "name3": "C"},
        {"gameId": 7, "team": "EDM", "kind": "F", "player1": 4, "player2": 5, "player3": 6,
         "seconds": 100, "stints": 2, "longest_stint": 40, "cf": 1, "ca": 0, "inf": 0, "ina": 0,
         "name1": "D", "name2": "E", "name3": "F"},
    ])
    top, other = game.unit_rows(units, "EDM", "F")
    assert (top["inf"], top["ina"], top["inf_pct"]) == (3, 1, 0.75)
    assert other["inf_pct"] is None
    tables = [c for c in game.units_section(units, "EDM").children if hasattr(c, "children")
              and hasattr(getattr(c, "children"), "columns")]
    assert {"InF", "InA", "InF%"} <= set(_column_names(tables[0]))
