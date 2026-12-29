import pandas as pd

from research.inner_fenwick.analyze import shares, team_games, verdict


def _attempts():
    rows = [
        # game 1: EDM 3 attempts (1 blocked, 1 inner goal), CGY 1 outer shot
        ("2025", 1, "2025-10-07", "EDM", "CGY", "shot-on-goal", False, 70, "O"),
        ("2025", 1, "2025-10-07", "EDM", "CGY", "goal", False, -80, "O"),
        ("2025", 1, "2025-10-07", "EDM", "CGY", "blocked-shot", True, 75, "D"),
        ("2025", 1, "2025-10-07", "CGY", "EDM", "missed-shot", False, 40, "O"),
        # game 2: CGY one inner shot
        ("2025", 2, "2025-10-09", "CGY", "EDM", "shot-on-goal", False, 60, "O"),
    ]
    df = pd.DataFrame(rows, columns=["season", "gameId", "gameDate", "team", "opponent", "type", "blocked", "x", "zone"])
    inner = (~df.blocked) & (df.zone == "O") & (df.x.abs() >= 54)
    return df, inner


def test_team_games_counts_for_and_against_and_numbers_the_games():
    games = team_games(*_attempts())
    edm1 = games[(games.team == "EDM") & (games.gameId == 1)].iloc[0]
    assert (edm1.c_for, edm1.f_for, edm1.i_for, edm1.g_for) == (3, 2, 2, 1)
    assert (edm1.c_against, edm1.f_against, edm1.i_against) == (1, 1, 0)
    assert games[games.team == "EDM"].n.tolist() == [1, 2]


def test_shares_over_a_subset_of_games():
    games = team_games(*_attempts())
    s = shares(games, games.n == 1).loc[("2025", "EDM")]
    assert (s.cf, s.ff, s["if"], s.gf) == (0.75, 2 / 3, 1.0, 1.0)


def test_verdict_rule():
    def res(rif, rcf, rff, lo_cf, lo_ff):
        return {"predicts_gf": {"if": {"r": rif}, "cf": {"r": rcf}, "ff": {"r": rff}},
                "difference": {"if_minus_cf": {"lo": lo_cf}, "if_minus_ff": {"lo": lo_ff}}}
    assert verdict(res(0.5, 0.4, 0.4, 0.01, 0.02)) == "passes"
    assert verdict(res(0.5, 0.4, 0.4, -0.01, 0.02)) == "promising"
    assert verdict(res(0.39, 0.4, 0.3, 0.1, 0.1)) == "fails"
