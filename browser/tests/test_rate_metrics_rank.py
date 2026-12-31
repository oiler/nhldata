"""The player page's rank minimum (v3.11.1)."""
import pandas as pd

from browser.metrics import rank_min_games


def _comp(games_by_team):
    return pd.DataFrame([{"team": t, "gameId": g} for t, n in games_by_team.items() for g in range(n)])


def test_a_third_of_the_median_teams_games_rounded_up():
    assert rank_min_games(_comp({"EDM": 41, "TOR": 40, "BOS": 42})) == 14   # 41 / 3 = 13.7
    assert rank_min_games(_comp({"EDM": 20, "TOR": 21, "BOS": 19})) == 7    # 20 / 3 = 6.7
    assert rank_min_games(_comp({"EDM": 39, "TOR": 39})) == 13             # exactly a third


def test_one_teams_schedule_doesnt_set_it():
    assert rank_min_games(_comp({"EDM": 3, "TOR": 30, "BOS": 30})) == 10


def test_short_ranges_and_empty_data_need_at_least_one_game():
    assert rank_min_games(_comp({"EDM": 1, "TOR": 2})) == 1
    assert rank_min_games(pd.DataFrame(columns=["team", "gameId"])) == 1
