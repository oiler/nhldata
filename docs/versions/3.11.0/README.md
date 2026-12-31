# v3.11.0: Inner Fenwick on the site

**Created:** 2026-12-29 08:00

**Last modified:** 2026-12-29 08:20

The roadmap milestone "Inner Fenwick on the site" (D207). Each skater's on-ice inner Fenwick at 5v5: the unblocked attempts from between the faceoff dots, at or below the top of the circles, for and against while he's on the ice, and his team's share of them. Labeled experimental until the April 2027 confirmation (`research/inner_fenwick/docs/2026-12-28-inner-fenwick-confirmation.md`).

Rulings: D207 (the stat and its definition), D128 (new data reaches the site without a deploy), D76 (mininet is the only writer of season data). D208 (the names, InF, InA, and InF%).

**Status:** shipped 2026-12-29 as Fly v56. Signed off 2026-12-29.

## What the release changes

| Path | What it is |
|---|---|
| `pipeline/build_dbs/build_league_db.py` | `corsi_for_game` also counts on-ice inner Fenwick for and against; `onice_5v5` gains `iff` and `ifa`. |
| `pipeline/build_dbs/tests/` | Tests for the inner rule and the on-ice counts. |
| `browser/metrics.py` | `inner_fenwick_per60`, beside `corsi_per60`: InF/60, InA/60, and InF% over a set of games. |
| `browser/pages/team.py` | InF/60, InA/60, and InF% in both skater tables. |
| `browser/pages/player.py` | InF/60, InA/60, and InF% in the season summary; InF, InA, and InF% in the game log. |
| `browser/pages/skaters.py` | InF%. |
| `browser/glossary.py`, `GLOSSARY.md`, `docs/data-limitations.md` | The definitions, the experimental label, and the location caveats. |

## Progress

- **Built (2026-12-29).** `is_inner` and two more counts in `corsi_for_game` (`pipeline/build_dbs/build_league_db.py`), so `onice_5v5` gains `inf` and `ina`; `inner_fenwick_per60` in `browser/metrics.py`; `has_inner_fenwick` in `browser/db.py`; the columns and tiles on the three pages; three glossary entries and a `GLOSSARY.md` section. Tests in `pipeline/build_dbs/tests/test_rate_metrics.py` and `browser/tests/test_inner_fenwick.py`; 651 pass.
  - **Build time,** a scratch copy of 2026 (618 games): 63 seconds for the full build, about 2 more than before. On-ice inner attempts are 36% of on-ice Corsi events.
  - **Skater-level reliability,** 2025-26, the 719 skaters with at least 200 minutes at 5v5, odd games against even: InF% 0.432 (forwards 0.406, defensemen 0.487) against on-ice CF% 0.651. A median skater-season holds 285 inner attempts on ice against 810 Corsi events. As the design expected, a skater's InF% is noisier than his CF%; the glossary says so.
  - **Checked locally** under gunicorn with the production headers, against scratch 2025 and 2026 `league.db` files, at 1280 and 390 pixels: McDavid's InF/60 20.7, InA/60 16.2, and InF% 56.1% agree on the team page, the player page's tiles (ranked 116, 83, and 69 of 491), and a sum over `onice_5v5`; the game log shows each game's counts; the leaderboard shows InF%. No console errors beyond the known Bootstrap one, and no sideways scrolling.
  - **Found:** `browser/tests/test_team_starts.py`, from v3.10.4, failed when run alone, because it imported the team page before the app; it passed only after other tests had loaded the app. It imports the app first now, as the other page tests do.

## Design

### The stats (oiler, 2026-12-29)

- **InF:** unblocked 5v5 attempts by the skater's team while he's on the ice, from the offensive zone with `|x| >= 54` and `|y| <= 22`: between the faceoff dots, at or below the top of the circles. Goals count.
- **InA:** the same, by the other team while he's on the ice.
- **InF%:** InF / (InF + InA). Blank when both are 0.
- **InF/60 and InA/60:** the counts per 60 minutes of the skater's 5v5 time on ice, over the games selected. The denominator is the one CF/60 uses, `corsi_per60` in `browser/metrics.py`: his `toi_seconds`, over only the games that have on-ice rows.
- **Rates over a range of games, totals in a single game** (oiler, 2026-12-29): the team page's tables and the player page's season summary cover many games, so they show InF/60, InA/60, and InF%; the player page's game log shows each game's InF, InA, and InF%. A single game's rate swings with a few minutes of ice time, and its count is what happened.
- Only `1551`, as every 5v5 stat. Blocked shots are left out, because the play-by-play records where they were blocked.

### The names (D208)

- InF, InA, and InF%, with InF/60 and InA/60 for the rates. A leading "i" on the site means a skater's own numbers (iSA/60, iTOI%), and other sites use iFF for a player's own Fenwick, so oiler's first names, iFf, iFa, and iF%, would have read as the attempts he took.

### What it's built from

- `corsi_for_game` in `pipeline/build_dbs/build_league_db.py` already finds, for each 5v5 attempt, the skaters on the ice at its second from the timeline. It gains the inner test, from the flattened plays' `details.xCoord`, `details.yCoord`, and `details.zoneCode`, and two more counts per skater and game. `onice_5v5` gains `iff` and `ifa` beside `cf` and `ca`.
- The rule is one pure function, `is_inner(kind, zone, x, y)`, shared with nothing else in the pipeline; the research copy stays where it is so the confirmation run is unchanged.
- Each page leaves the columns out for a `league.db` without them, as for deployed starts.

### The pages

- **Team page** (`/team/<abbrev>`): InF/60, InA/60, and InF% in the forward and defense tables, after OZ, NZ, and DZ, over the team's games in the filters.
- **Player page** (`/player/<id>`): InF/60, InA/60, and InF% as three tiles in the season summary, beside CF/60, CA/60, and CF%, each with a league rank among players at his season position (D199), as the CF tiles are ranked; and InF, InA, and InF% as three game-log columns.
- **Skaters leaderboard** (`/skaters`): InF% only, over the filters' games.

### Experimental

- The glossary's definitions start with "Experimental:" and say the stat is being confirmed on 2026-27, and that recorded locations carry each arena's scorer bias.
- **Skater level is untested.** The study tested team shares over half-seasons. A skater's on-ice counts are smaller, so his InF% is noisier than his team's. The build measures its odd-even reliability for skaters with at least 200 minutes at 5v5 in 2025-26, beside on-ice CF%'s, and reports it here before the pages ship; it doesn't block them, since D207 put the stat on the site as experimental.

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

1. On `/team/EDM`, check InF/60, InA/60, and InF% in both skater tables.
2. On McDavid's page, check the three tiles show per-60 rates with ranks, and the game log shows each game's InF, InA, and InF%; in one game, check InF% is InF over InF plus InA; narrow the dates and check the tiles change.
3. On `/skaters`, check the InF% column, and that its header's definition says "Experimental."
4. Record in "Results".

## Results

### Rebuild and deploy, 2026-12-29

- **Run by:** oiler rebuilt the four seasons' `league.db` on mininet and published; Claude deployed, with oiler's approval.
- **Result:** Deployed as Fly v56.
  - The builds: `onice_5v5` holds 46,950 rows in 2023-24, 47,218 in 2024-25, 47,218 in 2025-26, and 22,494 in 2026-27 (625 games). The equal counts for 2024-25 and 2025-26 are a coincidence: their Corsi totals (607,337 and 584,534) and inner totals (201,847 and 207,249) differ. Published as set `20261229T141802Z`.
  - Claude mirrored, ran `sync-runtime-data.sh` (all four seasons passed), and ran `fly deploy --remote-only --no-cache`.
  - Live, in headless Chrome at 1280 and 390 pixels: McDavid's InF/60 20.6, InA/60 16.2, and InF% 56.0% on the team page and in his player tiles (ranked 121, 80, and 69 of 492) match a sum over the baked `onice_5v5`; his game log shows each game's counts; the leaderboard shows InF%. No console errors beyond the known Bootstrap one, and no sideways scrolling.
- **Found:** Nothing.
- **Changed:** Nothing.

### Human test, 2026-12-31

- **Run by:** oiler.
- **Result:** Passed, on Fly v56.
- **Found:** oiler asked whether the player page's ranks have a games-played minimum. They do, 5 games in the range, so players with a few games can rank ahead: of the 24 forwards ahead of McDavid in CF% (41 GP), 5 have fewer than 10 games. Proposed as v3.11.1.
- **Changed:** Nothing.

## Close-out

- [x] Every file in this folder listed under "This folder" (the folder holds only this README), and the human test recorded under "Results"
- [x] The version added to `CHANGELOG.md`
- [x] The milestone's row and log entry added to `docs/history.md`
- [x] The milestone removed from `ROADMAP.md`, so the next milestone is first in its list
- [x] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
