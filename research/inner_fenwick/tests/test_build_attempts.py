from research.inner_fenwick.build_attempts import attempts_from_plays, is_inner


def _play(kind, owner, x, zone="O", situation="1551"):
    return {"typeDescKey": kind, "situationCode": situation,
            "details": {"eventOwnerTeamId": owner, "xCoord": x, "yCoord": 0, "zoneCode": zone}}


def _game(plays, game_type=2):
    return {"id": 7, "gameDate": "2025-10-07", "gameType": game_type,
            "homeTeam": {"id": 1, "abbrev": "EDM"}, "awayTeam": {"id": 2, "abbrev": "CGY"}, "plays": plays}


def test_inner_is_at_or_below_the_top_of_the_circles_in_the_offensive_zone():
    assert is_inner("shot-on-goal", "O", 54) and is_inner("missed-shot", "O", -70)
    assert not is_inner("shot-on-goal", "O", 53)
    assert is_inner("goal", "O", 95)  # behind the goal line counts


def test_blocked_shots_and_other_zones_are_never_inner():
    assert not is_inner("blocked-shot", "D", 80)
    assert not is_inner("shot-on-goal", "N", 10)
    assert not is_inner("shot-on-goal", "O", None)


def test_a_blocked_shot_is_credited_to_the_shooting_team():
    rows = attempts_from_plays(_game([_play("blocked-shot", 1, 70, zone="D")]), "2025")
    assert (rows[0]["team"], rows[0]["opponent"], rows[0]["blocked"]) == ("CGY", "EDM", True)


def test_only_5v5_attempts_in_regular_season_games():
    plays = [_play("shot-on-goal", 1, 60), _play("shot-on-goal", 1, 60, situation="1451"),
             _play("hit", 1, 60), _play("goal", 2, -80)]
    rows = attempts_from_plays(_game(plays), "2025")
    assert [(r["type"], r["team"]) for r in rows] == [("shot-on-goal", "EDM"), ("goal", "CGY")]
    assert attempts_from_plays(_game(plays, game_type=3), "2025") == []
