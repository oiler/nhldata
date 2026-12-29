"""One row per 5v5 regular-season shot attempt, from the raw play files.

Inner Fenwick study (research/inner_fenwick/docs/2026-12-28-inner-fenwick-preregistration.md).

Usage: python research/inner_fenwick/build_attempts.py
Writes data/generated/inner_fenwick/attempts.csv (the laptop writes data/generated/, D76).
"""

import json
from pathlib import Path

import pandas as pd

from pipeline.paths import data_dir

SEASONS = ("2021", "2022", "2023", "2024", "2025")
ATTEMPT_TYPES = ("goal", "shot-on-goal", "missed-shot", "blocked-shot")
INNER_LINE = 54  # |x| of the top of the faceoff circles: dots at 69, radius 15
COLUMNS = ["season", "gameId", "gameDate", "home", "away", "team", "opponent", "type",
           "x", "y", "zone", "blocked"]


def is_inner(kind: str, zone, x, line: float = INNER_LINE) -> bool:
    """An unblocked attempt from the shooter's offensive zone at or below the top of the circles."""
    if kind == "blocked-shot" or zone != "O" or x is None or pd.isna(x):
        return False
    return abs(float(x)) >= line


def attempts_from_plays(plays: dict, season: str) -> list[dict]:
    """The 1551 attempts in one game's play file, credited to the shooting team.

    A blocked shot's owner is the blocking team, so the shooting team is the other one.
    """
    if plays.get("gameType") != 2:
        return []
    home_id, away_id = plays["homeTeam"]["id"], plays["awayTeam"]["id"]
    abbrev = {home_id: plays["homeTeam"]["abbrev"], away_id: plays["awayTeam"]["abbrev"]}
    rows = []
    for p in plays.get("plays", []):
        kind = p.get("typeDescKey")
        if kind not in ATTEMPT_TYPES or str(p.get("situationCode")) != "1551":
            continue
        d = p.get("details", {})
        owner = d.get("eventOwnerTeamId")
        if owner not in abbrev:
            continue
        shooter = (away_id if owner == home_id else home_id) if kind == "blocked-shot" else owner
        other = home_id if shooter == away_id else away_id
        rows.append({
            "season": season, "gameId": plays["id"], "gameDate": plays.get("gameDate"),
            "home": abbrev[home_id], "away": abbrev[away_id],
            "team": abbrev[shooter], "opponent": abbrev[other], "type": kind,
            "x": d.get("xCoord"), "y": d.get("yCoord"), "zone": d.get("zoneCode"),
            "blocked": kind == "blocked-shot",
        })
    return rows


def main() -> None:
    rows = []
    for season in SEASONS:
        files = sorted((data_dir() / season / "plays").glob("*.json"))
        for f in files:
            rows.extend(attempts_from_plays(json.loads(f.read_text()), season))
        print(f"{season}: {len(files)} play files")
    out = pd.DataFrame(rows, columns=COLUMNS)
    target = data_dir() / "generated" / "inner_fenwick"
    target.mkdir(parents=True, exist_ok=True)
    out.to_csv(target / "attempts.csv", index=False)
    print(f"{len(out)} attempts in {out.gameId.nunique()} games -> {target / 'attempts.csv'}")


if __name__ == "__main__":
    main()
