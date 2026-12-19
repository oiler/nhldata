"""Tests for pipeline/recheck.py, on synthetic games."""

import copy
import json
from datetime import date

import pytest

from pipeline import recheck

TODAY = date(2026, 12, 19)
GAME = "2026020500"


def event(event_id, kind="shot-on-goal", sort=1, **details):
    return {"eventId": event_id, "sortOrder": sort, "typeDescKey": kind, "details": details}


def game_files(game_id=GAME, game_date="2026-12-18"):
    shifts = {"gameId": game_id, "source": {"url": "x", "fetchedAt": "2026-12-19T05:00:00"},
              "players": [{"number": 14, "name": "A, B", "shifts": [1], "gameTotals": {"toi": "10:00"}}]}
    return {
        "plays": {"id": int(game_id), "gameDate": game_date, "gameState": "OFF",
                  "plays": [event(1, sort=1), event(2, "goal", 2, scoringPlayerId=9)]},
        "boxscores": {"id": int(game_id), "gameState": "OFF", "playerByGameStats": {
            "homeTeam": {"forwards": [{"playerId": 9, "sog": 2}]}, "awayTeam": {}}},
        "shifts_home": {**copy.deepcopy(shifts), "teamType": "home"},
        "shifts_away": {**copy.deepcopy(shifts), "teamType": "away"},
    }


def store(season, files, game_id=GAME):
    for feed, data in files.items():
        path = recheck.raw_path(season, game_id, feed)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2))


def changes(season):
    path = season / "recheck" / "changes.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


@pytest.mark.parametrize("game_date, picked", [
    ("2026-12-11", False), ("2026-12-12", True), ("2026-12-18", True),
])
def test_window_is_seven_days(tmp_path, game_date, picked):
    store(tmp_path, game_files(game_date=game_date))
    assert (GAME in recheck.recent_games(tmp_path, TODAY, 7)) == picked


def test_checksum_ignores_key_order_and_shift_fetch_time():
    assert recheck.checksum({"a": 1, "b": 2}) == recheck.checksum({"b": 2, "a": 1})
    assert recheck.checksum({"a": 1}) != recheck.checksum({"a": 2})
    first = game_files()["shifts_home"]
    later = copy.deepcopy(first)
    later["source"]["fetchedAt"] = "2026-12-20T16:00:00"
    assert recheck.checksum(first) == recheck.checksum(later)


def test_plays_summary_leaves_out_fields_that_only_follow_other_events():
    old = game_files()["plays"]
    new = copy.deepcopy(old)
    new["plays"].insert(0, event(3, "blocked-shot", 1))
    new["plays"][1]["sortOrder"] = 2
    new["plays"][1]["details"]["homeSOG"] = 5
    new["plays"][2]["sortOrder"] = 3
    new["plays"][2]["details"]["assist1PlayerId"] = 7
    summary = recheck.summarize("plays", old, new)
    assert summary["added"] == {"blocked-shot": 1}
    assert summary["removed"] == {}
    assert summary["changed_events"] == 1
    assert summary["goals_penalties"] == [
        {"eventId": 2, "type": "goal", "fields": ["details.assist1PlayerId"]}]
    assert summary["video_only"] is False


def test_plays_summary_marks_video_only_changes():
    old = game_files()["plays"]
    new = copy.deepcopy(old)
    new["plays"][1]["details"]["highlightClip"] = 123
    summary = recheck.summarize("plays", old, new)
    assert summary["video_only"] is True
    assert summary["changed_events"] == 0


def test_boxscore_and_shift_summaries_name_the_players():
    old, new = game_files(), game_files()
    new["boxscores"]["playerByGameStats"]["homeTeam"]["forwards"][0]["sog"] = 3
    new["shifts_home"]["players"][0]["gameTotals"]["toi"] = "10:22"
    assert recheck.summarize("boxscores", old["boxscores"], new["boxscores"])["players"] == {"9": ["sog"]}
    assert recheck.summarize("shifts_home", old["shifts_home"], new["shifts_home"])["players"] == ["A, B"]


def test_a_change_is_logged_once_and_the_raw_files_stay_as_they_were(tmp_path):
    old = game_files()
    store(tmp_path, old)
    before = {f: recheck.raw_path(tmp_path, GAME, f).read_bytes() for f in old}
    new = copy.deepcopy(old)
    new["plays"]["plays"][0]["details"]["shotType"] = "wrist"
    fetch = lambda game, feed: new[feed]

    first = recheck.run(tmp_path, fetch, TODAY, 7)
    second = recheck.run(tmp_path, fetch, date(2026, 12, 20), 7)

    assert (first["checked"], first["changed"], second["changed"]) == (1, 1, 0)
    [line] = changes(tmp_path)
    assert (line["game"], line["feed"], line["days_since_game"]) == (GAME, "plays", 1)
    [kept] = (tmp_path / "recheck" / "copies" / GAME).iterdir()
    assert json.loads(kept.read_text()) == new["plays"]
    assert {f: recheck.raw_path(tmp_path, GAME, f).read_bytes() for f in old} == before


def test_a_second_change_is_summarized_against_the_last_copy_seen(tmp_path):
    files = game_files()
    store(tmp_path, files)
    current = copy.deepcopy(files)
    fetch = lambda game, feed: copy.deepcopy(current[feed])
    current["plays"]["plays"].append(event(3, "hit", 3))
    recheck.run(tmp_path, fetch, TODAY, 7)
    current["plays"]["plays"].append(event(4, "giveaway", 4))
    recheck.run(tmp_path, fetch, TODAY, 7)
    assert [c["summary"]["added"] for c in changes(tmp_path)] == [{"hit": 1}, {"giveaway": 1}]


def test_a_failed_fetch_is_not_a_change_and_does_not_stop_the_other_feeds(tmp_path):
    files = game_files()
    store(tmp_path, files)

    def fetch(game, feed):
        if feed == "plays":
            raise recheck.FetchError("HTTP 500")
        return files[feed]

    result = recheck.run(tmp_path, fetch, TODAY, 7)
    assert (result["checked"], result["changed"], len(result["failures"])) == (1, 0, 1)
    assert changes(tmp_path) == []


def test_run_stops_after_three_games_with_no_answer(tmp_path):
    for n in range(500, 506):
        store(tmp_path, game_files(f"2026020{n}"), f"2026020{n}")
    asked = set()

    def fetch(game, feed):
        asked.add(game)
        raise recheck.FetchError("no network")

    result = recheck.run(tmp_path, fetch, TODAY, 7)
    assert len(asked) == 3
    assert result["checked"] == 0


@pytest.mark.parametrize("feed, damage", [
    ("plays", {"plays": []}), ("plays", {"gameState": "LIVE"}), ("boxscores", {"id": 1}),
    ("boxscores", {"playerByGameStats": {}}),
])
def test_incomplete_responses_are_rejected(feed, damage):
    data = game_files()[feed]
    recheck.check_response(GAME, feed, data)
    with pytest.raises(recheck.FetchError):
        recheck.check_response(GAME, feed, {**data, **damage})


def test_log_holds_the_summary_line_and_each_change(tmp_path):
    old = game_files()
    store(tmp_path, old)
    new = copy.deepcopy(old)
    new["shifts_home"]["players"][0]["gameTotals"]["toi"] = "10:22"
    new["shifts_away"]["players"][0]["gameTotals"]["toi"] = "10:22"
    result = recheck.run(tmp_path, lambda g, f: new[f], TODAY, 7)
    text = recheck.write_log(tmp_path, result).read_text()
    assert ("Re-check 2026-12-19: 1 games checked, 1 changed "
            "(plays 0, boxscores 0, shifts 1), 0 fetches failed.") in text
    assert GAME in text and "A, B" in text
