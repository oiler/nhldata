"""Season deployed starts on the player page and the skaters leaderboard (v3.9.0)."""
import pandas as pd

from browser.metrics import deployed_starts_totals


def test_totals_count_only_the_games_in_the_filtered_window():
    starts = pd.DataFrame([
        {"gameId": 1, "playerId": 7, "oz": 2, "nz": 3, "dz": 1},
        {"gameId": 2, "playerId": 7, "oz": 4, "nz": 0, "dz": 5},
        {"gameId": 3, "playerId": 7, "oz": 9, "nz": 9, "dz": 9},
        {"gameId": 1, "playerId": 8, "oz": 1, "nz": 1, "dz": 1},
    ])
    games = pd.DataFrame([{"gameId": 1, "playerId": 7}, {"gameId": 2, "playerId": 7},
                          {"gameId": 2, "playerId": 8}])
    out = deployed_starts_totals(starts, games)
    assert out.loc[7].tolist() == [6, 3, 6]
    assert 8 not in out.index


def test_no_starts_table_gives_an_empty_frame_with_the_columns():
    out = deployed_starts_totals(None, pd.DataFrame(columns=["gameId", "playerId"]))
    assert list(out.columns) == ["oz", "nz", "dz"] and out.empty
