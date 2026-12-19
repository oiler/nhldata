#!/usr/bin/env python3
"""Find recent games the NHL corrected after the daily run fetched them (D82).

Fetches each game of the last few days again, compares it with the version seen
last, and logs what changed. It measures only: it never writes a raw or derived
file. Everything it writes is in the season folder:

    recheck/checksums.json                              the version seen last, per game and feed
    recheck/changes.jsonl                               one line per change, append-only
    recheck/copies/<game>/<feed>-<date>-<checksum>.json the changed version
    logs/recheck/<date>.md                              the run log

Usage:
    python pipeline/recheck.py             # the last 7 days
    python pipeline/recheck.py --days 2

The season is NHL_SEASON, and the data folder is NHL_DATA_DIR (pipeline/paths.py).
docs/versions/3.8.0/README.md is the design.
"""

import argparse
import hashlib
import json
import os
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

from pipeline import nhlgame
from pipeline.paths import season_dir

WINDOW_DAYS = 7  # D181
FEEDS = ("plays", "boxscores", "shifts_home", "shifts_away")  # D183
MAX_SILENT_GAMES = 3  # stop after this many games in a row where every fetch failed

# Fields that move only because another event was added, removed, or corrected.
CASCADE_FIELDS = {
    "sortOrder", "details.awaySOG", "details.homeSOG", "details.scoringPlayerTotal",
    "details.assist1PlayerTotal", "details.assist2PlayerTotal",
}
VIDEO_FIELDS = {
    "pptReplayUrl", "details.highlightClip", "details.highlightClipFr",
    "details.highlightClipSharingUrl", "details.highlightClipSharingUrlFr",
    "details.discreteClip", "details.discreteClipFr",
}


class FetchError(Exception):
    """A feed that couldn't be fetched, or whose response isn't a finished game."""


# --- Files -----------------------------------------------------------------

def raw_path(season: Path, game_id: str, feed: str) -> Path:
    if feed.startswith("shifts_"):
        return season / "shifts" / f"{game_id}_{feed.removeprefix('shifts_')}.json"
    return season / feed / f"{game_id}.json"


def _write(path: Path, text: str) -> None:
    """Write beside the target and rename, so the mirror never copies half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def recent_games(season: Path, today: date, days: int) -> dict[str, str]:
    """Stored games played in the last `days` days, as {game ID: game date}."""
    first = (today - timedelta(days=days)).isoformat()
    games = {}
    for path in sorted((season / "plays").glob("*.json")):
        try:
            played = json.loads(path.read_text())["gameDate"]
        except (json.JSONDecodeError, KeyError) as e:
            print(f"skipping {path.name}: {e!r}", file=sys.stderr)
            continue
        if first <= played <= today.isoformat():
            games[path.stem] = played
    return games


# --- Comparing -------------------------------------------------------------

def checksum(data: dict) -> str:
    """SHA-256 of the content (D182). `source` holds a shift file's fetch time."""
    content = {k: v for k, v in data.items() if k != "source"}
    text = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def _flatten(value: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in value.items():
        if isinstance(v, dict):
            out.update(_flatten(v, f"{prefix}{k}."))
        else:
            out[prefix + k] = v
    return out


def _changed_keys(old: dict, new: dict) -> set[str]:
    return {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)}


def _summarize_plays(old: dict, new: dict) -> dict:
    before = {e["eventId"]: _flatten(e) for e in old["plays"]}
    after = {e["eventId"]: _flatten(e) for e in new["plays"]}
    added = after.keys() - before.keys()
    removed = before.keys() - after.keys()
    key_events = [
        {"eventId": i, "type": events[i]["typeDescKey"], "fields": [what]}
        for ids, events, what in ((added, after, "added"), (removed, before, "removed"))
        for i in sorted(ids) if events[i]["typeDescKey"] in ("goal", "penalty")
    ]
    fields: Counter = Counter()
    changed_events = 0
    video = False
    for i in sorted(before.keys() & after.keys()):
        keys = _changed_keys(before[i], after[i])
        video = video or bool(keys & VIDEO_FIELDS)
        keys -= CASCADE_FIELDS | VIDEO_FIELDS
        if not keys:
            continue
        changed_events += 1
        fields.update(keys)
        kinds = {before[i]["typeDescKey"], after[i]["typeDescKey"]}
        if kinds & {"goal", "penalty"}:
            key_events.append({"eventId": i, "type": after[i]["typeDescKey"], "fields": sorted(keys)})
    other = sorted(_changed_keys(old, new) - {"plays"})
    return {
        "added": dict(Counter(after[i]["typeDescKey"] for i in added)),
        "removed": dict(Counter(before[i]["typeDescKey"] for i in removed)),
        "changed_events": changed_events,
        "fields": dict(fields.most_common()),
        "goals_penalties": key_events,
        "other": other,
        "video_only": video and not (added or removed or changed_events or other),
    }


def _boxscore_players(data: dict) -> dict[str, dict]:
    return {
        str(player["playerId"]): player
        for team in data["playerByGameStats"].values()
        for group in team.values()
        for player in group
    }


def _summarize_boxscore(old: dict, new: dict) -> dict:
    before, after = _boxscore_players(old), _boxscore_players(new)
    players = {}
    for i in sorted(before.keys() | after.keys()):
        keys = _changed_keys(before.get(i, {}), after.get(i, {}))
        if keys:
            players[i] = sorted(keys)
    return {"players": players, "other": sorted(_changed_keys(old, new) - {"playerByGameStats"})}


def _summarize_shifts(old: dict, new: dict) -> dict:
    before = {p["number"]: p for p in old["players"]}
    after = {p["number"]: p for p in new["players"]}
    changed = sorted(_changed_keys(before, after))
    return {"players": [(after.get(n) or before[n])["name"] for n in changed]}


def summarize(feed: str, old: dict, new: dict) -> dict:
    """What kind of change it was, for the log."""
    if feed == "plays":
        return _summarize_plays(old, new)
    if feed == "boxscores":
        return _summarize_boxscore(old, new)
    return _summarize_shifts(old, new)


# --- Fetching --------------------------------------------------------------

def check_response(game_id: str, feed: str, data: dict) -> None:
    """Reject an incomplete response, which would otherwise be logged as a change."""
    if str(data.get("id")) != game_id:
        raise FetchError(f"response is for game {data.get('id')}")
    if data.get("gameState") not in ("OFF", "FINAL"):
        raise FetchError(f"game state is {data.get('gameState')}")
    if not data.get("plays" if feed == "plays" else "playerByGameStats"):
        raise FetchError("response has no events or player stats")


def fetch_feed(game_id: str, feed: str) -> dict:
    """One request and no retry: the next day's run asks again."""
    shifts = feed.startswith("shifts_")
    side = feed.removeprefix("shifts_")
    url = (nhlgame.construct_shifts_url(game_id, side) if shifts
           else nhlgame.ENDPOINTS[feed].format(game_id=game_id))
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        if shifts:
            data = nhlgame.parse_shifts_html(response.text, game_id, side, url)
            if data is None:
                raise FetchError("shift report has no players")
        else:
            data = response.json()
            check_response(game_id, feed, data)
        return data
    except requests.exceptions.RequestException as e:
        raise FetchError(str(e)) from e
    finally:
        time.sleep(nhlgame.SHIFT_RATE_LIMIT_SECONDS if shifts else nhlgame.RATE_LIMIT_SECONDS)


# --- The run ---------------------------------------------------------------

def _version(season: Path, game_id: str, feed: str, sha: str) -> dict | None:
    """The stored content with this checksum: a kept copy, or the raw file."""
    copies = (season / "recheck" / "copies" / game_id).glob(f"{feed}-*-{sha[:12]}.json")
    for path in [*copies, raw_path(season, game_id, feed)]:
        data = json.loads(path.read_text())
        if checksum(data) == sha:
            return data
    return None


def _check_feed(season: Path, seen: dict, game_id: str, played: str, feed: str,
                fetch, today: date) -> dict | None:
    """Compare one feed with the version seen last. Returns the change, if any."""
    raw = raw_path(season, game_id, feed)
    if feed not in seen:
        try:
            sha = checksum(json.loads(raw.read_text()))
        except (FileNotFoundError, json.JSONDecodeError) as e:
            raise FetchError(f"no usable stored file to compare with: {e}") from e
        stored = datetime.fromtimestamp(raw.stat().st_mtime).isoformat(timespec="seconds")
        seen[feed] = {"sha256": sha, "first_stored": stored, "last_checked": stored, "changed_on": []}
    entry = seen[feed]

    new = fetch(game_id, feed)
    sha = checksum(new)
    previous_check = entry["last_checked"]
    entry["last_checked"] = datetime.now().isoformat(timespec="seconds")
    if sha == entry["sha256"]:
        return None

    old = _version(season, game_id, feed, entry["sha256"])
    change = {
        "run": today.isoformat(), "game": game_id, "game_date": played, "feed": feed,
        "days_since_game": (today - date.fromisoformat(played)).days,
        "previous_check": previous_check, "old": entry["sha256"], "new": sha,
        # None when the daily run or a person fetched the game again in between.
        "summary": summarize(feed, old, new) if old else None,
    }
    copy = season / "recheck" / "copies" / game_id / f"{feed}-{today.isoformat()}-{sha[:12]}.json"
    _write(copy, json.dumps(new, separators=(",", ":")))
    with open(season / "recheck" / "changes.jsonl", "a") as f:
        f.write(json.dumps(change) + "\n")
    entry["sha256"] = sha
    entry["changed_on"].append(today.isoformat())
    return change


def run(season: Path, fetch, today: date, days: int) -> dict:
    """Re-check every recent game. `fetch(game_id, feed)` returns the parsed feed."""
    checksums_path = season / "recheck" / "checksums.json"
    checksums = json.loads(checksums_path.read_text()) if checksums_path.exists() else {}
    games = recent_games(season, today, days)
    changes, failures = [], []
    checked = silent = 0
    stopped = False

    for game_id, played in games.items():
        seen = checksums.setdefault(game_id, {})
        failed = 0
        for feed in FEEDS:
            try:
                change = _check_feed(season, seen, game_id, played, feed, fetch, today)
            except FetchError as e:
                failures.append(f"{game_id} {feed}: {e}")
                failed += 1
                continue
            if change:
                changes.append(change)
        # Saved after each game, so a run that's cut short keeps what it saw.
        _write(checksums_path, json.dumps(checksums, indent=1))

        if failed < len(FEEDS):
            checked += 1
            silent = 0
        else:
            silent += 1
            if silent == MAX_SILENT_GAMES:
                stopped = True
                break

    return {
        "date": today.isoformat(), "games": len(games), "checked": checked,
        "changed": len({c["game"] for c in changes}), "changes": changes, "failures": failures,
        "stopped": stopped,
    }


def summary_line(result: dict) -> str:
    """The line pipeline/mirror-data.sh prints: it looks for "Re-check "."""
    by_feed = {
        name: len({c["game"] for c in result["changes"] if c["feed"].startswith(name)})
        for name in ("plays", "boxscores", "shifts")
    }
    feeds = ", ".join(f"{name} {n}" for name, n in by_feed.items())
    return (f"Re-check {result['date']}: {result['checked']} games checked, "
            f"{result['changed']} changed ({feeds}), {len(result['failures'])} fetches failed.")


def write_log(season: Path, result: dict) -> Path:
    lines = [summary_line(result), ""]
    for c in result["changes"]:
        lines.append(f"- {c['game']} ({c['game_date']}, day {c['days_since_game']}) "
                     f"{c['feed']}: {json.dumps(c['summary'])}")
    lines += [f"- FAILED {f}" for f in result["failures"]]
    if result["stopped"]:
        lines.append(f"- STOPPED after {MAX_SILENT_GAMES} games in a row with no answer")
    path = season / "logs" / "recheck" / f"{result['date']}.md"
    # A second run on the same day adds to the log instead of replacing it.
    earlier = path.read_text() + "\n" if path.exists() else ""
    _write(path, earlier + "\n".join(lines) + "\n")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Find recent games the NHL corrected.")
    parser.add_argument("--days", type=int, default=WINDOW_DAYS, help="how many days back to look")
    args = parser.parse_args(argv)
    season = season_dir(nhlgame.SEASON)
    result = run(season, fetch_feed, date.today(), args.days)
    path = write_log(season, result)
    print(f"{summary_line(result)}\nLog: {path}")
    # Nothing checked although games were due: mark the service failed.
    return 1 if result["games"] and not result["checked"] else 0


if __name__ == "__main__":
    sys.exit(main())
