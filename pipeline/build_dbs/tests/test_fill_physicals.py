"""fill_missing_physicals: a call-up's missing height and weight (v3.10.1)."""
import sqlite3

import pandas as pd

from pipeline.build_dbs.build_league_db import fill_missing_physicals

COLS = ["gameId", "playerId", "team", "position", "toi_seconds", "height_in", "weight_lbs", "heaviness",
        "weighted_forward_heaviness", "weighted_defense_heaviness", "weighted_team_heaviness"]


def _db(rows, players):
    conn = sqlite3.connect(":memory:")
    pd.DataFrame(rows, columns=COLS).to_sql("competition", conn, index=False)
    pd.DataFrame(players, columns=["playerId", "heightInInches", "weightInPounds"]).to_sql("players", conn, index=False)
    return conn


def _row(conn, pid, gid=1):
    values = conn.execute(f"SELECT {', '.join(COLS)} FROM competition WHERE playerId = ? AND gameId = ?",
                          (pid, gid)).fetchone()
    return dict(zip(COLS, values))


# Game 1, EDM: forwards 1 (72 in, 200 lb, 600 s) and 2 (missing, 300 s); defenseman 3 (75 in, 225 lb, 900 s).
ROWS = [
    (1, 1, "EDM", "F", 600, 72, 200, round(200 / 72, 4), 0, 0, 0),
    (1, 2, "EDM", "F", 300, 0, 0, 0.0, 0, 0, 0),
    (1, 3, "EDM", "D", 900, 75, 225, 3.0, 0, 0, 0),
    (2, 1, "EDM", "F", 500, 72, 200, round(200 / 72, 4), 7, 7, 7),
]
PLAYERS = [(1, 72, 200), (2, 70, 210), (3, 75, 225)]


def test_a_missing_height_and_weight_come_from_the_players_table():
    conn = _db(ROWS, PLAYERS)
    fill_missing_physicals(conn)
    r = _row(conn, 2)
    assert (r["height_in"], r["weight_lbs"], r["heaviness"]) == (70, 210, 3.0)


def test_the_games_team_heaviness_is_recomputed_by_position():
    conn = _db(ROWS, PLAYERS)
    fill_missing_physicals(conn)
    fwd = round((200 / 72 * 600 + 3.0 * 300) / 900, 4)
    team = round((200 / 72 * 600 + 3.0 * 300 + 3.0 * 900) / 1800, 4)
    for pid in (1, 2, 3):
        r = _row(conn, pid)
        assert (r["weighted_forward_heaviness"], r["weighted_defense_heaviness"],
                r["weighted_team_heaviness"]) == (fwd, 3.0, team)


def test_a_game_with_nothing_missing_is_left_alone():
    conn = _db(ROWS, PLAYERS)
    fill_missing_physicals(conn)
    r = _row(conn, 1, gid=2)
    assert (r["weighted_forward_heaviness"], r["weighted_team_heaviness"]) == (7, 7)


def test_a_height_already_there_isnt_overwritten():
    # Player 1's file said 72 in when scored; the players table now says 73.
    conn = _db(ROWS, [(1, 73, 205), (2, 70, 210), (3, 75, 225)])
    fill_missing_physicals(conn)
    assert (_row(conn, 1)["height_in"], _row(conn, 1)["weight_lbs"]) == (72, 200)


def test_a_player_missing_from_the_players_table_stays_out_of_the_team_heaviness():
    conn = _db(ROWS, [(1, 72, 200), (3, 75, 225)])
    fill_missing_physicals(conn)
    assert _row(conn, 2)["height_in"] == 0
    assert _row(conn, 1)["weighted_forward_heaviness"] == 0  # no game was touched


def test_no_players_table_skips_the_step():
    conn = sqlite3.connect(":memory:")
    pd.DataFrame(ROWS, columns=COLS).to_sql("competition", conn, index=False)
    fill_missing_physicals(conn)
    assert conn.execute("SELECT height_in FROM competition WHERE playerId = 2").fetchone() == (0,)
