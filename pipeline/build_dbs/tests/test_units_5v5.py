import pandas as pd

from pipeline.build_dbs.build_league_db import MIN_UNIT_STINT, units_for_game

# Away: forwards 21 22 23 24, defense 31 32 33. Home: forwards 51 52 53, defense 61 62.
POS = {**{p: "F" for p in (21, 22, 23, 24, 51, 52, 53)},
       **{p: "D" for p in (31, 32, 33, 61, 62)}}
TEAM = {**{p: "EDM" for p in (21, 22, 23, 24, 31, 32, 33)},
        **{p: "SEA" for p in (51, 52, 53, 61, 62)}}
AWAY = [21, 22, 23, 31, 32]
HOME = [51, 52, 53, 61, 62]


def _rows(n, away=AWAY, home=HOME, code="1551", period=1, start=0):
    return [{"period": str(period), "secondsIntoPeriod": str(start + s), "situationCode": code,
             "awaySkaters": "|".join(map(str, away)), "homeSkaters": "|".join(map(str, home))}
            for s in range(n)]


def _units(timeline, flat=None):
    flat = flat if flat is not None else pd.DataFrame(columns=_EV)
    return units_for_game(flat, timeline, 7, POS, TEAM)


def _row(df, *ids):
    ids = list(ids) + [None] * (3 - len(ids))
    hit = df[(df.player1 == ids[0]) & (df.player2 == ids[1])
             & ((df.player3 == ids[2]) if ids[2] is not None else df.player3.isna())]
    return None if hit.empty else hit.iloc[0]


_EV = ["typeDescKey", "situationCode", "timeInPeriod", "periodDescriptor.number",
       "details.shootingPlayerId", "details.scoringPlayerId"]


def _shot(second, shooter, kind="shot-on-goal", code="1551"):
    return {"typeDescKey": kind, "situationCode": code, "timeInPeriod": f"00:{second:02d}",
            "periodDescriptor.number": 1, "details.shootingPlayerId": shooter,
            "details.scoringPlayerId": None}


def test_the_minimum_is_twenty_seconds():
    assert MIN_UNIT_STINT == 20


def test_a_unit_with_a_twenty_second_stretch_is_listed():
    out = _units(_rows(20))
    trio = _row(out, 21, 22, 23)
    assert (trio.gameId, trio.team, trio.kind) == (7, "EDM", "F")
    assert (trio.seconds, trio.stints, trio.longest_stint) == (20, 1, 20)


def test_a_unit_with_only_nineteen_seconds_is_left_out():
    assert _units(_rows(19)).empty


def test_a_stretch_ends_when_the_unit_breaks_up():
    other = [21, 22, 24, 31, 32]
    out = _units(_rows(15) + _rows(5, away=other, start=15) + _rows(20, start=20))
    trio = _row(out, 21, 22, 23)
    assert (trio.seconds, trio.stints, trio.longest_stint) == (35, 2, 20)
    assert _row(out, 21, 22, 24) is None  # 5 seconds together


def test_a_stretch_ends_at_a_second_that_isnt_5v5_and_that_second_doesnt_count():
    out = _units(_rows(15) + _rows(1, code="1451", start=15) + _rows(15, start=16))
    assert _row(out, 21, 22, 23) is None
    out = _units(_rows(15) + _rows(1, code="1451", start=15) + _rows(20, start=16))
    trio = _row(out, 21, 22, 23)
    assert (trio.seconds, trio.stints, trio.longest_stint) == (35, 2, 20)


def test_a_stretch_ends_at_the_end_of_a_period():
    out = _units(_rows(10, start=1190) + _rows(10, period=2))
    assert _row(out, 21, 22, 23) is None


def test_four_forwards_credit_every_trio_within_them():
    out = _units(_rows(20, away=[21, 22, 23, 24, 31]))
    trios = out[(out.team == "EDM") & (out.kind == "F")]
    assert len(trios) == 4


def test_defense_pairs_are_found_with_ids_in_order_and_no_third_player():
    out = _units(_rows(20, away=[23, 21, 22, 32, 31]))
    pair = _row(out, 31, 32)
    assert pair.kind == "D" and pd.isna(pair.player3)
    assert _row(out, 21, 22, 23) is not None
    assert set(out.team) == {"EDM", "SEA"}


def test_attempts_count_for_and_against_while_every_member_is_on_the_ice():
    timeline = _rows(10) + _rows(20, away=[21, 22, 24, 31, 32], start=10) + _rows(20, start=30)
    flat = pd.DataFrame([
        _shot(5, 21),                      # EDM attempt, 21-22-23 on: CF for that trio
        _shot(12, 22, kind="missed-shot"),  # 23 is off: not this trio's, but 21-22-24's
        _shot(35, 51, kind="goal"),         # SEA attempt against 21-22-23
        _shot(40, 52, kind="blocked-shot"),
        _shot(45, 53, kind="hit"),          # not an attempt
        _shot(46, 53, code="1451"),         # not 5v5
    ])
    flat.loc[2, ["details.shootingPlayerId", "details.scoringPlayerId"]] = [None, 51]
    out = _units(timeline, flat)
    trio = _row(out, 21, 22, 23)
    assert (trio.cf, trio.ca) == (1, 2)
    assert (_row(out, 21, 22, 24).cf, _row(out, 21, 22, 24).ca) == (1, 0)
    sea = _row(out, 51, 52, 53)
    assert (sea.cf, sea.ca) == (2, 2)
    pair = _row(out, 31, 32)
    assert (pair.cf, pair.ca) == (2, 2)


def test_no_timeline_gives_no_units():
    assert _units([]).empty


def test_the_build_writes_units_beside_onice_and_skips_a_game_without_a_timeline(tmp_path, monkeypatch):
    import csv
    import sqlite3

    from pipeline.build_dbs import build_league_db as bl

    flat_dir = tmp_path / "generated" / "flatplays"
    tl_dir = tmp_path / "generated" / "timelines" / "csv"
    flat_dir.mkdir(parents=True)
    tl_dir.mkdir(parents=True)
    for gid in (7, 8):
        pd.DataFrame([_shot(5, 21)]).to_csv(flat_dir / f"{gid}.csv", index=False)
    rows = _rows(25)
    with open(tl_dir / "7.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    monkeypatch.setattr(bl, "SEASON_DIR", str(tmp_path))
    monkeypatch.setattr(bl, "FLATPLAYS_DIR", str(flat_dir))
    conn = sqlite3.connect(":memory:")
    pd.DataFrame([{"gameId": g, "playerId": p, "position": POS[p], "team": TEAM[p]}
                  for g in (7, 8) for p in POS]).to_sql("competition", conn, index=False)
    bl.build_onice_5v5_table(conn)
    units = pd.read_sql("SELECT * FROM units_5v5", conn)
    assert set(units.gameId) == {7}
    assert list(units.columns) == bl.UNIT_COLUMNS
    trio = _row(units, 21, 22, 23)
    assert (trio.seconds, trio.cf, trio.ca) == (25, 1, 0)
    assert set(pd.read_sql("SELECT gameId FROM onice_5v5", conn).gameId) == {7}
    assert list(pd.read_sql("SELECT * FROM starts_5v5", conn).columns) == bl.STARTS_COLUMNS


def test_the_build_writes_an_empty_units_table_when_no_game_has_a_timeline(tmp_path, monkeypatch):
    import sqlite3

    from pipeline.build_dbs import build_league_db as bl

    flat_dir = tmp_path / "generated" / "flatplays"
    flat_dir.mkdir(parents=True)
    pd.DataFrame([_shot(5, 21)]).to_csv(flat_dir / "7.csv", index=False)
    monkeypatch.setattr(bl, "SEASON_DIR", str(tmp_path))
    monkeypatch.setattr(bl, "FLATPLAYS_DIR", str(flat_dir))
    conn = sqlite3.connect(":memory:")
    pd.DataFrame(columns=["gameId", "playerId", "position", "team"]).to_sql("competition", conn, index=False)
    bl.build_onice_5v5_table(conn)
    assert list(pd.read_sql("SELECT * FROM units_5v5", conn).columns) == bl.UNIT_COLUMNS


def test_a_defenseman_flipped_to_forward_forms_a_trio_not_a_pair():
    # v3.10.0: 33, listed D, plays forward with 21 and 22 for 30 seconds.
    timeline = _rows(30, away=[21, 22, 33, 31, 32])
    flips = {(1, s): {33: "F"} for s in range(30)}
    out = units_for_game(pd.DataFrame(columns=_EV), timeline, 7, POS, TEAM, flips=flips)
    assert _row(out, 21, 22, 33) is not None and _row(out, 21, 22, 33).kind == "F"
    assert _row(out, 31, 33) is None and _row(out, 32, 33) is None
    assert _row(out, 31, 32).seconds == 30
    # Without the flips, the listed positions give three pairs and no trio.
    plain = _units(timeline)
    assert _row(plain, 21, 22, 33) is None and _row(plain, 31, 33) is not None


def test_units_count_inner_fenwick_together():
    # v3.11.3: EDM's inner shot, SEA's wide shot, EDM's blocked shot from an inner spot.
    cols = _EV + ["details.zoneCode", "details.xCoord", "details.yCoord"]
    def ev(second, shooter, kind, zone, x, y):
        return {**_shot(second, shooter, kind), "details.zoneCode": zone, "details.xCoord": x, "details.yCoord": y}
    flat = pd.DataFrame([ev(3, 21, "shot-on-goal", "O", 75, 5),
                         ev(4, 51, "missed-shot", "O", -70, 30),
                         ev(5, 22, "blocked-shot", "D", 70, 0)], columns=cols)
    out = _units(_rows(20), flat)
    trio = _row(out, 21, 22, 23)
    assert (trio.cf, trio.ca, trio.inf, trio.ina) == (2, 1, 1, 0)
    pair = _row(out, 61, 62)
    assert (pair.inf, pair.ina) == (0, 1)
