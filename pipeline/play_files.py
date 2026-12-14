"""One season's public play files, as Parquet (v3.6.0, D167 to D173).

Writes three files into an output folder:

    plays.parquet      one row per event, from generated/flatplays/<game>.csv
    timelines.parquet  one row per second, from generated/timelines/csv/<game>.csv
    rosters.parquet    one row per player per game, from the play log's rosterSpots

Each is sorted by game, so a browser can read one game's rows with a few range
requests. The NHL's raw JSON isn't published (D171): only these derived tables.

The build refuses, writing nothing, when a scored game in the season's league.db
lacks any of the three inputs, when the inputs don't cover the same games, or
when an event repeats.

Usage:
    python pipeline/play_files.py <season> <out_dir>
"""

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import duckdb
import pandas as pd

from pipeline.paths import season_dir

# About 20 games a row group: the viewer fetches one game's rows, not the season.
PLAYS_ROW_GROUP = 20 * 330
TIMELINES_ROW_GROUP = 20 * 3700

# Output column, source column in the flattened CSV, type.
PLAY_COLUMNS = [
    ("event_id", "eventId", "INTEGER"),
    ("sort_order", "sortOrder", "INTEGER"),
    ("period", "periodDescriptor.number", "INTEGER"),
    ("period_type", "periodDescriptor.periodType", "VARCHAR"),
    ("time_in_period", "timeInPeriod", "VARCHAR"),
    ("situation_code", "situationCode", "VARCHAR"),
    ("event_type", "typeDescKey", "VARCHAR"),
    ("team_id", "details.eventOwnerTeamId", "INTEGER"),
    ("x", "details.xCoord", "INTEGER"),
    ("y", "details.yCoord", "INTEGER"),
    ("zone", "details.zoneCode", "VARCHAR"),
    ("shot_type", "details.shotType", "VARCHAR"),
    ("reason", "details.reason", "VARCHAR"),
    ("secondary_reason", "details.secondaryReason", "VARCHAR"),
    ("penalty_type", "details.descKey", "VARCHAR"),
    ("penalty_severity", "details.typeCode", "VARCHAR"),
    ("penalty_minutes", "details.duration", "INTEGER"),
    ("away_score", "details.awayScore", "INTEGER"),
    ("home_score", "details.homeScore", "INTEGER"),
    ("away_sog", "details.awaySOG", "INTEGER"),
    ("home_sog", "details.homeSOG", "INTEGER"),
    ("home_defending_side", "homeTeamDefendingSide", "VARCHAR"),
    ("shooting_player_id", "details.shootingPlayerId", "INTEGER"),
    ("scoring_player_id", "details.scoringPlayerId", "INTEGER"),
    ("assist1_player_id", "details.assist1PlayerId", "INTEGER"),
    ("assist2_player_id", "details.assist2PlayerId", "INTEGER"),
    ("goalie_in_net_id", "details.goalieInNetId", "INTEGER"),
    ("hitting_player_id", "details.hittingPlayerId", "INTEGER"),
    ("hittee_player_id", "details.hitteePlayerId", "INTEGER"),
    ("blocking_player_id", "details.blockingPlayerId", "INTEGER"),
    ("winning_player_id", "details.winningPlayerId", "INTEGER"),
    ("losing_player_id", "details.losingPlayerId", "INTEGER"),
    ("committed_by_player_id", "details.committedByPlayerId", "INTEGER"),
    ("drawn_by_player_id", "details.drawnByPlayerId", "INTEGER"),
    ("served_by_player_id", "details.servedByPlayerId", "INTEGER"),
    ("player_id", "details.playerId", "INTEGER"),
]


class PlayFilesError(Exception):
    pass


def _game_files(folder: Path) -> dict[int, Path]:
    return {int(p.stem): p for p in sorted(folder.glob("*.csv"))} if folder.is_dir() else {}


def _scored_games(season: Path) -> set[int]:
    db = season / "generated" / "browser" / "league.db"
    if not db.is_file():
        raise PlayFilesError(f"no league.db at {db}")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return {g for (g,) in con.execute(
            "SELECT gameId FROM games WHERE awayTeam_score IS NOT NULL")}
    finally:
        con.close()


def _rosters(play_logs: dict[int, Path]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rosters and each game's two teams, from the raw play log."""
    players, teams = [], []
    for game, path in play_logs.items():
        try:
            log = json.loads(path.read_text())
            for side in ("awayTeam", "homeTeam"):
                teams.append((game, int(log[side]["id"]), str(log[side]["abbrev"])))
            for spot in log["rosterSpots"]:
                players.append((
                    game, int(spot["teamId"]), int(spot["playerId"]),
                    (spot.get("firstName") or {}).get("default"),
                    (spot.get("lastName") or {}).get("default"),
                    spot.get("sweaterNumber"), spot.get("positionCode"),
                ))
        except (ValueError, KeyError, TypeError) as e:
            raise PlayFilesError(f"{path.name}: unreadable play log ({e!r})") from e
    roster = pd.DataFrame(players, columns=[
        "game_id", "team_id", "player_id", "first_name", "last_name", "sweater_number", "position"])
    roster["sweater_number"] = roster["sweater_number"].astype("Int64")
    return roster, pd.DataFrame(teams, columns=["game_id", "team_id", "team_abbrev"])


def _check_coverage(scored, plays, timelines, rosters) -> None:
    inputs = {"plays": set(plays), "timeline": set(timelines), "roster": set(rosters)}
    for name, games in inputs.items():
        missing = sorted(scored - games)
        if missing:
            raise PlayFilesError(f"scored games with no {name}: {missing[:10]}")
    every = set().union(*inputs.values())
    for name, games in inputs.items():
        missing = sorted(every - games)
        if missing:
            raise PlayFilesError(f"games with other inputs but no {name}: {missing[:10]}")


def _sql_list(paths) -> str:
    return "[" + ", ".join("'" + str(p).replace("'", "''") + "'" for p in paths) + "]"


def _plays_sql(con, files) -> str:
    con.execute(f"""
        CREATE TABLE raw_plays AS SELECT * FROM read_csv({_sql_list(files)},
            all_varchar = true, union_by_name = true, filename = true, header = true)
    """)
    present = {r[0] for r in con.execute("DESCRIBE raw_plays").fetchall()}
    cols = []
    for out, src, typ in PLAY_COLUMNS:
        value = f'CAST(NULLIF("{src}", \'\') AS {typ})' if src in present else f"NULL::{typ}"
        cols.append(f"{value} AS {out}")
    return f"""
        SELECT CAST(regexp_extract(filename, '(\\d+)\\.csv$', 1) AS INTEGER) AS game_id,
               {", ".join(cols)}
        FROM raw_plays
    """


def build(season: Path, out_dir: Path) -> dict:
    """Write the season's three files into out_dir. Returns rows and games per file."""
    season = Path(season)
    plays = _game_files(season / "generated" / "flatplays")
    timelines = _game_files(season / "generated" / "timelines" / "csv")
    logs_dir = season / "plays"
    play_logs = {int(p.stem): p for p in sorted(logs_dir.glob("*.json"))} if logs_dir.is_dir() else {}
    # Only games with flattened plays or a timeline need a roster; the play
    # log folder can hold games that haven't been processed yet.
    play_logs = {g: p for g, p in play_logs.items() if g in plays or g in timelines}
    scored = _scored_games(season)
    _check_coverage(scored, plays, timelines, play_logs)
    if not plays:
        raise PlayFilesError(f"no games in {season}")

    roster, teams = _rosters(play_logs)
    # Beside out_dir, so the final rename stays on one file system.
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".play-files-", dir=out_dir.parent))
    try:
        with duckdb.connect() as con:
            con.register("roster_df", roster)
            con.register("teams_df", teams)
            summary = _write(con, plays, timelines, tmp)
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in summary:
            (tmp / name).replace(out_dir / name)
    except duckdb.Error as e:
        raise PlayFilesError(f"unreadable input: {e}") from e
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return summary


def _write(con, plays, timelines, tmp: Path) -> dict:
    con.execute(f"CREATE TABLE plays AS {_plays_sql(con, plays.values())}")
    dupes = con.execute("""
        SELECT game_id, event_id FROM plays GROUP BY ALL HAVING COUNT(*) > 1 LIMIT 5
    """).fetchall()
    if dupes:
        raise PlayFilesError(f"events repeat: {dupes}")
    bad_clock = con.execute("""
        SELECT game_id, event_id FROM plays
        WHERE NOT regexp_full_match(coalesce(time_in_period, ''), '\\d{1,2}:\\d{2}') LIMIT 5
    """).fetchall()
    if bad_clock:
        raise PlayFilesError(f"events with an unreadable clock: {bad_clock}")
    con.execute(f"""
        COPY (
            SELECT p.game_id, p.event_id, p.sort_order, p.period, p.period_type,
                   CAST(split_part(p.time_in_period, ':', 1) AS INTEGER) * 60
                     + CAST(split_part(p.time_in_period, ':', 2) AS INTEGER) AS seconds_into_period,
                   p.* EXCLUDE (game_id, event_id, sort_order, period, period_type, team_id),
                   p.team_id, t.team_abbrev
            FROM plays p
            LEFT JOIN teams_df t ON t.game_id = p.game_id AND t.team_id = p.team_id
            ORDER BY p.game_id, p.sort_order, p.event_id
        ) TO '{tmp / "plays.parquet"}'
        (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE {PLAYS_ROW_GROUP})
    """)
    con.execute(f"""
        COPY (
            SELECT CAST(regexp_extract(filename, '(\\d+)\\.csv$', 1) AS INTEGER) AS game_id,
                   CAST(period AS INTEGER) AS period,
                   CAST(secondsIntoPeriod AS INTEGER) AS seconds_into_period,
                   CAST(secondsElapsedGame AS INTEGER) AS seconds_elapsed_game,
                   situationCode AS situation_code,
                   strength,
                   CAST(NULLIF(awayGoalie, '') AS INTEGER) AS away_goalie_id,
                   CAST(NULLIF(homeGoalie, '') AS INTEGER) AS home_goalie_id,
                   CAST(awaySkaterCount AS INTEGER) AS away_skater_count,
                   CAST(homeSkaterCount AS INTEGER) AS home_skater_count,
                   CAST(string_split(NULLIF(coalesce(awaySkaters, ''), ''), '|') AS INTEGER[])
                     AS away_skater_ids,
                   CAST(string_split(NULLIF(coalesce(homeSkaters, ''), ''), '|') AS INTEGER[])
                     AS home_skater_ids
            FROM read_csv({_sql_list(timelines.values())}, all_varchar = true,
                          union_by_name = true, filename = true, header = true)
            ORDER BY game_id, seconds_elapsed_game
        ) TO '{tmp / "timelines.parquet"}'
        (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE {TIMELINES_ROW_GROUP})
    """)
    con.execute(f"""
        COPY (
            SELECT r.game_id, r.team_id, t.team_abbrev, r.player_id, r.first_name,
                   r.last_name, CAST(r.sweater_number AS INTEGER) AS sweater_number, r.position
            FROM roster_df r
            LEFT JOIN teams_df t USING (game_id, team_id)
            ORDER BY r.game_id, r.team_id, r.player_id
        ) TO '{tmp / "rosters.parquet"}' (FORMAT parquet, COMPRESSION zstd)
    """)
    summary = {}
    for name in ("plays.parquet", "timelines.parquet", "rosters.parquet"):
        rows, games = con.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT game_id) FROM read_parquet('{tmp / name}')"
        ).fetchone()
        summary[name] = {"rows": rows, "games": games}
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("season")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args(argv)
    try:
        summary = build(season_dir(args.season), args.out_dir)
    except PlayFilesError as e:
        print(f"play files refused: {e}", file=sys.stderr)
        return 1
    for name, s in summary.items():
        print(f"{name}: {s['rows']} rows, {s['games']} games")
    return 0


if __name__ == "__main__":
    sys.exit(main())
