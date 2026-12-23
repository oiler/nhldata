"""The position each skater played, shift by shift (v3.10.0, D197, D198).

The roster lists each skater as a forward or a defenseman, but a coach can play
him at the other position, for a game or for some shifts. At 5v5 a team puts
out three forwards and two defensemen, so a lineup with three listed
defensemen, or with one, has someone out of position.

A shift is a skater's unbroken stretch on the ice within a period, at any
strength. For each game, starting from the listed positions:

1. A second is odd for a skater when his side's 1551 lineup has three or more
   defensemen counting him (he's at D) or one or none counting him (he's at F),
   by the positions as they stand.
2. A shift flips to the other position when at least SHIFT_SHARE of its 1551
   seconds are odd, or when a listed defenseman took a faceoff in it. A shift
   with no 1551 second keeps the listed position.
3. A skater is a candidate when his flipped shifts hold at least MIN_SECONDS of
   1551 time.
4. The candidate with the highest share of odd 1551 seconds is applied first,
   and every count is redone, so a teammate who looked odd only because of him
   drops out. This repeats until no candidate is left.
"""

from typing import Callable, Dict, Iterable, List, Set, Tuple

SHIFT_SHARE = 0.75
MIN_SECONDS = 120
STRETCH_COLUMNS = ["playerId", "period", "start", "end", "position"]

_OTHER = {"F": "D", "D": "F"}


def faceoff_takers(plays_data: dict) -> Dict[Tuple[int, int], Set[int]]:
    """{(period, second into period): {player IDs who took a faceoff then}} from plays JSON."""
    takers: Dict[Tuple[int, int], Set[int]] = {}
    for play in plays_data.get("plays", []):
        if play.get("typeDescKey") != "faceoff":
            continue
        details = play.get("details", {})
        minutes, seconds = play["timeInPeriod"].split(":")
        key = (int(play["periodDescriptor"]["number"]), int(minutes) * 60 + int(seconds))
        for field in ("winningPlayerId", "losingPlayerId"):
            if details.get(field) is not None:
                takers.setdefault(key, set()).add(int(details[field]))
    return takers


def _parse(rows: List[dict]):
    parsed = []
    for row in rows:
        away = tuple(int(p) for p in row["awaySkaters"].split("|")) if row.get("awaySkaters") else ()
        home = tuple(int(p) for p in row["homeSkaters"].split("|")) if row.get("homeSkaters") else ()
        parsed.append((int(row["period"]), int(row["secondsIntoPeriod"]),
                       row.get("situationCode") == "1551", away, home))
    return parsed


def _shifts(parsed) -> Dict[int, List[Tuple[int, int]]]:
    """{player: [(first row index, last row index)]}, one per unbroken stretch on the ice."""
    runs: Dict[int, List[Tuple[int, int]]] = {}
    open_: Dict[int, int] = {}
    prev = None
    for i, (period, second, _, away, home) in enumerate(parsed):
        contiguous = prev == (period, second - 1)
        prev = (period, second)
        on = set(away) | set(home)
        for p in list(open_):
            if p not in on or not contiguous:
                runs.setdefault(p, []).append((open_.pop(p), i - 1))
        for p in on:
            if p not in open_:
                open_[p] = i
    for p, start in open_.items():
        runs.setdefault(p, []).append((start, len(parsed) - 1))
    return runs


def positions_played(timeline_rows: List[dict], listed: Dict[int, str],
                     takers: Dict[Tuple[int, int], Set[int]] = None) -> List[dict]:
    """The stretches each skater played away from his listed position in one game.

    Args:
        timeline_rows: the game's timeline rows, as csv.DictReader gives them.
        listed: {playerId: "F", "D", or "G"}, from the roster; a skater missing
            from it counts as a forward, as build_lookups does.
        takers: faceoff_takers() of the game's plays.

    Returns:
        [{"playerId", "period", "start", "end", "position"}], start and end in
        seconds into the period, inclusive, ordered by player and time.
    """
    takers = takers or {}
    parsed = _parse(timeline_rows)
    runs = _shifts(parsed)
    over: Dict[Tuple[int, int], str] = {}

    def pos(p: int, i: int) -> str:
        return over.get((p, i), listed.get(p, "F"))

    def odd(p: int, side: Iterable[int], i: int) -> bool:
        mine = pos(p, i)
        defense = sum(pos(q, i) == "D" for q in side)
        return defense >= 3 if mine == "D" else defense <= 1 if mine == "F" else False

    done: Set[int] = set()
    flipped: List[Tuple[int, int, int]] = []  # (player, first row, last row)
    while True:
        best = None
        for p, shifts in runs.items():
            if p in done or listed.get(p, "F") not in _OTHER:
                continue
            seen = odd_total = moved = 0
            flips = []
            for start, end in shifts:
                n = o = 0
                for i in range(start, end + 1):
                    _, _, is_5v5, away, home = parsed[i]
                    if is_5v5:
                        n += 1
                        o += odd(p, away if p in away else home, i)
                took = listed.get(p, "F") == "D" and any(
                    p in takers.get(parsed[i][:2], ()) for i in range(start, end + 1))
                if n and (o >= SHIFT_SHARE * n or took):
                    flips.append((start, end))
                    moved += n
                seen += n
                odd_total += o
            if seen and moved >= MIN_SECONDS:
                rank = (odd_total / seen, moved, -p)
                if best is None or rank > best[0]:
                    best = (rank, p, flips)
        if best is None:
            break
        _, p, flips = best
        done.add(p)
        other = _OTHER[listed.get(p, "F")]
        for start, end in flips:
            for i in range(start, end + 1):
                over[(p, i)] = other
            flipped.append((p, start, end))

    return [{"playerId": p, "period": parsed[s][0], "start": parsed[s][1], "end": parsed[e][1],
             "position": _OTHER[listed.get(p, "F")]}
            for p, s, e in sorted(flipped, key=lambda f: (f[0], f[1]))]


def position_at(stretches: List[dict], listed: Dict[int, str]) -> Callable[[int, int, int], str]:
    """pos(playerId, period, second) -> the position he played then."""
    by_player: Dict[int, List[dict]] = {}
    for s in stretches:
        by_player.setdefault(int(s["playerId"]), []).append(s)

    def pos(pid: int, period: int, second: int) -> str:
        for s in by_player.get(pid, ()):
            if int(s["period"]) == period and int(s["start"]) <= second <= int(s["end"]):
                return s["position"]
        return listed.get(pid, "F")

    return pos


def row_positions(timeline_rows: List[dict], listed: Dict[int, str],
                  stretches: List[dict]) -> List[Dict[int, str]]:
    """The positions at each timeline row: `listed`, with each stretch applied.

    Rows outside every stretch share the `listed` dict itself, so don't change
    what this returns.
    """
    by_second: Dict[Tuple[int, int], Dict[int, str]] = {}
    for s in stretches:
        for second in range(int(s["start"]), int(s["end"]) + 1):
            by_second.setdefault((int(s["period"]), second), {})[int(s["playerId"])] = s["position"]
    out = []
    for row in timeline_rows:
        changes = by_second.get((int(row["period"]), int(row["secondsIntoPeriod"])))
        out.append({**listed, **changes} if changes else listed)
    return out


def seconds_by_position(timeline_rows: List[dict],
                        positions_by_row: List[Dict[int, str]]) -> Dict[int, Dict[str, int]]:
    """{playerId: {"F": seconds, "D": seconds}} over the 1551 rows."""
    out: Dict[int, Dict[str, int]] = {}
    for row, pos in zip(timeline_rows, positions_by_row):
        if row.get("situationCode") != "1551":
            continue
        for col in ("awaySkaters", "homeSkaters"):
            if row.get(col):
                for p in row[col].split("|"):
                    pid = int(p)
                    position = pos.get(pid, "F")
                    if position in _OTHER:
                        counts = out.setdefault(pid, {"F": 0, "D": 0})
                        counts[position] += 1
    return out


def game_positions(listed: Dict[int, str], seconds: Dict[int, Dict[str, int]]) -> Dict[int, str]:
    """Each skater's game position: the one with most of his 1551 seconds (D199).

    A tie, or no 1551 second, keeps the listed position.
    """
    out = dict(listed)
    for pid, counts in seconds.items():
        if counts["F"] != counts["D"]:
            out[pid] = "F" if counts["F"] > counts["D"] else "D"
    return out
