"""league.db reads the position played (v3.10.0, D200)."""
import sqlite3

import pandas as pd

from pipeline.build_dbs.build_league_db import _flips_by_game, _listed_positions, _positions_here


def _conn(competition, stretches=None):
    conn = sqlite3.connect(":memory:")
    pd.DataFrame(competition).to_sql("competition", conn, index=False)
    if stretches is not None:
        pd.DataFrame(stretches, columns=["gameId", "playerId", "period", "start", "end", "position"]).to_sql(
            "positions_5v5", conn, index=False)
    return conn


def test_listed_positions_come_from_listed_position():
    conn = _conn({"gameId": [1, 1], "playerId": [5, 6], "position": ["F", "D"], "listed_position": ["D", "D"]})
    assert _listed_positions(conn) == {1: {5: "D", 6: "D"}}


def test_listed_positions_fall_back_to_position_before_v3_10():
    conn = _conn({"gameId": [1], "playerId": [5], "position": ["D"]})
    assert _listed_positions(conn) == {1: {5: "D"}}


def test_flips_cover_each_second_of_a_stretch_and_nothing_else():
    conn = _conn({"gameId": [1], "playerId": [5], "position": ["F"]}, [(1, 5, 2, 10, 12, "F")])
    flips = _flips_by_game(conn)
    assert set(flips[1]) == {(2, 10), (2, 11), (2, 12)}
    listed = {5: "D", 6: "D"}
    assert _positions_here(listed, flips[1], {"period": "2", "secondsIntoPeriod": "11"}) == {5: "F", 6: "D"}
    assert _positions_here(listed, flips[1], {"period": "2", "secondsIntoPeriod": "13"}) is listed


def test_no_positions_table_means_no_flips():
    assert _flips_by_game(_conn({"gameId": [1], "playerId": [5], "position": ["D"]})) == {}
