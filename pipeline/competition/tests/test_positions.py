"""positions_played: the position each skater played, shift by shift (v3.10.0, D197, D198)."""

from pipeline.competition.positions import faceoff_takers, position_at, positions_played

# Home: defensemen 1-7, forwards 11-22. Away: always three forwards and two defensemen.
LISTED = {**{d: "D" for d in range(1, 8)}, **{f: "F" for f in range(11, 23)},
          101: "D", 102: "D", 111: "F", 112: "F", 113: "F"}
AWAY = (101, 102, 111, 112, 113)
NORMAL = (1, 2, 11, 12, 13)


def rows(*segments):
    """Timeline rows from (seconds, home skaters[, situation[, period]]) segments, back to back."""
    out, clock = [], {}
    for seg in segments:
        seconds, home = seg[0], seg[1]
        situation = seg[2] if len(seg) > 2 else "1551"
        period = seg[3] if len(seg) > 3 else 1
        start = clock.get(period, 0)
        for s in range(start, start + seconds):
            out.append({"period": str(period), "secondsIntoPeriod": str(s), "situationCode": situation,
                        "awaySkaters": "|".join(map(str, AWAY)), "homeSkaters": "|".join(map(str, home))})
        clock[period] = start + seconds
    return out


def players(stretches):
    return {s["playerId"] for s in stretches}


def test_a_normal_game_has_no_stretches():
    assert positions_played(rows((600, NORMAL), (600, (3, 4, 14, 15, 16))), LISTED) == []


def test_a_defenseman_at_forward_is_flipped_for_his_shifts():
    # 5 sits for the first 60 seconds, then plays 150 seconds at forward with pair 1-2.
    out = positions_played(rows((60, NORMAL), (150, (1, 2, 5, 12, 13))), LISTED)
    assert out == [{"playerId": 5, "period": 1, "start": 60, "end": 209, "position": "F"}]


def test_a_forward_at_defense_is_flipped():
    out = positions_played(rows((150, (1, 11, 12, 13, 14))), LISTED)
    assert len(out) == 1 and out[0]["position"] == "D"
    # Any one of the four forwards could be the defenseman; the tie goes to one of them only.
    assert out[0]["playerId"] in {11, 12, 13, 14}


def test_a_teammate_who_looked_odd_only_beside_him_drops_out():
    # 5 is at forward all game; partners 1 and 2 have three defensemen beside them in
    # their shifts with 5, but each also plays normal shifts, so his share is highest.
    timeline = rows((150, (1, 2, 5, 12, 13)), (150, (1, 2, 11, 12, 13)), (150, (3, 4, 5, 14, 15)))
    assert players(positions_played(timeline, LISTED)) == {5}


def test_the_highest_share_goes_first_even_with_less_time():
    # 3 has two odd shifts (300 seconds) and a normal one; 5 has one odd shift (150 seconds)
    # and nothing else. 5's share is higher, so he goes first: Hedman over McDonagh, 2026-12-12.
    # 3's second odd shift then belongs to 6, the highest share left in it.
    timeline = rows((150, (3, 4, 5, 12, 13)), (20, NORMAL), (150, (3, 6, 7, 12, 13)), (20, NORMAL),
                    (200, (3, 4, 11, 12, 13)))
    assert players(positions_played(timeline, LISTED)) == {5, 6}


def test_under_two_minutes_at_the_other_position_isnt_flipped():
    assert positions_played(rows((60, NORMAL), (119, (1, 2, 5, 12, 13))), LISTED) == []
    assert players(positions_played(rows((60, NORMAL), (120, (1, 2, 5, 12, 13))), LISTED)) == {5}


def test_a_shift_flips_at_three_quarters_odd():
    # 5's one shift: odd beside 1 and 2, then normal beside 3 for the last 31 seconds.
    mixed = rows((90, (1, 2, 5, 12, 13)), (31, (3, 5, 11, 12, 13)))  # 90 of 121 = 74% odd
    assert positions_played(mixed, LISTED) == []
    mixed = rows((93, (1, 2, 5, 12, 13)), (31, (3, 5, 11, 12, 13)))  # 93 of 124 = 75% odd
    assert players(positions_played(mixed, LISTED)) == {5}


def test_a_faceoff_taken_by_a_listed_defenseman_flips_his_shift():
    # 5's shift is 60% odd, under the share, but he took the faceoff at 1:10.
    timeline = rows((60, (1, 2, 11, 12, 13)), (120, (1, 2, 5, 12, 13)), (80, (3, 5, 11, 12, 13)))
    assert positions_played(timeline, LISTED) == []
    out = positions_played(timeline, LISTED, {(1, 70): {5, 111}})
    assert players(out) == {5}


def test_a_faceoff_doesnt_flip_a_listed_forward():
    # 11 took the faceoff; he's a forward already, so it's no evidence he played defense.
    timeline = rows((120, (1, 2, 11, 12, 13)), (80, (1, 11, 12, 13, 14)))
    assert 11 not in players(positions_played(timeline, LISTED, {(1, 10): {11}}))


def test_a_shift_with_no_5v5_second_keeps_the_listed_position():
    # 5 plays 150 seconds at forward at 5v5, then a power-play shift where he takes a faceoff.
    timeline = rows((150, (1, 2, 5, 12, 13)), (30, NORMAL), (60, (1, 2, 5, 12, 13), "1541"))
    out = positions_played(timeline, LISTED, {(1, 190): {5}})
    assert [(s["start"], s["end"]) for s in out] == [(0, 149)]


def test_a_shift_ends_at_a_gap_and_at_a_period_end():
    # The same lineup across the end of period 1 and the start of period 2 is two shifts.
    odd = (1, 2, 5, 12, 13)
    timeline = rows((60, NORMAL, "1551", 1), (100, odd, "1551", 1), (100, odd, "1551", 2),
                    (60, NORMAL, "1551", 2))
    out = positions_played(timeline, LISTED)
    assert [(s["period"], s["start"], s["end"]) for s in out] == [(1, 60, 159), (2, 0, 99)]


def test_position_at_reads_the_stretches():
    pos = position_at([{"playerId": 5, "period": 1, "start": 60, "end": 209, "position": "F"}], LISTED)
    assert (pos(5, 1, 59), pos(5, 1, 60), pos(5, 1, 209), pos(5, 2, 100), pos(11, 1, 100)) == (
        "D", "F", "F", "D", "F")


def test_faceoff_takers_from_plays():
    plays = {"plays": [
        {"typeDescKey": "faceoff", "timeInPeriod": "01:05", "periodDescriptor": {"number": 2},
         "details": {"winningPlayerId": 11, "losingPlayerId": 111}},
        {"typeDescKey": "hit", "timeInPeriod": "01:06", "periodDescriptor": {"number": 2},
         "details": {"hittingPlayerId": 5}},
    ]}
    assert faceoff_takers(plays) == {(2, 65): {11, 111}}


def test_row_positions_apply_each_stretch():
    from pipeline.competition.positions import row_positions
    timeline = rows((3, (1, 2, 5, 12, 13)))
    by_row = row_positions(timeline, LISTED, [{"playerId": 5, "period": 1, "start": 1, "end": 1, "position": "F"}])
    assert [r[5] for r in by_row] == ["D", "F", "D"]
    assert by_row[0] is LISTED


def test_the_game_position_is_the_one_with_most_5v5_seconds():
    from pipeline.competition.positions import game_positions, row_positions, seconds_by_position
    stretch = [{"playerId": 5, "period": 1, "start": 0, "end": 60, "position": "F"}]
    timeline = rows((61, (1, 2, 5, 12, 13)), (60, (5, 2, 11, 12, 13)), (30, (5, 2, 11, 12, 13), "1541"))
    seconds = seconds_by_position(timeline, row_positions(timeline, LISTED, stretch))
    assert seconds[5] == {"F": 61, "D": 60}  # the 1541 seconds don't count
    assert game_positions(LISTED, seconds)[5] == "F"
    # A tie keeps the listed position.
    assert game_positions(LISTED, {5: {"F": 60, "D": 60}})[5] == "D"
