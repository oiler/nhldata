import csv
import json
import sqlite3

import fastparquet
import pandas as pd
import pytest

from pipeline import play_files

AWAY, HOME = 13, 12

PLAY_HEADER = [
    "eventId", "sortOrder", "timeInPeriod", "timeRemaining", "situationCode", "typeCode",
    "typeDescKey", "periodDescriptor.maxRegulationPeriods", "periodDescriptor.number",
    "periodDescriptor.periodType", "details.eventOwnerTeamId", "details.xCoord",
    "details.yCoord", "details.zoneCode", "details.shotType", "details.shootingPlayerId",
    "details.scoringPlayerId", "details.scoringPlayerTotal", "details.assist1PlayerId",
    "details.goalieInNetId", "details.awayScore", "details.homeScore", "details.typeCode",
    "details.descKey", "details.duration", "details.highlightClip", "homeTeamDefendingSide",
]


def _play(event_id, sort_order, clock, kind, team="", shooter="", scorer="", **extra):
    row = dict.fromkeys(PLAY_HEADER, "")
    row.update({
        "eventId": event_id, "sortOrder": sort_order, "timeInPeriod": clock,
        "situationCode": "1551", "typeDescKey": kind, "periodDescriptor.number": 1,
        "periodDescriptor.periodType": "REG", "details.eventOwnerTeamId": team,
        "details.shootingPlayerId": shooter, "details.scoringPlayerId": scorer,
        "homeTeamDefendingSide": "right",
    })
    row.update(extra)
    return row


def _plays(game):
    return [
        _play(1, 1, "00:00", "period-start"),
        _play(7, 9, "12:34", "goal", team=AWAY, scorer=101, **{
            "details.assist1PlayerId": 102, "details.goalieInNetId": 201,
            "details.awayScore": 1, "details.homeScore": 0, "details.xCoord": -80,
            "details.highlightClip": 6360001, "details.scoringPlayerTotal": 3,
        }),
        _play(5, 5, "03:10", "shot-on-goal", team=HOME, shooter=202),
    ]


def _write_csv(path, rows, header):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)


TIMELINE_HEADER = [
    "period", "secondsIntoPeriod", "secondsElapsedGame", "situationCode", "strength",
    "awayGoalie", "awaySkaterCount", "awaySkaters", "homeSkaterCount", "homeGoalie", "homeSkaters",
]


def _timeline(game):
    return [
        {"period": 1, "secondsIntoPeriod": s, "secondsElapsedGame": s, "situationCode": "1551",
         "strength": "5v5", "awayGoalie": 100, "awaySkaterCount": 2, "awaySkaters": "101|102",
         "homeSkaterCount": 1, "homeGoalie": 201 if s else "", "homeSkaters": "202"}
        for s in range(3)
    ]


def _roster(game):
    return {
        "id": game,
        "awayTeam": {"id": AWAY, "abbrev": "FLA"},
        "homeTeam": {"id": HOME, "abbrev": "CAR"},
        "rosterSpots": [
            {"teamId": AWAY, "playerId": 101, "firstName": {"default": "Sam"},
             "lastName": {"default": "Reinhart"}, "sweaterNumber": 13, "positionCode": "C"},
            {"teamId": HOME, "playerId": 202, "firstName": {"default": "Seth"},
             "lastName": {"default": "Jarvis"}, "sweaterNumber": 24, "positionCode": "R"},
        ],
    }


def _season(tmp_path, games=(2026020001, 2026020002), scored=None,
            plays=True, timelines=True, rosters=True):
    """A season folder in the pipeline's layout, with one league.db."""
    d = tmp_path / "2026"
    gen = d / "generated"
    for g in games:
        if plays is True or g in plays:
            _write_csv(gen / "flatplays" / f"{g}.csv", _plays(g), PLAY_HEADER)
        if timelines is True or g in timelines:
            _write_csv(gen / "timelines" / "csv" / f"{g}.csv", _timeline(g), TIMELINE_HEADER)
        if rosters is True or g in rosters:
            (d / "plays").mkdir(parents=True, exist_ok=True)
            (d / "plays" / f"{g}.json").write_text(json.dumps(_roster(g)))
    (gen / "browser").mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(gen / "browser" / "league.db")
    con.execute("CREATE TABLE games (gameId INTEGER, gameDate TEXT, awayTeam_score INTEGER)")
    con.executemany("INSERT INTO games VALUES (?, '2026-10-01', 1)",
                    [(g,) for g in (games if scored is None else scored)])
    con.commit()
    con.close()
    return d


def _rows(path, **where):
    """The file's rows as dicts, with missing values as None, filtered by column values."""
    df = fastparquet.ParquetFile(path).to_pandas()
    rows = [{k: (None if v is pd.NA or v is None or v != v else v) for k, v in r.items()}
            for r in df.to_dict("records")]
    return [r for r in rows if all(r[k] == v for k, v in where.items())]


def _build(tmp_path, **kw):
    out = tmp_path / "out"
    summary = play_files.build(_season(tmp_path, **kw), out)
    return out, summary


def test_plays_rename_fields_and_parse_the_clock(tmp_path):
    out, _ = _build(tmp_path)
    goal = _rows(out / "plays.parquet", event_type="goal")[0]
    assert goal["game_id"] == 2026020001
    assert goal["time_in_period"] == "12:34"
    assert goal["seconds_into_period"] == 754
    assert goal["situation_code"] == "1551"
    assert goal["scoring_player_id"] == 101
    assert goal["assist1_player_id"] == 102
    assert goal["goalie_in_net_id"] == 201
    assert goal["x"] == -80
    assert goal["away_score"] == 1


def test_plays_join_the_event_team_abbreviation(tmp_path):
    out, _ = _build(tmp_path)
    rows = _rows(out / "plays.parquet", game_id=2026020001)
    assert {r["event_type"]: r["team_abbrev"] for r in rows} == {
        "period-start": None, "goal": "FLA", "shot-on-goal": "CAR"}


def test_plays_leave_out_clips_and_running_totals(tmp_path):
    out, _ = _build(tmp_path)
    cols = set(_rows(out / "plays.parquet")[0])
    assert not {c for c in cols if "clip" in c or "total" in c}


def test_a_field_absent_from_every_game_is_a_null_column(tmp_path):
    out, _ = _build(tmp_path)
    rows = _rows(out / "plays.parquet")
    assert all(r["assist2_player_id"] is None for r in rows)


def test_plays_are_sorted_by_game_then_sort_order(tmp_path):
    out, _ = _build(tmp_path)
    keys = [(r["game_id"], r["sort_order"]) for r in _rows(out / "plays.parquet")]
    assert keys == sorted(keys)


def test_timelines_hold_skaters_as_text(tmp_path):
    out, _ = _build(tmp_path)
    rows = _rows(out / "timelines.parquet", game_id=2026020001)
    assert rows[0]["away_skater_ids"] == "101|102"
    assert rows[0]["home_skater_ids"] == "202"
    assert rows[0]["home_goalie_id"] is None
    assert rows[1]["home_goalie_id"] == 201
    assert [r["seconds_into_period"] for r in rows] == [0, 1, 2]


def test_rosters_come_from_the_play_log(tmp_path):
    out, _ = _build(tmp_path)
    rows = sorted(_rows(out / "rosters.parquet", game_id=2026020001), key=lambda r: r["player_id"])
    assert rows[0] == {
        "game_id": 2026020001, "team_id": AWAY, "team_abbrev": "FLA", "player_id": 101,
        "first_name": "Sam", "last_name": "Reinhart", "sweater_number": 13, "position": "C"}


def test_summary_counts_rows_and_games(tmp_path):
    _, summary = _build(tmp_path)
    assert summary == {
        "plays.parquet": {"rows": 6, "games": 2},
        "timelines.parquet": {"rows": 6, "games": 2},
        "rosters.parquet": {"rows": 4, "games": 2},
    }


@pytest.mark.parametrize("missing", ["plays", "timelines", "rosters"])
def test_a_scored_game_missing_a_file_is_refused(tmp_path, missing):
    with pytest.raises(play_files.PlayFilesError, match="2026020002"):
        _build(tmp_path, **{missing: [2026020001]})


def test_a_game_with_plays_but_no_timeline_is_refused_even_if_unscored(tmp_path):
    with pytest.raises(play_files.PlayFilesError, match="2026020002"):
        _build(tmp_path, scored=[2026020001], timelines=[2026020001])


def test_a_repeated_event_is_refused(tmp_path):
    season = _season(tmp_path)
    path = season / "generated" / "flatplays" / "2026020001.csv"
    rows = _plays(2026020001)
    _write_csv(path, rows + rows[:1], PLAY_HEADER)
    with pytest.raises(play_files.PlayFilesError, match="repeat"):
        play_files.build(season, tmp_path / "out")


def test_a_refused_build_leaves_the_previous_files_alone(tmp_path):
    season = _season(tmp_path)
    out = tmp_path / "out"
    play_files.build(season, out)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    rows = _plays(2026020001)
    _write_csv(season / "generated" / "flatplays" / "2026020001.csv", rows + rows[:1], PLAY_HEADER)
    with pytest.raises(play_files.PlayFilesError):
        play_files.build(season, out)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".play-files-")]


def test_game_ids_are_32_bit_so_browsers_read_them_as_numbers(tmp_path):
    out, _ = _build(tmp_path)
    for name in ("plays.parquet", "timelines.parquet", "rosters.parquet"):
        assert fastparquet.ParquetFile(out / name).dtypes["game_id"] == "int32"


def test_each_row_group_holds_whole_games_with_game_id_stats(tmp_path, monkeypatch):
    monkeypatch.setattr(play_files, "GAMES_PER_ROW_GROUP", 1)
    out, _ = _build(tmp_path)
    for name in ("plays.parquet", "timelines.parquet"):
        pf = fastparquet.ParquetFile(out / name)
        stats = pf.statistics
        assert stats["min"]["game_id"] == [2026020001, 2026020002]
        assert stats["max"]["game_id"] == [2026020001, 2026020002]


def test_a_player_id_that_is_not_a_number_is_refused(tmp_path):
    season = _season(tmp_path)
    rows = _plays(2026020001)
    rows[2]["details.shootingPlayerId"] = "8477x93"
    _write_csv(season / "generated" / "flatplays" / "2026020001.csv", rows, PLAY_HEADER)
    with pytest.raises(play_files.PlayFilesError, match="8477x93"):
        play_files.build(season, tmp_path / "out")


def test_a_field_present_in_only_some_games_is_empty_for_the_others(tmp_path):
    season = _season(tmp_path)
    rows = _plays(2026020002)
    rows[1]["details.assist2PlayerId"] = 103
    _write_csv(season / "generated" / "flatplays" / "2026020002.csv", rows,
               PLAY_HEADER + ["details.assist2PlayerId"])
    play_files.build(season, tmp_path / "out")
    goals = _rows(tmp_path / "out" / "plays.parquet", event_type="goal")
    assert {r["game_id"]: r["assist2_player_id"] for r in goals} == {
        2026020001: None, 2026020002: 103}
