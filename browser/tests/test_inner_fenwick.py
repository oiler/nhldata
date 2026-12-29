"""On-ice inner Fenwick on the pages (v3.11.0)."""
import pandas as pd

from browser import app  # noqa: F401 — registers pages so they can be imported

from browser.metrics import inner_fenwick_per60


def test_rates_and_share_over_the_covered_games():
    onice = pd.DataFrame({"gameId": [1, 2], "playerId": [5, 5], "inf": [6, 4], "ina": [3, 7]})
    toi = pd.DataFrame({"gameId": [1, 2, 3], "playerId": [5, 5, 5], "toi_seconds": [600, 600, 900]})
    out = inner_fenwick_per60(onice, toi).loc[5]
    # game 3 has no on-ice row, so its 900 seconds stay out of the denominator
    assert round(out.inf_per60, 6) == 30.0 and round(out.ina_per60, 6) == 30.0
    assert out.inf_pct == 0.5


def test_no_inner_attempts_leaves_the_share_blank():
    onice = pd.DataFrame({"gameId": [1], "playerId": [5], "inf": [0], "ina": [0]})
    toi = pd.DataFrame({"gameId": [1], "playerId": [5], "toi_seconds": [600]})
    assert pd.isna(inner_fenwick_per60(onice, toi).loc[5, "inf_pct"])


def test_an_older_onice_table_gives_nothing():
    onice = pd.DataFrame({"gameId": [1], "playerId": [5], "cf": [3], "ca": [2]})
    assert inner_fenwick_per60(onice, pd.DataFrame(columns=["gameId", "playerId", "toi_seconds"])).empty


def test_team_tables_put_inner_fenwick_after_the_starts():
    from browser.tests.test_team_starts import _columns, _players
    from browser.pages.team import _make_position_table
    df = _players(True).assign(inf_per60=[25.0], ina_per60=[20.0], inf_pct=[0.55])
    ids, data = _columns(_make_position_table(df, pos="D"))
    at = ids.index("dz")
    assert ids[at + 1:at + 4] == ["inf_per60", "ina_per60", "inf_pct"]
    assert data[0]["inf_pct"] == 0.55
