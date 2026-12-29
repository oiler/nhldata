# v3.11.0: Inner Fenwick on the site

**Created:** 2026-12-29 08:00

**Last modified:** 2026-12-29 08:20

The roadmap milestone "Inner Fenwick on the site" (D207). Each skater's on-ice inner Fenwick at 5v5: the unblocked attempts from between the faceoff dots, at or below the top of the circles, for and against while he's on the ice, and his team's share of them. Labeled experimental until the April 2027 confirmation (`research/inner_fenwick/docs/2026-12-28-inner-fenwick-confirmation.md`).

Rulings: D207 (the stat and its definition), D128 (new data reaches the site without a deploy), D76 (mininet is the only writer of season data). Open: D208 in the Decision Queue, the stats' names.

**Status:** design, waiting for oiler's sign-off. No code yet.

## What the release changes

| Path | What it is |
|---|---|
| `pipeline/build_dbs/build_league_db.py` | `corsi_for_game` also counts on-ice inner Fenwick for and against; `onice_5v5` gains `iff` and `ifa`. |
| `pipeline/build_dbs/tests/` | Tests for the inner rule and the on-ice counts. |
| `browser/metrics.py` | `inner_fenwick_per60`, beside `corsi_per60`: iFf/60, iFa/60, and iF% over a set of games. |
| `browser/pages/team.py` | iFf/60, iFa/60, and iF% in both skater tables. |
| `browser/pages/player.py` | iFf/60, iFa/60, and iF% in the season summary; iFf, iFa, and iF% in the game log. |
| `browser/pages/skaters.py` | iF%. |
| `browser/glossary.py`, `GLOSSARY.md`, `docs/data-limitations.md` | The definitions, the experimental label, and the location caveats. |

## Design

### The stats (oiler, 2026-12-29)

- **iFf:** unblocked 5v5 attempts by the skater's team while he's on the ice, from the offensive zone with `|x| >= 54` and `|y| <= 22`: between the faceoff dots, at or below the top of the circles. Goals count.
- **iFa:** the same, by the other team while he's on the ice.
- **iF%:** iFf / (iFf + iFa). Blank when both are 0.
- **iFf/60 and iFa/60:** the counts per 60 minutes of the skater's 5v5 time on ice, over the games selected. The denominator is the one CF/60 uses, `corsi_per60` in `browser/metrics.py`: his `toi_seconds`, over only the games that have on-ice rows.
- **Rates over a range of games, totals in a single game** (oiler, 2026-12-29): the team page's tables and the player page's season summary cover many games, so they show iFf/60, iFa/60, and iF%; the player page's game log shows each game's iFf, iFa, and iF%. A single game's rate swings with a few minutes of ice time, and its count is what happened.
- Only `1551`, as every 5v5 stat. Blocked shots are left out, because the play-by-play records where they were blocked.

### The names (D208)

- The site already uses a leading "i" for a skater's own numbers: iSA/60 counts the attempts he took, and iTOI% is his own share of ice time. Other sites use iFF for a player's own Fenwick. "iFf" would read as the attempts he took, not the ones taken while he was on the ice.
- D208 asks whether to keep oiler's names or use ones without the conflict. This design uses iFf, iFa, and iF% until it's answered; the names are one constant each in the code.

### What it's built from

- `corsi_for_game` in `pipeline/build_dbs/build_league_db.py` already finds, for each 5v5 attempt, the skaters on the ice at its second from the timeline. It gains the inner test, from the flattened plays' `details.xCoord`, `details.yCoord`, and `details.zoneCode`, and two more counts per skater and game. `onice_5v5` gains `iff` and `ifa` beside `cf` and `ca`.
- The rule is one pure function, `is_inner(kind, zone, x, y)`, shared with nothing else in the pipeline; the research copy stays where it is so the confirmation run is unchanged.
- Each page leaves the columns out for a `league.db` without them, as for deployed starts.

### The pages

- **Team page** (`/team/<abbrev>`): iFf/60, iFa/60, and iF% in the forward and defense tables, after OZ, NZ, and DZ, over the team's games in the filters.
- **Player page** (`/player/<id>`): iFf/60, iFa/60, and iF% as three tiles in the season summary, beside CF/60, CA/60, and CF%, each with a league rank among players at his season position (D199), as the CF tiles are ranked; and iFf, iFa, and iF% as three game-log columns.
- **Skaters leaderboard** (`/skaters`): iF% only, over the filters' games.

### Experimental

- The glossary's definitions start with "Experimental:" and say the stat is being confirmed on 2026-27, and that recorded locations carry each arena's scorer bias.
- **Skater level is untested.** The study tested team shares over half-seasons. A skater's on-ice counts are smaller, so his iF% is noisier than his team's. The build measures its odd-even reliability for skaters with at least 200 minutes at 5v5 in 2025-26, beside on-ice CF%'s, and reports it here before the pages ship; it doesn't block them, since D207 put the stat on the site as experimental.

### Seasons

- 2026-27 gets the columns from the first daily build after the change lands, and they reach the site with that morning's publish (D128).
- 2023-24 through 2025-26 get them when their `league.db` is rebuilt on mininet: the build only, with no rescore, about 5 minutes a season. The commands go here once the change lands.
- The pages need one Fly deploy, with oiler's approval.

### What this release doesn't do

- Team-level inner Fenwick on the teams or team pages' team rows, or lines and pairs. Easy to add later from the same counts.
- A rink adjustment, which the study found changes nothing at team level.

### Order of work

1. `is_inner` and the on-ice counts in `corsi_for_game`, with tests, and the skater-level reliability measured on the mirror.
2. The build: `onice_5v5`'s new columns, timed on a scratch copy of 2026.
3. The pages and the glossary, checked locally.
4. Commit and push; the next 05:00 build adds the columns for 2026-27. oiler rebuilds 2023-24 through 2025-26 on mininet; then the deploy, with approval.

## Human test

1. On `/team/EDM`, check iFf/60, iFa/60, and iF% in both skater tables.
2. On McDavid's page, check the three tiles show per-60 rates with ranks, and the game log shows each game's iFf, iFa, and iF%; in one game, check iF% is iFf over iFf plus iFa; narrow the dates and check the tiles change.
3. On `/skaters`, check the iF% column, and that its header's definition says "Experimental."
4. Record in "Results".

## Results

## Close-out

- [ ] Every file in this folder listed under "This folder", and the human test recorded under "Results"
- [ ] The version added to `CHANGELOG.md`
- [ ] The milestone's row and log entry added to `docs/history.md`
- [ ] The milestone removed from `ROADMAP.md`, so the next milestone is first in its list
- [ ] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
