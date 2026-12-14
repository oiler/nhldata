"""One season's public play files, as Parquet (v3.6.0, D167 to D173).

Writes three files into an output folder:

    plays.parquet      one row per event, from generated/flatplays/<game>.csv
    timelines.parquet  one row per second, from generated/timelines/csv/<game>.csv
    rosters.parquet    one row per player per game, from the play log's rosterSpots

Each is sorted by game, with 20 games to a row group and game_id statistics, so
a browser can read one game's rows with a few range requests. The NHL's raw JSON
isn't published (D171): only these derived tables.

Written with fastparquet (D174), which runs on mininet's CPU where DuckDB,
pyarrow, and Polars don't. It reads and writes 20 games at a time, so memory
stays small. It can't write list columns, so each side's skaters are text,
such as "8477493|8477495", as in the timeline CSVs.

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

import fastparquet
import pandas as pd

from pipeline.paths import season_dir

# The viewer fetches one row group to show a game, not the season.
GAMES_PER_ROW_GROUP = 20
COMPRESSION = "ZSTD"

# Output column, source column in the flattened CSV, type: Int32 (nullable) or str.
PLAY_COLUMNS = [
    ("event_id", "eventId", "Int32"),
    ("sort_order", "sortOrder", "Int32"),
    ("period", "periodDescriptor.number", "Int32"),
    ("period_type", "periodDescriptor.periodType", "str"),
    ("time_in_period", "timeInPeriod", "str"),
    ("situation_code", "situationCode", "str"),
    ("event_type", "typeDescKey", "str"),
    ("team_id", "details.eventOwnerTeamId", "Int32"),
    ("x", "details.xCoord", "Int32"),
    ("y", "details.yCoord", "Int32"),
    ("zone", "details.zoneCode", "str"),
    ("shot_type", "details.shotType", "str"),
    ("reason", "details.reason", "str"),
    ("secondary_reason", "details.secondaryReason", "str"),
    ("penalty_type", "details.descKey", "str"),
    ("penalty_severity", "details.typeCode", "str"),
    ("penalty_minutes", "details.duration", "Int32"),
    ("away_score", "details.awayScore", "Int32"),
    ("home_score", "details.homeScore", "Int32"),
    ("away_sog", "details.awaySOG", "Int32"),
    ("home_sog", "details.homeSOG", "Int32"),
    ("home_defending_side", "homeTeamDefendingSide", "str"),
    ("shooting_player_id", "details.shootingPlayerId", "Int32"),
    ("scoring_player_id", "details.scoringPlayerId", "Int32"),
    ("assist1_player_id", "details.assist1PlayerId", "Int32"),
    ("assist2_player_id", "details.assist2PlayerId", "Int32"),
    ("goalie_in_net_id", "details.goalieInNetId", "Int32"),
    ("hitting_player_id", "details.hittingPlayerId", "Int32"),
    ("hittee_player_id", "details.hitteePlayerId", "Int32"),
    ("blocking_player_id", "details.blockingPlayerId", "Int32"),
    ("winning_player_id", "details.winningPlayerId", "Int32"),
    ("losing_player_id", "details.losingPlayerId", "Int32"),
    ("committed_by_player_id", "details.committedByPlayerId", "Int32"),
    ("drawn_by_player_id", "details.drawnByPlayerId", "Int32"),
    ("served_by_player_id", "details.servedByPlayerId", "Int32"),
    ("player_id", "details.playerId", "Int32"),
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
    roster = roster.astype({"game_id": "int32", "team_id": "Int32", "player_id": "Int32",
                            "sweater_number": "Int32", "first_name": object,
                            "last_name": object, "position": object})
    teams = pd.DataFrame(teams, columns=["game_id", "team_id", "team_abbrev"])
    return roster, teams.astype({"game_id": "int32", "team_id": "Int32", "team_abbrev": object})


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


def _read_csvs(files: dict[int, Path]) -> pd.DataFrame:
    frames = []
    for game, path in files.items():
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        df.insert(0, "game_id", game)
        frames.append(df)
    # A field can be absent from some games' files; it's empty for those.
    return pd.concat(frames, ignore_index=True).fillna("")


def _int32(col: pd.Series, what: str) -> pd.Series:
    """Strict: an empty value is missing, anything else must be a whole number."""
    text = col.astype(str).str.strip()
    bad = text[(text != "") & ~text.str.fullmatch(r"-?\d+")]
    if len(bad):
        raise PlayFilesError(f"{what}: not a whole number: {sorted(set(bad))[:5]}")
    return pd.to_numeric(text.replace("", None)).astype("Int32")


def _text(col: pd.Series) -> pd.Series:
    return col.astype(object).where(col.astype(str) != "", None)


def _plays_chunk(files, teams: pd.DataFrame) -> pd.DataFrame:
    raw = _read_csvs(files)
    out = pd.DataFrame({"game_id": raw["game_id"].astype("int32")})
    for name, src, typ in PLAY_COLUMNS:
        col = raw[src] if src in raw else pd.Series([""] * len(raw))
        out[name] = _int32(col, src) if typ == "Int32" else _text(col)
    keys = out[["game_id", "event_id"]]
    dupes = keys[keys.duplicated()].head(5).values.tolist()
    if dupes:
        raise PlayFilesError(f"events repeat: {dupes}")
    clock = out["time_in_period"].fillna("")
    bad = out.loc[~clock.str.fullmatch(r"\d{1,2}:\d{2}"), ["game_id", "event_id"]]
    if len(bad):
        raise PlayFilesError(f"events with an unreadable clock: {bad.head(5).values.tolist()}")
    mm_ss = clock.str.split(":", expand=True).astype(int)
    out.insert(5, "seconds_into_period", (mm_ss[0] * 60 + mm_ss[1]).astype("int32"))
    out = out.merge(teams, on=["game_id", "team_id"], how="left")
    cols = list(out.columns)
    cols.insert(cols.index("team_id") + 1, cols.pop(cols.index("team_abbrev")))
    return out[cols].sort_values(["game_id", "sort_order", "event_id"], ignore_index=True)


def _timelines_chunk(files) -> pd.DataFrame:
    raw = _read_csvs(files)
    out = pd.DataFrame({
        "game_id": raw["game_id"].astype("int32"),
        "period": _int32(raw["period"], "period"),
        "seconds_into_period": _int32(raw["secondsIntoPeriod"], "secondsIntoPeriod"),
        "seconds_elapsed_game": _int32(raw["secondsElapsedGame"], "secondsElapsedGame"),
        "situation_code": _text(raw["situationCode"]),
        "strength": _text(raw["strength"]),
        "away_goalie_id": _int32(raw["awayGoalie"], "awayGoalie"),
        "home_goalie_id": _int32(raw["homeGoalie"], "homeGoalie"),
        "away_skater_count": _int32(raw["awaySkaterCount"], "awaySkaterCount"),
        "home_skater_count": _int32(raw["homeSkaterCount"], "homeSkaterCount"),
        "away_skater_ids": _text(raw["awaySkaters"]),
        "home_skater_ids": _text(raw["homeSkaters"]),
    })
    return out.sort_values(["game_id", "seconds_elapsed_game"], ignore_index=True)


def _write(path: Path, df: pd.DataFrame, append: bool) -> None:
    text = [c for c in df.columns if df[c].dtype == object]
    fastparquet.write(str(path), df, compression=COMPRESSION, append=append,
                      write_index=False, stats=["game_id"],
                      object_encoding={c: "utf8" for c in text})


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
        summary = {name: {"rows": 0, "games": 0}
                   for name in ("plays.parquet", "timelines.parquet", "rosters.parquet")}
        games = sorted(plays)
        for i in range(0, len(games), GAMES_PER_ROW_GROUP):
            chunk = games[i:i + GAMES_PER_ROW_GROUP]
            for name, df in (
                ("plays.parquet", _plays_chunk({g: plays[g] for g in chunk}, teams)),
                ("timelines.parquet", _timelines_chunk({g: timelines[g] for g in chunk})),
            ):
                _write(tmp / name, df, append=i > 0)
                summary[name]["rows"] += len(df)
                summary[name]["games"] += df["game_id"].nunique()
        roster = roster.merge(teams, on=["game_id", "team_id"], how="left")
        roster = roster[["game_id", "team_id", "team_abbrev", "player_id", "first_name",
                         "last_name", "sweater_number", "position"]]
        roster = roster.sort_values(["game_id", "team_id", "player_id"], ignore_index=True)
        _write(tmp / "rosters.parquet", roster, append=False)
        summary["rosters.parquet"] = {"rows": len(roster), "games": roster["game_id"].nunique()}
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in summary:
            (tmp / name).replace(out_dir / name)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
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
