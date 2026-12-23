"""The position played on the pages (v3.10.0, D199, D200)."""
import pandas as pd

from browser.db import with_positions
from browser.metrics import position_note, position_split, season_positions


def test_the_season_position_is_the_one_with_most_5v5_seconds():
    df = pd.DataFrame({"playerId": [5, 5, 5], "position": ["F", "D", "D"],
                       "fwd_seconds": [700, 0, 0], "def_seconds": [0, 300, 300]})
    # Two of three games at D, but more seconds at F.
    assert season_positions(df)[5] == "F"


def test_a_tie_or_no_seconds_falls_back_to_most_games():
    tie = pd.DataFrame({"playerId": [5, 5, 5], "position": ["D", "D", "F"],
                        "fwd_seconds": [100, 100, 400], "def_seconds": [300, 300, 0]})
    assert season_positions(tie)[5] == "D"
    old = pd.DataFrame({"playerId": [5, 5, 6], "position": ["D", "D", "F"]})
    assert season_positions(old).to_dict() == {5: "D", 6: "F"}


def test_the_note_shows_time_at_each_position_and_the_listing():
    assert position_note("F", "D", 510, 234) == "F 8:30 \u00b7 D 3:54 (listed D)"
    assert position_note("F", "D", 653, 0) == "F 10:53 (listed D)"
    assert position_note("D", "F", 61, 600) == "F 1:01 \u00b7 D 10:00 (listed F)"


def test_no_note_at_the_listed_position_or_without_the_columns():
    assert position_note("D", "D", 0, 900) == ""
    assert position_note("F", "F", 900, 0) == ""
    assert position_note("D", None, None, None) == ""


def test_the_split_names_the_share_at_the_other_position():
    assert position_split("D", 4036, 19396) == "D, 17% of 5v5 at F"
    assert position_split("F", 68435, 669) == "F, 1% of 5v5 at D"
    assert position_split("D", 0, 19396) == "D"


def test_with_positions_adds_the_columns_only_when_the_db_has_them(monkeypatch):
    sql = "SELECT c.playerId, c.position, c.team FROM competition c"
    monkeypatch.setattr("browser.db.has_positions", lambda season: True)
    assert "c.listed_position, c.fwd_seconds, c.def_seconds," in with_positions(sql, "2026")
    monkeypatch.setattr("browser.db.has_positions", lambda season: False)
    assert with_positions(sql, "2026") == sql


def test_dual_label_at_ten_percent_at_the_other_position():
    from browser.metrics import position_labels
    df = pd.DataFrame({"playerId": [5, 6, 7, 8], "position": ["D", "D", "F", "F"],
                       "fwd_seconds": [100, 99, 900, 950], "def_seconds": [900, 901, 100, 50]})
    labels = position_labels(df, season_positions(df))
    assert labels.to_dict() == {5: "D/F", 6: "D", 7: "F/D", 8: "F"}


def test_no_dual_label_without_the_seconds():
    from browser.metrics import position_labels
    old = pd.DataFrame({"playerId": [5], "position": ["D"]})
    assert position_labels(old, season_positions(old)).to_dict() == {5: "D"}
