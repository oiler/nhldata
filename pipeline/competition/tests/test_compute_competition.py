# pipeline/competition/tests/test_compute_competition.py
import csv
from pathlib import Path

import pytest


from pipeline.competition.compute_competition import build_lookups


def test_build_lookups_positions():
    plays_data = {
        "homeTeam": {"id": 1, "abbrev": "EDM"},
        "awayTeam": {"id": 2, "abbrev": "CGY"},
        "rosterSpots": [
            {"playerId": 100, "positionCode": "C",  "teamId": 1},
            {"playerId": 200, "positionCode": "L",  "teamId": 1},
            {"playerId": 300, "positionCode": "R",  "teamId": 2},
            {"playerId": 400, "positionCode": "D",  "teamId": 2},
            {"playerId": 500, "positionCode": "G",  "teamId": 1},
        ],
    }
    positions, teams = build_lookups(plays_data)

    assert positions[100] == "F"  # C → F
    assert positions[200] == "F"  # L → F
    assert positions[300] == "F"  # R → F
    assert positions[400] == "D"  # D → D
    assert positions[500] == "G"  # G kept as-is


def test_build_lookups_teams():
    plays_data = {
        "homeTeam": {"id": 1, "abbrev": "EDM"},
        "awayTeam": {"id": 2, "abbrev": "CGY"},
        "rosterSpots": [
            {"playerId": 100, "positionCode": "C", "teamId": 1},
            {"playerId": 400, "positionCode": "D", "teamId": 2},
        ],
    }
    positions, teams = build_lookups(plays_data)

    assert teams[100] == "EDM"
    assert teams[400] == "CGY"


def test_build_lookups_unknown_position_defaults_to_forward():
    plays_data = {
        "homeTeam": {"id": 1, "abbrev": "EDM"},
        "awayTeam": {"id": 2, "abbrev": "CGY"},
        "rosterSpots": [
            {"playerId": 999, "positionCode": "X", "teamId": 1},  # unknown code
            {"playerId": 998, "teamId": 1},                        # missing key
        ],
    }
    positions, teams = build_lookups(plays_data)
    assert positions[999] == "F", "Unknown code should default to F"
    assert positions[998] == "F", "Missing positionCode should default to F"


from pipeline.competition.compute_competition import compute_game_toi, compute_total_toi


def test_compute_total_toi_counts_all_situations():
    """compute_total_toi counts seconds in non-5v5 rows (unlike compute_game_toi)."""
    rows = [
        {"situationCode": "1441", "awaySkaters": "1|2|3|4",   "homeSkaters": "6|7|8|9"},
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    total = compute_total_toi(rows)
    # Player 1 appears in both rows → 2 seconds total
    assert total[1] == 2
    # Player 5 only in 1551 → 1 second
    assert total[5] == 1
    # Player 6 in both rows → 2 seconds
    assert total[6] == 2


def test_compute_total_toi_includes_5v5():
    """total_toi >= game_toi for the same data."""
    rows = [
        {"situationCode": "1441", "awaySkaters": "1|2|3|4",   "homeSkaters": "6|7|8|9"},
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    game_toi = compute_game_toi(rows)
    total = compute_total_toi(rows)
    for pid in game_toi:
        assert total[pid] >= game_toi[pid], f"Player {pid}: total {total[pid]} < game {game_toi[pid]}"


def test_compute_game_toi_counts_seconds():
    # 3 identical rows — each player should accumulate 3 seconds
    row = {
        "situationCode": "1551",
        "awaySkaters": "1|2|3|4|5",
        "homeSkaters": "6|7|8|9|10",
    }
    rows = [row, row, row]
    toi = compute_game_toi(rows)

    for pid in range(1, 11):
        assert toi[pid] == 3, f"Player {pid} expected 3s, got {toi.get(pid)}"


def test_compute_game_toi_ignores_non_5v5():
    rows = [
        {"situationCode": "1441", "awaySkaters": "1|2|3|4",   "homeSkaters": "6|7|8|9"},
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    toi = compute_game_toi(rows)

    # Player 5 and 10 only appear in the 1551 row → 1 second each
    assert toi.get(5) == 1
    assert toi.get(10) == 1
    # Players 1-4 and 6-9 appear in both rows but only 1551 is scored → 1 second each
    assert toi.get(1) == 1


from pipeline.competition.compute_competition import score_game


def test_score_game_single_row():
    rows = [{
        "situationCode": "1551",
        "awaySkaters": "1|2|3|4|5",
        "homeSkaters": "6|7|8|9|10",
    }]
    toi = {1: 10, 2: 8, 3: 6, 4: 12, 5: 9,
           6: 20, 7: 15, 8: 5, 9: 18, 10: 14}
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 8: "F", 9: "D", 10: "D"}

    result = score_game(rows, toi, positions)

    # Away player 1: opp fwd mean=(20+15+5)/3, opp def mean=(18+14)/2
    assert abs(result[1]["comp_fwd"] - 40/3) < 0.001
    assert abs(result[1]["comp_def"] - 16.0) < 0.001

    # Home player 6: opp fwd mean=(10+8+6)/3, opp def mean=(12+9)/2
    assert abs(result[6]["comp_fwd"] - 8.0) < 0.001
    assert abs(result[6]["comp_def"] - 10.5) < 0.001


def test_score_game_skips_non_5v5():
    rows = [
        {"situationCode": "1441", "awaySkaters": "1|2|3|4",   "homeSkaters": "6|7|8|9"},
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    toi = {i: 10 for i in range(1, 11)}
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 8: "F", 9: "D", 10: "D"}

    result = score_game(rows, toi, positions)

    # Player 5 only appears in the 1551 row, so result should exist
    assert 5 in result
    assert 1 in result
    # Score only reflects the 1551 row (3 opposing forwards each at 10s)
    assert abs(result[5]["comp_fwd"] - (10 + 10 + 10) / 3) < 0.001


from pipeline.competition.compute_competition import run_game
from pipeline.paths import data_dir


@pytest.mark.requires_data
def test_run_game_produces_output():
    """Integration test using real 2025 game data from the repo's data/ tree.

    compute_competition finds data/ through pipeline.paths, so the working directory
    doesn't matter.
    """
    game_number = 1
    season = "2025"
    output_path = data_dir() / "2025" / "generated" / "competition" / "2025020001.csv"

    # Clean up before test
    if output_path.exists():
        output_path.unlink()

    run_game(game_number, season)

    assert output_path.exists(), "Output CSV was not created"

    with open(output_path) as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) > 0, "Output CSV is empty"

    # Check required columns
    required = {"gameId", "playerId", "team", "position", "toi_seconds", "total_toi_seconds",
                "comp_fwd", "comp_def", "pct_vs_top_fwd", "pct_vs_top_def",
                "height_in", "weight_lbs", "heaviness",
                "weighted_forward_heaviness", "weighted_defense_heaviness", "weighted_team_heaviness",
                "line_number", "deployment_score"}
    assert required.issubset(set(rows[0].keys())), f"Missing columns: {required - set(rows[0].keys())}"

    # comp_fwd and comp_def must be non-negative (0.0 is valid for edge cases)
    for row in rows:
        assert float(row["comp_fwd"]) >= 0.0, f"Player {row['playerId']} has negative comp_fwd"
        assert float(row["comp_def"]) >= 0.0, f"Player {row['playerId']} has negative comp_def"

    # position values must be F or D (no goalies in output)
    for row in rows:
        assert row["position"] in {"F", "D"}, f"Unexpected position value: {row['position']}"

    # Both F and D have line_number 1–4
    fwds = [r for r in rows if r["position"] == "F"]
    defs = [r for r in rows if r["position"] == "D"]

    assert all(r["line_number"] and r["line_number"] in {"1", "2", "3", "4"} for r in fwds), \
        "All forwards should have line_number 1-4"
    assert all(r["line_number"] and r["line_number"] in {"1", "2", "3", "4"} for r in defs), \
        "All D should have pair_number (line_number) 1-4"

    # Both F and D have deployment_score >= 0
    assert all(int(r["deployment_score"]) >= 0 for r in defs if r["deployment_score"]), \
        "D deployment_score must be non-negative"
    assert all(int(r["deployment_score"]) >= 0 for r in fwds if r["deployment_score"]), \
        "F deployment_score must be non-negative"

    # pct columns must be in [0.0, 1.0]
    for row in rows:
        assert 0.0 <= float(row["pct_vs_top_fwd"]) <= 1.0, \
            f"Player {row['playerId']} pct_vs_top_fwd out of range: {row['pct_vs_top_fwd']}"
        assert 0.0 <= float(row["pct_vs_top_def"]) <= 1.0, \
            f"Player {row['playerId']} pct_vs_top_def out of range: {row['pct_vs_top_def']}"

    # At least one player must have a non-zero pct (catches silent all-zero regressions)
    assert any(float(row["pct_vs_top_fwd"]) > 0.0 for row in rows), \
        "Expected at least one player with non-zero pct_vs_top_fwd"

    # heaviness columns must be >= 0.0; at least one player should have non-zero values
    for row in rows:
        assert float(row["heaviness"]) >= 0.0, \
            f"Player {row['playerId']} has negative heaviness"
        assert float(row["weighted_forward_heaviness"]) >= 0.0, \
            f"Player {row['playerId']} has negative weighted_forward_heaviness"
        assert float(row["weighted_defense_heaviness"]) >= 0.0, \
            f"Player {row['playerId']} has negative weighted_defense_heaviness"
        assert float(row["weighted_team_heaviness"]) >= 0.0, \
            f"Player {row['playerId']} has negative weighted_team_heaviness"

    assert any(float(row["heaviness"]) > 0.0 for row in rows), \
        "Expected at least one player with non-zero heaviness"
    assert any(float(row["weighted_team_heaviness"]) > 0.0 for row in rows), \
        "Expected at least one player with non-zero weighted_team_heaviness"


from pipeline.competition.compute_competition import build_top_competition


def test_build_top_competition_top6_fwd_top4_def():
    """Top-6 forwards and top-4 defensemen selected per team by TOI."""
    toi = {
        # EDM forwards — 17 has lowest TOI, excluded from top-6
        11: 1000, 12: 900, 13: 800, 14: 700, 15: 600, 16: 500, 17: 100,
        # EDM defense — 25 has lowest TOI, excluded from top-4
        21: 1000, 22: 900, 23: 800, 24: 700, 25: 100,
        # FLA forwards
        31: 1000, 32: 900, 33: 800, 34: 700, 35: 600, 36: 500, 37: 100,
        # FLA defense
        41: 1000, 42: 900, 43: 800, 44: 700, 45: 100,
    }
    positions = {
        11: "F", 12: "F", 13: "F", 14: "F", 15: "F", 16: "F", 17: "F",
        21: "D", 22: "D", 23: "D", 24: "D", 25: "D",
        31: "F", 32: "F", 33: "F", 34: "F", 35: "F", 36: "F", 37: "F",
        41: "D", 42: "D", 43: "D", 44: "D", 45: "D",
    }
    teams = {
        11: "EDM", 12: "EDM", 13: "EDM", 14: "EDM", 15: "EDM", 16: "EDM", 17: "EDM",
        21: "EDM", 22: "EDM", 23: "EDM", 24: "EDM", 25: "EDM",
        31: "FLA", 32: "FLA", 33: "FLA", 34: "FLA", 35: "FLA", 36: "FLA", 37: "FLA",
        41: "FLA", 42: "FLA", 43: "FLA", 44: "FLA", 45: "FLA",
    }

    top = build_top_competition(toi, positions, teams)

    assert top["EDM"]["top_fwd"] == {11, 12, 13, 14, 15, 16}  # not 17
    assert top["EDM"]["top_def"] == {21, 22, 23, 24}           # not 25
    assert top["FLA"]["top_fwd"] == {31, 32, 33, 34, 35, 36}  # not 37
    assert top["FLA"]["top_def"] == {41, 42, 43, 44}           # not 45


def test_build_top_competition_fewer_than_threshold():
    """If a team has fewer players than the threshold, all qualify."""
    toi = {1: 500, 2: 400, 3: 300}
    positions = {1: "F", 2: "F", 3: "F"}
    teams = {1: "EDM", 2: "EDM", 3: "EDM"}

    top = build_top_competition(toi, positions, teams)

    assert top["EDM"]["top_fwd"] == {1, 2, 3}
    assert top["EDM"]["top_def"] == set()


from pipeline.competition.compute_competition import score_game_pct


def test_score_game_pct_single_row():
    rows = [{"situationCode": "1551",
             "awaySkaters": "1|2|3|4|5",
             "homeSkaters": "6|7|20|9|10"}]
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 20: "F", 9: "D", 10: "D",
                 50: "F", 51: "F", 52: "F", 53: "F"}
    teams = {1: "EDM", 2: "EDM", 3: "EDM", 4: "EDM", 5: "EDM",
             6: "FLA", 7: "FLA", 20: "FLA", 9: "FLA", 10: "FLA",
             50: "FLA", 51: "FLA", 52: "FLA", 53: "FLA"}
    # FLA has 7 forwards: {6,7,50,51,52,53,20}. Top-6 by TOI = {6,7,50,51,52,53}; 20 (TOI=100) is excluded.
    # EDM top_fwd = {1,2,3} (only 3 EDM fwds, all qualify), EDM top_def = {4,5}
    toi = {1: 1000, 2: 900, 3: 800, 4: 700, 5: 600,
           6: 1000, 7: 900, 20: 100, 9: 800, 10: 700,
           50: 800, 51: 750, 52: 700, 53: 650}
    top_comp = build_top_competition(toi, positions, teams)

    result = score_game_pct(rows, positions, teams, top_comp)

    # Away player 1: opp fwds on ice = [6, 7, 20]; in top_fwd: 6 and 7 → 2/3
    assert abs(result[1]["pct_vs_top_fwd"] - 2/3) < 0.001
    assert abs(result[1]["pct_vs_top_def"] - 1.0) < 0.001

    # Home player 6: opp fwds [1,2,3], all in EDM top_fwd (EDM has only 3 fwds) → 1.0
    assert abs(result[6]["pct_vs_top_fwd"] - 1.0) < 0.001
    assert abs(result[6]["pct_vs_top_def"] - 1.0) < 0.001


def test_score_game_pct_skips_non_5v5():
    rows = [
        {"situationCode": "1441", "awaySkaters": "1|2|3|4",   "homeSkaters": "6|7|8|9"},
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|20|9|10"},
    ]
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 20: "F", 9: "D", 10: "D",
                 8: "F",
                 50: "F", 51: "F", 52: "F", 53: "F"}
    teams = {1: "EDM", 2: "EDM", 3: "EDM", 4: "EDM", 5: "EDM",
             6: "FLA", 7: "FLA", 20: "FLA", 8: "FLA", 9: "FLA", 10: "FLA",
             50: "FLA", 51: "FLA", 52: "FLA", 53: "FLA"}
    toi = {1: 1000, 2: 900, 3: 800, 4: 700, 5: 600,
           6: 1000, 7: 900, 20: 100, 9: 800, 10: 700,
           50: 800, 51: 750, 52: 700, 53: 650}
    top_comp = build_top_competition(toi, positions, teams)

    result = score_game_pct(rows, positions, teams, top_comp)

    # Player 5 only appears in the 1551 row — must be in result
    assert 5 in result
    # Player 1 appears in both rows but only 1551 is scored — opp fwds [6,7,20], 2 of 3 in top_fwd
    assert abs(result[1]["pct_vs_top_fwd"] - 2/3) < 0.001


from pipeline.competition.compute_competition import load_player_physicals, compute_heaviness


@pytest.mark.requires_data
def test_load_player_physicals_returns_height_weight():
    """Load height/weight for a known player from real data files.

    NOTE: Must be run from project root (data/ is relative to cwd).
    Uses Connor McDavid (8478402) as a known stable test case.
    """
    physicals = load_player_physicals([8478402], "2025")
    assert 8478402 in physicals
    assert physicals[8478402]["height_in"] > 0
    assert physicals[8478402]["weight_lbs"] > 0


def test_load_player_physicals_missing_player_skipped():
    """A player ID with no file is silently skipped, not an error."""
    physicals = load_player_physicals([999999999], "2025")
    assert 999999999 not in physicals


def test_compute_heaviness_200lbs_72in():
    """200 / 72 = 2.7778"""
    assert abs(compute_heaviness(72, 200) - 200 / 72) < 0.0001


def test_compute_heaviness_zero_height_returns_zero():
    """Guard against division by zero when height is missing."""
    assert compute_heaviness(0, 200) == 0.0


from pipeline.competition.compute_competition import compute_team_heaviness


def test_compute_team_heaviness_toi_weighted_average():
    """Team heaviness is the TOI-weighted mean split by position."""
    toi       = {1: 600, 2: 300, 3: 500}
    positions = {1: "F", 2: "F", 3: "D"}
    teams     = {1: "EDM", 2: "EDM", 3: "EDM"}
    physicals = {
        1: {"height_in": 72, "weight_lbs": 200},
        2: {"height_in": 74, "weight_lbs": 220},
        3: {"height_in": 76, "weight_lbs": 230},
    }
    result = compute_team_heaviness(toi, positions, teams, physicals)
    h1, h2, h3 = 200 / 72, 220 / 74, 230 / 76
    expected_fwd = (h1 * 600 + h2 * 300) / (600 + 300)
    expected_def = h3  # only one D
    expected_all = (h1 * 600 + h2 * 300 + h3 * 500) / (600 + 300 + 500)
    assert abs(result["EDM"]["fwd"] - expected_fwd) < 0.0001
    assert abs(result["EDM"]["def"] - expected_def) < 0.0001
    assert abs(result["EDM"]["all"] - expected_all) < 0.0001


def test_compute_team_heaviness_skips_missing_physicals():
    """Players with no physicals entry are excluded from the average."""
    toi       = {1: 600, 2: 300}
    positions = {1: "F", 2: "F"}
    teams     = {1: "EDM", 2: "EDM"}
    physicals = {1: {"height_in": 72, "weight_lbs": 200}}  # player 2 absent
    result    = compute_team_heaviness(toi, positions, teams, physicals)
    assert abs(result["EDM"]["fwd"] - 200 / 72) < 0.0001
    assert abs(result["EDM"]["all"] - 200 / 72) < 0.0001


def test_compute_team_heaviness_skips_goalies():
    """Goalies are excluded even if they have physicals."""
    toi       = {1: 600, 99: 1200}
    positions = {1: "F", 99: "G"}
    teams     = {1: "EDM", 99: "EDM"}
    physicals = {
        1:  {"height_in": 72, "weight_lbs": 200},
        99: {"height_in": 75, "weight_lbs": 215},
    }
    result = compute_team_heaviness(toi, positions, teams, physicals)
    assert abs(result["EDM"]["fwd"] - 200 / 72) < 0.0001
    assert result["EDM"]["def"] == 0.0  # no D skaters
    assert abs(result["EDM"]["all"] - 200 / 72) < 0.0001


def test_compute_team_heaviness_two_teams():
    """Produces separate entries for each team."""
    toi       = {1: 600, 2: 600}
    positions = {1: "F", 2: "F"}
    teams     = {1: "EDM", 2: "CGY"}
    physicals = {
        1: {"height_in": 72, "weight_lbs": 200},
        2: {"height_in": 76, "weight_lbs": 240},
    }
    result = compute_team_heaviness(toi, positions, teams, physicals)
    assert abs(result["EDM"]["fwd"] - 200 / 72) < 0.0001
    assert abs(result["CGY"]["fwd"] - 240 / 76) < 0.0001


from pipeline.competition.compute_competition import assign_forward_lines


def test_greedy_line_detection_standard():
    """12 forwards, 4 clean lines — greedy assigns lines 1–4 in TOI order."""
    fwd_ids = set(range(1, 13))
    # Only the 3 fwds on ice each row are in fwd_ids; pids 20–34 are D or opposing team
    rows = (
        [{"situationCode": "1551", "awaySkaters": "1|2|3|20|21",    "homeSkaters": "30|31|32|33|34"}] * 300
      + [{"situationCode": "1551", "awaySkaters": "4|5|6|20|21",    "homeSkaters": "30|31|32|33|34"}] * 200
      + [{"situationCode": "1551", "awaySkaters": "7|8|9|20|21",    "homeSkaters": "30|31|32|33|34"}] * 100
      + [{"situationCode": "1551", "awaySkaters": "10|11|12|20|21", "homeSkaters": "30|31|32|33|34"}] * 50
    )
    result = assign_forward_lines(rows, fwd_ids)
    assert result[1] == 1 and result[2] == 1 and result[3] == 1
    assert result[4] == 2 and result[5] == 2 and result[6] == 2
    assert result[7] == 3 and result[8] == 3 and result[9] == 3
    assert result[10] == 4 and result[11] == 4 and result[12] == 4


def test_greedy_line_detection_11_forwards():
    """11 forwards — lines 1–3 assigned to 9 players, remaining 2 get line 4."""
    fwd_ids = set(range(1, 12))  # 11 forwards
    rows = (
        [{"situationCode": "1551", "awaySkaters": "1|2|3|20|21",  "homeSkaters": "30|31|32|33|34"}] * 300
      + [{"situationCode": "1551", "awaySkaters": "4|5|6|20|21",  "homeSkaters": "30|31|32|33|34"}] * 200
      + [{"situationCode": "1551", "awaySkaters": "7|8|9|20|21",  "homeSkaters": "30|31|32|33|34"}] * 100
      + [{"situationCode": "1551", "awaySkaters": "10|11|20|21|22", "homeSkaters": "30|31|32|33|34"}] * 50
        # players 10 and 11 appear together but never form a 3-man combo → both fall to line 4
    )
    result = assign_forward_lines(rows, fwd_ids)
    assert result[1] == 1 and result[2] == 1 and result[3] == 1
    assert result[4] == 2 and result[5] == 2 and result[6] == 2
    assert result[7] == 3 and result[8] == 3 and result[9] == 3
    assert result[10] == 4 and result[11] == 4


from pipeline.competition.compute_competition import compute_deployment_scores


def test_deployment_score_pure_line1():
    """D facing pure line 1 for 100 seconds → score = 100 × 9 = 900."""
    positions = {
        1: "F", 2: "F", 3: "F",    # HOME line 1
        10: "D", 11: "D",           # HOME D (being measured)
        20: "F", 21: "F", 22: "F",  # AWAY line 1
        23: "D", 24: "D",           # AWAY D
    }
    teams = {
        1: "HOME", 2: "HOME", 3: "HOME", 10: "HOME", 11: "HOME",
        20: "AWAY", 21: "AWAY", 22: "AWAY", 23: "AWAY", 24: "AWAY",
    }
    line_assignments = {
        "HOME": {1: 1, 2: 1, 3: 1},
        "AWAY": {20: 1, 21: 1, 22: 1},
    }
    rows = [
        {"situationCode": "1551", "homeSkaters": "1|2|3|10|11", "awaySkaters": "20|21|22|23|24"}
    ] * 100

    scores = compute_deployment_scores(rows, positions, teams, line_assignments)

    # HOME D face AWAY L1: sum=3, pts=9; 100s → 900
    assert scores.get(10) == 900
    assert scores.get(11) == 900
    # Forwards not in result (or 0)
    assert scores.get(1, 0) == 0


def test_deployment_score_mixed():
    """D faces L1 for 100s (9 pts/s) then L2 for 100s (6 pts/s) → score = 1500."""
    positions = {
        1: "F", 2: "F", 3: "F",    # HOME line 1
        10: "D", 11: "D",           # HOME D
        20: "F", 21: "F", 22: "F",  # AWAY line 1
        23: "F", 24: "F", 25: "F",  # AWAY line 2
        30: "D", 31: "D",           # AWAY D
    }
    teams = {
        1: "HOME", 2: "HOME", 3: "HOME", 10: "HOME", 11: "HOME",
        20: "AWAY", 21: "AWAY", 22: "AWAY",
        23: "AWAY", 24: "AWAY", 25: "AWAY",
        30: "AWAY", 31: "AWAY",
    }
    line_assignments = {
        "HOME": {1: 1, 2: 1, 3: 1},
        "AWAY": {20: 1, 21: 1, 22: 1, 23: 2, 24: 2, 25: 2},
    }
    # 100s vs AWAY L1 (sum=3, pts=9)
    rows_l1 = [
        {"situationCode": "1551", "homeSkaters": "1|2|3|10|11", "awaySkaters": "20|21|22|30|31"}
    ] * 100
    # 100s vs AWAY L2 (sum=6, pts=6)
    rows_l2 = [
        {"situationCode": "1551", "homeSkaters": "1|2|3|10|11", "awaySkaters": "23|24|25|30|31"}
    ] * 100

    scores = compute_deployment_scores(rows_l1 + rows_l2, positions, teams, line_assignments)

    assert scores.get(10) == 1500  # 900 + 600
    assert scores.get(11) == 1500


from pipeline.competition.compute_competition import assign_defense_pairs


def test_assign_defense_pairs_top_pair_gets_pair1():
    """D pair with most 5v5 seconds together gets pair 1."""
    # D 21+22 play together 3 seconds; D 23+24 play together 1 second
    rows = [
        {"situationCode": "1551", "awaySkaters": "21|22|1|2|3", "homeSkaters": "6|7|8|9|10"},
        {"situationCode": "1551", "awaySkaters": "21|22|1|2|3", "homeSkaters": "6|7|8|9|10"},
        {"situationCode": "1551", "awaySkaters": "21|22|1|2|3", "homeSkaters": "6|7|8|9|10"},
        {"situationCode": "1551", "awaySkaters": "23|24|1|2|3", "homeSkaters": "6|7|8|9|10"},
    ]
    team_def_ids = {21, 22, 23, 24}
    result = assign_defense_pairs(rows, team_def_ids)
    assert result[21] == 1
    assert result[22] == 1
    assert result[23] == 2
    assert result[24] == 2


def test_assign_defense_pairs_uses_5v5_only():
    """Non-5v5 rows are ignored for pair detection."""
    rows = [
        {"situationCode": "1441", "awaySkaters": "21|22|1|2", "homeSkaters": "6|7|8|9"},
        {"situationCode": "1551", "awaySkaters": "23|24|1|2|3", "homeSkaters": "6|7|8|9|10"},
    ]
    team_def_ids = {21, 22, 23, 24}
    result = assign_defense_pairs(rows, team_def_ids)
    # 23+24 in 5v5 → pair 1; 21+22 only in 1441 → default pair 4
    assert result[23] == 1
    assert result[24] == 1
    assert result[21] == 4
    assert result[22] == 4


def test_assign_defense_pairs_unassigned_gets_pair4():
    """D with no 5v5 ice time get assigned pair 4."""
    result = assign_defense_pairs([], {21, 22})
    assert result[21] == 4
    assert result[22] == 4


def test_assign_defense_pairs_requires_at_least_2_dmen():
    """Rows where fewer than 2 D from this team are on ice are skipped."""
    rows = [
        # Only D 21 on ice — no pair possible
        {"situationCode": "1551", "awaySkaters": "21|1|2|3|4", "homeSkaters": "6|7|8|9|10"},
    ]
    team_def_ids = {21, 22}
    result = assign_defense_pairs(rows, team_def_ids)
    # 21 never forms a pair → both default to 4
    assert result[21] == 4
    assert result[22] == 4


from pipeline.competition.compute_competition import compute_forward_deployment_scores


def test_compute_forward_deployment_scores_basic():
    """Forward facing opposing D pair 1 + pair 2 scores 8-(1+2)=5 per second."""
    rows = [
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 8: "F", 9: "D", 10: "D"}
    teams = {1: "EDM", 2: "EDM", 3: "EDM", 4: "EDM", 5: "EDM",
             6: "FLA", 7: "FLA", 8: "FLA", 9: "FLA", 10: "FLA"}
    # FLA D: pair 9→1, pair 10→2  EDM D: pair 4→1, pair 5→2
    pair_assignments = {"FLA": {9: 1, 10: 2}, "EDM": {4: 1, 5: 2}}
    result = compute_forward_deployment_scores(rows, positions, teams, pair_assignments)
    # Away F 1,2,3 face FLA D 9(pair1)+10(pair2) → 8-(1+2)=5 per second
    assert result[1] == 5
    assert result[2] == 5
    assert result[3] == 5
    # Home F 6,7,8 face EDM D 4(pair1)+5(pair2) → 8-(1+2)=5 per second
    assert result[6] == 5
    assert result[7] == 5
    assert result[8] == 5
    # D should not appear in result
    assert 4 not in result
    assert 9 not in result


def test_compute_forward_deployment_scores_accumulates_across_seconds():
    """Score accumulates: 3 identical rows → 3× the single-row score."""
    row = {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"}
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 8: "F", 9: "D", 10: "D"}
    teams = {1: "EDM", 2: "EDM", 3: "EDM", 4: "EDM", 5: "EDM",
             6: "FLA", 7: "FLA", 8: "FLA", 9: "FLA", 10: "FLA"}
    pair_assignments = {"FLA": {9: 1, 10: 2}, "EDM": {4: 1, 5: 2}}
    result = compute_forward_deployment_scores([row, row, row], positions, teams, pair_assignments)
    assert result[1] == 15  # 5 × 3 seconds


def test_compute_forward_deployment_scores_uses_5v5_only():
    """Non-5v5 rows are skipped."""
    rows = [
        {"situationCode": "1441", "awaySkaters": "1|2|3|4", "homeSkaters": "6|7|8|9"},
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 8: "F", 9: "D", 10: "D"}
    teams = {1: "EDM", 2: "EDM", 3: "EDM", 4: "EDM", 5: "EDM",
             6: "FLA", 7: "FLA", 8: "FLA", 9: "FLA", 10: "FLA"}
    pair_assignments = {"FLA": {9: 1, 10: 2}, "EDM": {4: 1, 5: 2}}
    result = compute_forward_deployment_scores(rows, positions, teams, pair_assignments)
    # Only the 1551 row counts → 1 second, score = 5
    assert result[1] == 5


def test_compute_forward_deployment_scores_skips_not_exactly_2_defs():
    """Rows without exactly 2 opposing D are skipped."""
    rows = [
        # Only 1 D per side — malformed 5v5, should skip
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    positions = {1: "F", 2: "F", 3: "F", 4: "F", 5: "D",   # EDM has 1 D
                 6: "F", 7: "F", 8: "F", 9: "F", 10: "D"}  # FLA has 1 D
    teams = {1: "EDM", 2: "EDM", 3: "EDM", 4: "EDM", 5: "EDM",
             6: "FLA", 7: "FLA", 8: "FLA", 9: "FLA", 10: "FLA"}
    pair_assignments = {"FLA": {10: 1}, "EDM": {5: 1}}
    result = compute_forward_deployment_scores(rows, positions, teams, pair_assignments)
    assert result == {}


def test_compute_forward_deployment_scores_missing_pair_defaults_to_4():
    """Opposing D with no pair assignment defaults to pair 4."""
    rows = [
        {"situationCode": "1551", "awaySkaters": "1|2|3|4|5", "homeSkaters": "6|7|8|9|10"},
    ]
    positions = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D",
                 6: "F", 7: "F", 8: "F", 9: "D", 10: "D"}
    teams = {1: "EDM", 2: "EDM", 3: "EDM", 4: "EDM", 5: "EDM",
             6: "FLA", 7: "FLA", 8: "FLA", 9: "FLA", 10: "FLA"}
    # FLA D 9 has pair 2, D 10 is not assigned → defaults to pair 4
    pair_assignments = {"FLA": {9: 2}, "EDM": {4: 1, 5: 2}}
    result = compute_forward_deployment_scores(rows, positions, teams, pair_assignments)
    # Away F face FLA D: pair_sum = 2 + 4 = 6 → score = 8 - 6 = 2
    assert result[1] == 2
    assert result[2] == 2
    assert result[3] == 2


# v3.10.0: the position at each second. Away 1-3 F and 4-5 D; home 6-8 F and 9-10 D.
def _flip_rows(n, away="1|2|3|4|5", home="6|7|8|9|10"):
    return [{"situationCode": "1551", "awaySkaters": away, "homeSkaters": home} for _ in range(n)]


_POS = {1: "F", 2: "F", 3: "F", 4: "D", 5: "D", 6: "F", 7: "F", 8: "F", 9: "D", 10: "D", 11: "D"}
_TEAMS = {**{p: "EDM" for p in (1, 2, 3, 4, 5)}, **{p: "SEA" for p in (6, 7, 8, 9, 10, 11)}}


def test_score_game_reads_the_opponents_position_at_each_second():
    from pipeline.competition.compute_competition import score_game
    # Home's 11, listed D, plays forward in place of 8: away skaters face him as a forward.
    rows = _flip_rows(1, home="6|7|11|9|10")
    toi = {6: 30, 7: 30, 11: 90, 9: 60, 10: 60}
    by_row = [{**_POS, 11: "F"}]
    assert score_game(rows, toi, _POS, by_row)[1]["comp_fwd"] == (30 + 30 + 90) / 3
    assert score_game(rows, toi, _POS)[1]["comp_fwd"] == 30  # listed: 11 counts as a defenseman


def test_lines_and_pairs_follow_the_position_at_each_second():
    from pipeline.competition.compute_competition import assign_defense_pairs, assign_forward_lines
    # Home: 11 (listed D) at forward with 6 and 7 for 10 seconds, then 8 replaces him.
    rows = _flip_rows(10, home="6|7|11|9|10") + _flip_rows(5, home="6|7|8|9|10")
    by_row = [{**_POS, 11: "F"}] * 10 + [_POS] * 5
    team = {6, 7, 8, 9, 10, 11}
    lines = assign_forward_lines(rows, team, by_row)
    pairs = assign_defense_pairs(rows, team, by_row)
    assert lines[6] == lines[7] == lines[11] == 1
    assert pairs[9] == pairs[10] == 1 and pairs.get(11) == 4  # never at D with a partner


def test_deployment_score_counts_only_seconds_at_the_game_position():
    from pipeline.competition.compute_competition import compute_deployment_scores
    # 11's game position is D; in the first 3 seconds he's at forward, then 2 at defense.
    rows = _flip_rows(3, home="6|7|11|9|10") + _flip_rows(2, home="6|7|8|9|11")
    by_row = [{**_POS, 11: "F"}] * 3 + [_POS] * 2
    away_lines = {"EDM": {1: 1, 2: 1, 3: 1}}
    scores = compute_deployment_scores(rows, _POS, _TEAMS, away_lines, by_row)
    assert scores[11] == 2 * (12 - 3)
