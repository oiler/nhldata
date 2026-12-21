"""Deployed starts (v3.9.0, D194): 5v5 faceoffs a skater was on the ice for, by zone."""

import pandas as pd

from pipeline.build_dbs.build_league_db import deployed_starts_for_game, units_for_game

HOME_ID, AWAY_ID = 10, 20
AWAY = [21, 22, 23, 31, 32]
HOME = [51, 52, 53, 61, 62]
POS = {**{p: "F" for p in (21, 22, 23, 51, 52, 53)}, **{p: "D" for p in (31, 32, 61, 62)}}
TEAM = {**{p: "EDM" for p in AWAY}, **{p: "SEA" for p in HOME}}
COLUMNS = ["sortOrder", "typeDescKey", "situationCode", "timeInPeriod", "periodDescriptor.number",
           "details.zoneCode", "details.eventOwnerTeamId", "details.reason", "details.secondaryReason",
           "details.shootingPlayerId", "details.scoringPlayerId"]


def _timeline(seconds=60, away=AWAY, home=HOME):
    return [{"period": "1", "secondsIntoPeriod": str(s), "situationCode": "1551",
             "awaySkaters": "|".join(map(str, away)), "homeSkaters": "|".join(map(str, home))}
            for s in range(seconds)]


def _faceoff(second, zone, winner=HOME_ID, code="1551"):
    return {"typeDescKey": "faceoff", "situationCode": code, "timeInPeriod": f"00:{second:02d}",
            "periodDescriptor.number": 1, "details.zoneCode": zone, "details.eventOwnerTeamId": winner}


def _event(second, kind, **details):
    return {"typeDescKey": kind, "situationCode": "1551", "timeInPeriod": f"00:{second:02d}",
            "periodDescriptor.number": 1, **{f"details.{k}": v for k, v in details.items()}}


def _plays(*events):
    rows = [{**e, "sortOrder": i} for i, e in enumerate(events)]
    return pd.DataFrame(rows, columns=COLUMNS)


def _starts(plays, timeline=None):
    out = deployed_starts_for_game(plays, timeline or _timeline(), 7, HOME_ID)
    return {int(r.playerId): (r.oz, r.nz, r.dz) for r in out.itertuples()}


def test_the_zone_is_turned_around_for_the_team_that_lost_the_faceoff():
    starts = _starts(_plays(_faceoff(5, "O")))
    assert starts[51] == (1, 0, 0) and starts[21] == (0, 0, 1)
    starts = _starts(_plays(_faceoff(5, "D", winner=AWAY_ID)))
    assert starts[21] == (0, 0, 1) and starts[51] == (1, 0, 0)


def test_a_neutral_zone_faceoff_is_nz_for_both_teams():
    starts = _starts(_plays(_event(0, "period-start"), _faceoff(0, "N")))
    assert starts[51] == (0, 1, 0) and starts[21] == (0, 1, 0)


def test_after_an_icing_the_team_in_its_own_zone_does_not_count_it():
    starts = _starts(_plays(_event(5, "stoppage", reason="icing"), _faceoff(5, "D", winner=AWAY_ID)))
    assert starts[51] == (1, 0, 0)
    assert 21 not in starts


def test_an_icing_is_found_past_a_delayed_penalty():
    starts = _starts(_plays(_event(5, "stoppage", reason="icing"), _event(5, "delayed-penalty"),
                            _faceoff(5, "O")))
    assert 21 not in starts and starts[51] == (1, 0, 0)


def test_an_icing_given_as_the_second_reason_counts_too():
    starts = _starts(_plays(_event(5, "stoppage", reason="tv-timeout", secondaryReason="icing"),
                            _faceoff(5, "O")))
    assert 21 not in starts


def test_a_defensive_zone_faceoff_after_another_stoppage_counts():
    starts = _starts(_plays(_event(5, "stoppage", reason="offside"), _faceoff(5, "O")))
    assert starts[21] == (0, 0, 1)


def test_only_5v5_faceoffs_count():
    assert _starts(_plays(_faceoff(5, "O", code="1451"))) == {}


def test_skaters_come_from_the_timeline_at_the_faceoff_second():
    other = [21, 22, 24, 31, 32]
    timeline = _timeline(20)
    for row in timeline[10:]:
        row["awaySkaters"] = "|".join(map(str, other))
    starts = _starts(_plays(_faceoff(3, "N"), _faceoff(12, "N")), timeline)
    assert starts[23] == (0, 1, 0) and starts[24] == (0, 1, 0) and starts[21] == (0, 2, 0)


def test_a_faceoff_without_a_zone_or_a_second_in_the_timeline_is_skipped():
    assert _starts(_plays({**_faceoff(5, "O"), "details.zoneCode": None})) == {}
    assert _starts(_plays(_faceoff(50, "O")), _timeline(30)) == {}


def test_a_unit_counts_the_faceoffs_its_whole_unit_was_on_the_ice_for():
    plays = _plays(_event(25, "stoppage", reason="icing"), _faceoff(25, "O"), _faceoff(40, "N"))
    out = units_for_game(plays, _timeline(), 7, POS, TEAM, home_team_id=HOME_ID)
    def unit(*ids):
        row = out[(out.player1 == ids[0]) & (out.player2 == ids[1])].iloc[0]
        return (row.oz, row.nz, row.dz)
    assert unit(51, 52, 53) == (1, 1, 0)
    assert unit(21, 22, 23) == (0, 1, 0)


def test_a_faceoff_counts_only_when_the_timeline_is_also_5v5_at_its_second():
    timeline = _timeline(10)
    timeline[5] = {**timeline[5], "situationCode": "1441", "awaySkaters": "21|22|31|32",
                   "homeSkaters": "51|52|61|62"}
    assert _starts(_plays(_faceoff(5, "O")), timeline) == {}
