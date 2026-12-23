#!/usr/bin/env python3
"""
NHL Competition Score Generator

Computes per-skater competition scores for a single game based on
the mean game 5v5 TOI of opposing forwards and defensemen.

Usage:
    python pipeline/competition/compute_competition.py <game_number> <season>

Example:
    python pipeline/competition/compute_competition.py 1 2025
    → writes data/2025/generated/competition/2025020001.csv
"""

import csv
import json
import sys
from itertools import combinations as _combinations
from pathlib import Path
from pipeline.paths import data_dir
from pipeline.competition.positions import (
    STRETCH_COLUMNS, faceoff_takers, game_positions, positions_played, row_positions,
    seconds_by_position,
)
from typing import Dict, List, Optional, Set, Tuple

DATA_DIR = data_dir()
SCORED_SITUATIONS = {"1551", "0651", "1560"}
GAME_TYPE = "02"

_POSITION_MAP = {"C": "F", "L": "F", "R": "F", "D": "D", "G": "G"}


def build_lookups(plays_data: dict) -> Tuple[Dict[int, str], Dict[int, str]]:
    """
    Build position and team lookups from plays JSON rosterSpots.

    Returns:
        positions: {playerId: 'F', 'D', or 'G'}
        teams:     {playerId: teamAbbrev}
    """
    team_map = {
        plays_data["homeTeam"]["id"]: plays_data["homeTeam"]["abbrev"],
        plays_data["awayTeam"]["id"]: plays_data["awayTeam"]["abbrev"],
    }

    positions: Dict[int, str] = {}
    teams: Dict[int, str] = {}

    for spot in plays_data.get("rosterSpots", []):
        pid = spot["playerId"]
        code = spot.get("positionCode", "")
        positions[pid] = _POSITION_MAP.get(code, "F")  # unknown → F per design
        teams[pid] = team_map.get(spot["teamId"], "")

    return positions, teams


def compute_game_toi(rows: List[dict]) -> Dict[int, int]:
    """
    Count 5v5 seconds on ice per skater.

    Args:
        rows: list of timeline row dicts (all rows, not pre-filtered)

    Returns:
        {playerId: seconds}
    """
    toi: Dict[int, int] = {}
    for row in rows:
        if row["situationCode"] not in SCORED_SITUATIONS:
            continue
        for col in ("awaySkaters", "homeSkaters"):
            raw = row.get(col, "")
            if not raw:
                continue
            for pid_str in raw.split("|"):
                pid = int(pid_str)
                toi[pid] = toi.get(pid, 0) + 1
    return toi


def compute_total_toi(rows: List[dict]) -> Dict[int, int]:
    """Count total seconds on ice per skater across all situations."""
    toi: Dict[int, int] = {}
    for row in rows:
        for col in ("awaySkaters", "homeSkaters"):
            raw = row.get(col, "")
            if not raw:
                continue
            for pid_str in raw.split("|"):
                pid = int(pid_str)
                toi[pid] = toi.get(pid, 0) + 1
    return toi


def build_top_competition(
    toi: Dict[int, int],
    positions: Dict[int, str],
    teams: Dict[int, str],
) -> Dict[str, Dict[str, Set[int]]]:
    """
    Identify top-6 forwards and top-4 defensemen per team by 5v5 TOI.

    Returns:
        {teamAbbrev: {"top_fwd": {playerId, ...}, "top_def": {playerId, ...}}}
    """
    team_fwds: Dict[str, List] = {}
    team_defs: Dict[str, List] = {}

    for pid, seconds in toi.items():
        team = teams.get(pid, "")
        pos = positions.get(pid, "F")
        if pos == "F":
            team_fwds.setdefault(team, []).append((pid, seconds))
        elif pos == "D":
            team_defs.setdefault(team, []).append((pid, seconds))

    result: Dict[str, Dict[str, Set[int]]] = {}
    all_teams = set(team_fwds) | set(team_defs)
    for team in all_teams:
        fwds = sorted(team_fwds.get(team, []), key=lambda x: x[1], reverse=True)
        defs = sorted(team_defs.get(team, []), key=lambda x: x[1], reverse=True)
        result[team] = {
            "top_fwd": {pid for pid, _ in fwds[:6]},
            "top_def": {pid for pid, _ in defs[:4]},
        }

    return result


def score_game_pct(
    rows: List[dict],
    positions: Dict[int, str],
    teams: Dict[int, str],
    top_comp: Dict[str, Dict[str, Set[int]]],
    by_row: Optional[List[Dict[int, str]]] = None,
) -> Dict[int, dict]:
    """
    For every skater in every 5v5 second, compute the fraction of opposing
    forwards who are top-6 and opposing defensemen who are top-4 by game TOI.
    `by_row` gives the positions at each row (v3.10.0); without it, `positions`.

    Returns:
        {playerId: {"pct_vs_top_fwd": float, "pct_vs_top_def": float}}
    """
    accum: Dict[int, dict] = {}

    for i, row in enumerate(rows):
        if row["situationCode"] not in SCORED_SITUATIONS:
            continue
        here = by_row[i] if by_row is not None else positions

        away = [int(p) for p in row["awaySkaters"].split("|")] if row.get("awaySkaters") else []
        home = [int(p) for p in row["homeSkaters"].split("|")] if row.get("homeSkaters") else []

        for player_id, opponents in (
            [(p, home) for p in away] +
            [(p, away) for p in home]
        ):
            if positions.get(player_id, "F") == "G":
                continue

            if player_id not in accum:
                accum[player_id] = {"fwd_fracs": [], "def_fracs": []}

            opp_team = teams.get(opponents[0], "") if opponents else ""  # all opponents are same team in 5v5
            if not opp_team:
                continue
            opp_top = top_comp.get(opp_team, {"top_fwd": set(), "top_def": set()})

            opp_fwds = [p for p in opponents if here.get(p, "F") == "F"]
            opp_defs = [p for p in opponents if here.get(p, "F") == "D"]

            if opp_fwds:
                top_count = sum(1 for p in opp_fwds if p in opp_top["top_fwd"])
                accum[player_id]["fwd_fracs"].append(top_count / len(opp_fwds))

            if opp_defs:
                top_count = sum(1 for p in opp_defs if p in opp_top["top_def"])
                accum[player_id]["def_fracs"].append(top_count / len(opp_defs))

    result: Dict[int, dict] = {}
    for pid, data in accum.items():
        fwd_fracs = data["fwd_fracs"]
        def_fracs = data["def_fracs"]
        result[pid] = {
            "pct_vs_top_fwd": sum(fwd_fracs) / len(fwd_fracs) if fwd_fracs else 0.0,
            "pct_vs_top_def": sum(def_fracs) / len(def_fracs) if def_fracs else 0.0,
        }

    return result


def score_game(
    rows: List[dict],
    toi: Dict[int, int],
    positions: Dict[int, str],
    by_row: Optional[List[Dict[int, str]]] = None,
) -> Dict[int, dict]:
    """
    For every skater in every 5v5 second, accumulate the mean opposing
    forward and defense TOI, by the opponents' positions at that second
    (`by_row`, v3.10.0; without it, `positions`).

    Returns:
        {playerId: {"side": "home"|"away", "comp_fwd": float, "comp_def": float}}
    """
    # accum[playerId] = {"side": str, "fwd_vals": [...], "def_vals": [...]}
    accum: Dict[int, dict] = {}

    for i, row in enumerate(rows):
        if row["situationCode"] not in SCORED_SITUATIONS:
            continue
        here = by_row[i] if by_row is not None else positions

        away = [int(p) for p in row["awaySkaters"].split("|")] if row.get("awaySkaters") else []
        home = [int(p) for p in row["homeSkaters"].split("|")] if row.get("homeSkaters") else []

        for player_id, opponents, side in (
            [(p, home, "away") for p in away] +
            [(p, away, "home") for p in home]
        ):
            if positions.get(player_id, "F") == "G":
                continue  # skip goalies that appear in skater columns (data quality guard)

            if player_id not in accum:
                accum[player_id] = {"side": side, "fwd_vals": [], "def_vals": []}

            opp_fwd = [toi.get(p, 0) for p in opponents if here.get(p, "F") == "F"]
            opp_def = [toi.get(p, 0) for p in opponents if here.get(p, "F") == "D"]

            if opp_fwd:
                accum[player_id]["fwd_vals"].append(sum(opp_fwd) / len(opp_fwd))
            if opp_def:
                accum[player_id]["def_vals"].append(sum(opp_def) / len(opp_def))

    # Compute final means
    result: Dict[int, dict] = {}
    for pid, data in accum.items():
        fwd_vals = data["fwd_vals"]
        def_vals = data["def_vals"]
        result[pid] = {
            "side": data["side"],
            "comp_fwd": sum(fwd_vals) / len(fwd_vals) if fwd_vals else 0.0,
            "comp_def": sum(def_vals) / len(def_vals) if def_vals else 0.0,
        }

    return result


def load_timeline(season: str, game_id: str) -> List[dict]:
    """Load timeline CSV, return list of row dicts."""
    path = DATA_DIR / season / "generated" / "timelines" / "csv" / f"{game_id}.csv"
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load_plays(season: str, game_id: str) -> dict:
    """Load plays JSON for a game."""
    path = DATA_DIR / season / "plays" / f"{game_id}.json"
    with open(path) as f:
        return json.load(f)


def load_player_physicals(
    player_ids: List[int],
    season: str,
) -> Dict[int, dict]:
    """
    Load height and weight from per-player JSON files.

    Returns:
        {playerId: {"height_in": int, "weight_lbs": int}}
        Players with no file are absent from the result.
    """
    physicals: Dict[int, dict] = {}
    for pid in player_ids:
        path = DATA_DIR / season / "players" / f"{pid}.json"
        try:
            with open(path) as f:
                data = json.load(f)
            physicals[pid] = {
                "height_in":  data.get("heightInInches", 0),
                "weight_lbs": data.get("weightInPounds", 0),
            }
        except FileNotFoundError:
            pass
    return physicals


def compute_heaviness(height_in: int, weight_lbs: int) -> float:
    """
    Compute heaviness score: weight_lbs / height_in.

    Returns 0.0 if height is zero (missing data guard).
    """
    if height_in == 0:
        return 0.0
    return weight_lbs / height_in


def compute_team_heaviness(
    toi: Dict[int, int],
    positions: Dict[int, str],
    teams: Dict[int, str],
    physicals: Dict[int, dict],
) -> Dict[str, Dict[str, float]]:
    """
    Compute TOI-weighted mean heaviness per team, split by position.

    Players absent from physicals or with zero heaviness are excluded.
    Goalies are excluded.

    Returns:
        {teamAbbrev: {
            "fwd": weighted_forward_heaviness,
            "def": weighted_defense_heaviness,
            "all": weighted_team_heaviness,
        }}
    """
    # Accumulators: team -> {fwd/def/all -> [weighted_sum, toi_sum]}
    acc: Dict[str, Dict[str, List[float]]] = {}

    for pid, seconds in toi.items():
        pos = positions.get(pid, "F")
        if pos == "G":
            continue
        if pid not in physicals:
            continue
        h = physicals[pid]["height_in"]
        w = physicals[pid]["weight_lbs"]
        score = compute_heaviness(h, w)
        if score == 0.0:
            continue
        team = teams.get(pid, "")
        if not team:
            continue
        if team not in acc:
            acc[team] = {"fwd": [0.0, 0], "def": [0.0, 0], "all": [0.0, 0]}
        bucket = "fwd" if pos == "F" else "def"
        acc[team][bucket][0] += score * seconds
        acc[team][bucket][1] += seconds
        acc[team]["all"][0]  += score * seconds
        acc[team]["all"][1]  += seconds

    result: Dict[str, Dict[str, float]] = {}
    for team, buckets in acc.items():
        result[team] = {
            key: (vals[0] / vals[1] if vals[1] > 0 else 0.0)
            for key, vals in buckets.items()
        }
    return result


def write_output(game_id: str, season: str, scores: Dict[int, dict],
                 toi: Dict[int, int], total_toi: Dict[int, int],
                 positions: Dict[int, str],
                 teams: Dict[int, str],
                 line_numbers: Dict[int, int] = None,
                 deployment_scores: Dict[int, int] = None,
                 listed: Dict[int, str] = None,
                 seconds: Dict[int, Dict[str, int]] = None) -> Path:
    """Write per-player competition scores to CSV.

    `positions` are the game positions and `listed` the roster's (v3.10.0);
    `seconds` gives each skater's 1551 seconds at each position.
    """
    if listed is None:
        listed = positions
    if seconds is None:
        seconds = {}
    if line_numbers is None:
        line_numbers = {}
    if deployment_scores is None:
        deployment_scores = {}

    out_dir = DATA_DIR / season / "generated" / "competition"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{game_id}.csv"

    rows = []
    for pid, data in scores.items():
        pos = positions.get(pid, "F")
        rows.append({
            "gameId":           game_id,
            "playerId":         pid,
            "team":             teams.get(pid, ""),
            "position":         pos,
            "listed_position":  listed.get(pid, pos),
            "fwd_seconds":      seconds.get(pid, {}).get("F", 0),
            "def_seconds":      seconds.get(pid, {}).get("D", 0),
            "toi_seconds":      toi.get(pid, 0),
            "total_toi_seconds": total_toi.get(pid, 0),
            "comp_fwd":         round(data["comp_fwd"], 2),
            "comp_def":         round(data["comp_def"], 2),
            "pct_vs_top_fwd":   round(data.get("pct_vs_top_fwd", 0.0), 4),
            "pct_vs_top_def":   round(data.get("pct_vs_top_def", 0.0), 4),
            "height_in":                  data.get("height_in", 0),
            "weight_lbs":                 data.get("weight_lbs", 0),
            "heaviness":                  round(data.get("heaviness", 0.0), 4),
            "weighted_forward_heaviness": round(data.get("weighted_forward_heaviness", 0.0), 4),
            "weighted_defense_heaviness": round(data.get("weighted_defense_heaviness", 0.0), 4),
            "weighted_team_heaviness":    round(data.get("weighted_team_heaviness", 0.0), 4),
            "line_number":      line_numbers.get(pid),
            "deployment_score": deployment_scores.get(pid),
        })

    rows.sort(key=lambda r: r["toi_seconds"], reverse=True)

    fieldnames = [
        "gameId", "playerId", "team", "position", "toi_seconds", "total_toi_seconds",
        "comp_fwd", "comp_def", "pct_vs_top_fwd", "pct_vs_top_def",
        "height_in", "weight_lbs", "heaviness",
        "weighted_forward_heaviness", "weighted_defense_heaviness", "weighted_team_heaviness",
        "line_number", "deployment_score",
        "listed_position", "fwd_seconds", "def_seconds",
    ]
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return out_path


def assign_forward_lines(
    rows: List[dict],
    team_fwd_ids: set,
    by_row: Optional[List[Dict[int, str]]] = None,
) -> Dict[int, int]:
    """Greedy forward line detection for one team.

    Args:
        rows: all timeline row dicts for the game
        team_fwd_ids: set of INTEGER player IDs who are forwards for this team;
            with `by_row` (v3.10.0), every skater of the team, and a second
            counts those at forward then

    Returns:
        {player_id: line_number}  line_number is 1–4; every ID in team_fwd_ids is present.
    """
    combo_seconds: Dict[tuple, int] = {}
    team_ids = team_fwd_ids
    for i, row in enumerate(rows):
        if row.get("situationCode") != "1551":
            continue
        on_ice: set = set()
        for col in ("awaySkaters", "homeSkaters"):
            raw = row.get(col, "")
            if raw:
                for pid_str in raw.split("|"):
                    pid = int(pid_str)
                    if pid in team_ids and (by_row is None or by_row[i].get(pid, "F") == "F"):
                        on_ice.add(pid)
        if len(on_ice) < 3:
            continue
        for combo in _combinations(sorted(on_ice), 3):
            combo_seconds[combo] = combo_seconds.get(combo, 0) + 1

    # Greedy: assign lines 1–4 to the top non-overlapping combos
    sorted_combos = sorted(combo_seconds.items(), key=lambda x: x[1], reverse=True)
    assigned: Dict[int, int] = {}
    used: set = set()
    line = 1
    for combo, _ in sorted_combos:
        if line > 4:
            break
        if any(p in used for p in combo):
            continue
        for p in combo:
            assigned[p] = line
            used.add(p)
        line += 1

    # Any forward not assigned by greedy → line 4
    for pid in team_fwd_ids:
        if pid not in assigned:
            assigned[pid] = 4

    return assigned


def assign_defense_pairs(
    rows: List[dict],
    team_def_ids: set,
    by_row: Optional[List[Dict[int, str]]] = None,
) -> Dict[int, int]:
    """Greedy defense pair detection for one team.

    Args:
        rows: all timeline row dicts for the game
        team_def_ids: set of INTEGER player IDs who are defensemen for this team;
            with `by_row` (v3.10.0), every skater of the team, and a second
            counts those at defense then

    Returns:
        {player_id: pair_number}  pair_number is 1–4; every ID in team_def_ids is present.
    """
    combo_seconds: Dict[tuple, int] = {}
    team_ids = team_def_ids
    for i, row in enumerate(rows):
        if row.get("situationCode") != "1551":
            continue
        on_ice: set = set()
        for col in ("awaySkaters", "homeSkaters"):
            raw = row.get(col, "")
            if raw:
                for pid_str in raw.split("|"):
                    pid = int(pid_str)
                    if pid in team_ids and (by_row is None or by_row[i].get(pid, "F") == "D"):
                        on_ice.add(pid)
        if len(on_ice) < 2:
            continue
        for combo in _combinations(sorted(on_ice), 2):
            combo_seconds[combo] = combo_seconds.get(combo, 0) + 1

    sorted_combos = sorted(combo_seconds.items(), key=lambda x: x[1], reverse=True)
    assigned: Dict[int, int] = {}
    used: set = set()
    pair = 1
    for combo, _ in sorted_combos:
        if pair > 4:
            break
        if any(p in used for p in combo):
            continue
        for p in combo:
            assigned[p] = pair
            used.add(p)
        pair += 1

    for pid in team_def_ids:
        if pid not in assigned:
            assigned[pid] = 4

    return assigned


def compute_deployment_scores(
    rows: List[dict],
    positions: Dict[int, str],
    teams: Dict[int, str],
    line_assignments: Dict[str, Dict[int, int]],
    by_row: Optional[List[Dict[int, str]]] = None,
) -> Dict[int, int]:
    """Compute raw deployment score per defenseman for one game.

    For each 5v5 second a D is on ice:
        points = 12 − (lineA + lineB + lineC)  [opposing 3 forwards]
    TOI is embedded — more seconds on ice accumulates more points.

    Args:
        rows: all timeline row dicts for the game
        positions: {player_id: "F"/"D"/"G"}
        teams: {player_id: team_abbrev}
        line_assignments: {team_abbrev: {player_id: line_number}}

    Returns:
        {player_id: deployment_score}  only for D players with > 0 points
    """
    scores: Dict[int, int] = {}

    for i, row in enumerate(rows):
        if row.get("situationCode") != "1551":
            continue
        here = by_row[i] if by_row is not None else positions

        away = [int(p) for p in row["awaySkaters"].split("|")] if row.get("awaySkaters") else []
        home = [int(p) for p in row["homeSkaters"].split("|")] if row.get("homeSkaters") else []

        for player_id, opponents in (
            [(p, home) for p in away] +
            [(p, away) for p in home]
        ):
            if positions.get(player_id) != "D" or here.get(player_id) != "D":
                continue  # only seconds at his game position count (D199)

            opp_team = teams.get(opponents[0], "") if opponents else ""
            if not opp_team:
                continue

            opp_fwds = [p for p in opponents if here.get(p, "F") == "F"]
            if len(opp_fwds) != 3:
                continue  # strict 5v5 only — skip malformed rows

            opp_lines = line_assignments.get(opp_team, {})
            line_sum = sum(opp_lines.get(f, 4) for f in opp_fwds)
            scores[player_id] = scores.get(player_id, 0) + (12 - line_sum)

    return scores


def compute_forward_deployment_scores(
    rows: List[dict],
    positions: Dict[int, str],
    teams: Dict[int, str],
    pair_assignments: Dict[str, Dict[int, int]],
    by_row: Optional[List[Dict[int, str]]] = None,
) -> Dict[int, int]:
    """Compute raw deployment score per forward for one game.

    For each 5v5 second a F is on ice:
        points = 8 − (pairA + pairB)  [opposing 2 defensemen]
    TOI is embedded — more seconds on ice accumulates more points.

    Args:
        rows: all timeline row dicts for the game
        positions: {player_id: "F"/"D"/"G"}
        teams: {player_id: team_abbrev}
        pair_assignments: {team_abbrev: {player_id: pair_number}}

    Returns:
        {player_id: deployment_score}  only for F players who faced any scored 5v5 second
    """
    scores: Dict[int, int] = {}

    for i, row in enumerate(rows):
        if row.get("situationCode") != "1551":
            continue
        here = by_row[i] if by_row is not None else positions

        away = [int(p) for p in row["awaySkaters"].split("|")] if row.get("awaySkaters") else []
        home = [int(p) for p in row["homeSkaters"].split("|")] if row.get("homeSkaters") else []

        for player_id, opponents in (
            [(p, home) for p in away] +
            [(p, away) for p in home]
        ):
            if positions.get(player_id) != "F" or here.get(player_id) != "F":
                continue  # only seconds at his game position count (D199)

            opp_team = teams.get(opponents[0], "") if opponents else ""
            if not opp_team:
                continue

            opp_defs = [p for p in opponents if here.get(p, "F") == "D"]
            if len(opp_defs) != 2:
                continue  # strict 5v5 only — skip malformed rows

            opp_pairs = pair_assignments.get(opp_team, {})
            pair_sum = sum(opp_pairs.get(d, 4) for d in opp_defs)
            scores[player_id] = scores.get(player_id, 0) + (8 - pair_sum)

    return scores


def write_positions(game_id: str, season: str, stretches: List[dict]) -> Path:
    """Write the stretches played away from the listed position (v3.10.0, D200).

    Every game gets a file, header only when there are none, so its presence
    says the game was checked.
    """
    out_dir = DATA_DIR / season / "generated" / "positions"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{game_id}.csv"
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=STRETCH_COLUMNS)
        writer.writeheader()
        writer.writerows(stretches)
    return out_path


def run_game(game_number: int, season: str) -> Path:
    """Full pipeline for a single game. Returns path to output CSV."""
    game_id = f"{season}{GAME_TYPE}{game_number:04d}"

    plays_data = load_plays(season, game_id)
    listed, teams = build_lookups(plays_data)

    timeline_rows = load_timeline(season, game_id)
    toi = compute_game_toi(timeline_rows)
    total_toi = compute_total_toi(timeline_rows)

    # The position each skater played at each second (v3.10.0, D197-D199).
    stretches = positions_played(timeline_rows, listed, faceoff_takers(plays_data))
    write_positions(game_id, season, stretches)
    by_row = row_positions(timeline_rows, listed, stretches)
    seconds = seconds_by_position(timeline_rows, by_row)
    positions = game_positions(listed, seconds)

    scores = score_game(timeline_rows, toi, positions, by_row)
    top_comp = build_top_competition(toi, positions, teams)
    pct_scores = score_game_pct(timeline_rows, positions, teams, top_comp, by_row)

    for pid in scores:
        if pid in pct_scores:
            scores[pid].update(pct_scores[pid])

    physicals      = load_player_physicals(list(toi.keys()), season)
    team_heaviness = compute_team_heaviness(toi, positions, teams, physicals)

    for pid in scores:
        ph    = physicals.get(pid, {})
        h_in  = ph.get("height_in", 0)
        w_lbs = ph.get("weight_lbs", 0)
        team  = teams.get(pid, "")
        th = team_heaviness.get(team, {"fwd": 0.0, "def": 0.0, "all": 0.0})
        scores[pid]["height_in"]                 = h_in
        scores[pid]["weight_lbs"]                = w_lbs
        scores[pid]["heaviness"]                 = compute_heaviness(h_in, w_lbs)
        scores[pid]["weighted_forward_heaviness"] = th["fwd"]
        scores[pid]["weighted_defense_heaviness"] = th["def"]
        scores[pid]["weighted_team_heaviness"]    = th["all"]

    # Every skater of each team; the positions by row say who is at F or D each second.
    team_skaters: Dict[str, set] = {}
    for pid, team in teams.items():
        if listed.get(pid) in ("F", "D"):
            team_skaters.setdefault(team, set()).add(pid)

    # Loop 1 — forward line detection (per team)
    line_assignments: Dict[str, Dict[int, int]] = {
        team: assign_forward_lines(timeline_rows, ids, by_row) for team, ids in team_skaters.items()
    }

    # Loop 2 — deployment scoring for D
    deployment_scores = compute_deployment_scores(
        timeline_rows, positions, teams, line_assignments, by_row
    )

    # Loop 3 — D pair detection (must precede forward deployment scoring)
    pair_assignments: Dict[str, Dict[int, int]] = {
        team: assign_defense_pairs(timeline_rows, ids, by_row) for team, ids in team_skaters.items()
    }

    # One number per skater: his line at forward or his pair at defense, by his game position.
    line_numbers: Dict[int, int] = {}
    for team, ids in team_skaters.items():
        for pid in ids:
            source = line_assignments if positions.get(pid) == "F" else pair_assignments
            line_numbers[pid] = source[team][pid]

    # Loop 4 — forward deployment scoring (uses D pair assignments from Loop 3)
    fwd_deployment_scores = compute_forward_deployment_scores(
        timeline_rows, positions, teams, pair_assignments, by_row
    )
    deployment_scores.update(fwd_deployment_scores)

    return write_output(
        game_id, season, scores, toi, total_toi, positions, teams,
        line_numbers=line_numbers,
        deployment_scores=deployment_scores,
        listed=listed,
        seconds=seconds,
    )


def main():
    if len(sys.argv) < 3:
        print("Usage:")
        print("  python pipeline/competition/compute_competition.py <game_number> <season>")
        print("  python pipeline/competition/compute_competition.py <start> <end> <season>")
        print("\nExamples:")
        print("  python pipeline/competition/compute_competition.py 1 2025")
        print("  python pipeline/competition/compute_competition.py 1 900 2025")
        sys.exit(1)

    if len(sys.argv) == 3:
        # Single game mode
        try:
            game_number = int(sys.argv[1])
        except ValueError:
            print("Error: game_number must be an integer")
            sys.exit(1)
        season = sys.argv[2]

        out_path = run_game(game_number, season)
        print(f"Written: {out_path}")
    else:
        # Batch mode
        start = int(sys.argv[1])
        end = int(sys.argv[2])
        season = sys.argv[3]

        succeeded = 0
        failed = 0

        for game_number in range(start, end + 1):
            try:
                out_path = run_game(game_number, season)
                print(f"Written: {out_path}")
                succeeded += 1
            except Exception as e:
                print(f"Error processing game {game_number}: {e}")
                failed += 1

        print(f"\nBatch complete: {succeeded} succeeded, {failed} failed")
        sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
