"""Deployed starts in the team page's skater tables (v3.10.4)."""
import pandas as pd

from browser import app  # noqa: F401 — registers pages so they can be imported

from browser.pages.team import _make_position_table


def _players(with_starts):
    df = pd.DataFrame({
        "playerId": [1], "playerName": ["A Player"], "games_played": [3], "total_goals": [1],
        "total_assists": [1], "total_points": [2], "p_per_60": [1.5], "toi_per_game": [900],
        "avg_comp_fwd": [600.0], "avg_comp_def": [800.0], "avg_toi_share": [0.3], "avg_itoi_pct": [0.8],
        "ppi": [2.7], "ppi_plus": [100.0], "wppi_plus": [100.0], "avg_line": [1.0],
        "fwd_deployment_rate": [100.0], "deployment_rate": [None],
    })
    if with_starts:
        df = df.assign(oz=[4], nz=[5], dz=[2])
    return df


def _columns(table_div):
    return [c["id"] for c in table_div.children.columns], table_div.children.data


def test_starts_follow_5v5_toi_in_both_tables():
    for pos in ("F", "D"):
        ids, data = _columns(_make_position_table(_players(True), pos=pos))
        at = ids.index("toi_display")
        assert ids[at + 1:at + 4] == ["oz", "nz", "dz"]
        assert (data[0]["oz"], data[0]["nz"], data[0]["dz"]) == (4, 5, 2)


def test_no_starts_columns_without_the_data():
    ids, _ = _columns(_make_position_table(_players(False), pos="F"))
    assert "oz" not in ids
