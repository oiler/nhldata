# v3.7.0: Lines and pairs in a game

**Created:** 2026-12-15 09:12

A new `ROADMAP.md` milestone, "Lines and pairs in a game," ahead of the corrections re-check (D176). For each game, the game page lists every 5v5 forward trio and defense pair that played together, with their time together and their shot attempts for and against. It joins two `BACKLOG.md` items from 2026-12-13: "Every 5v5 line combination and pairing in a game" and "Shot attempts for and against each line and pairing in a game."

Rulings: D176 (this milestone goes ahead of the corrections re-check), D177 (the design below, agreed in chat on 2026-12-15), D128 (new data reaches the site without a deploy), and D76 (mininet is the only writer of season data).

**Status:** shipped 2026-12-16. Built 2026-12-15 and 12-16 from the design agreed on 2026-12-15. oiler folded the phone check (human test step 4) into a later front-end overhaul (D178).

## What the release changes

- **Step 1, the unit finder.** `units_for_game` in `pipeline/build_dbs/build_league_db.py`, with `MIN_UNIT_STINT = 20` and `pipeline/build_dbs/tests/test_units_5v5.py`, one test per rule. Not called by the build.
- **Step 2, measured (2026-12-15).** Over 2025-26 (1,312 games), the finder keeps 60,990 units: 13.9 forward trios and 9.3 pairs per team-game, as measured on 2026-12-13. No unit has more attempts for or against than any of its members' `onice_5v5` counts; the 9 apparent exceptions are units with no attempts whose member has no `onice_5v5` row, since that table leaves out players with none. The first version took 33 seconds for the season on the laptop; working out each lineup's units once, since most seconds repeat the last, brought it to 14 seconds, with identical output on a sample of 132 games.
- **Step 3, in the build.** `build_onice_5v5_table` writes `units_5v5` in the same pass over each game, with positions and teams from `competition`, and an empty table with the right columns when no game has a timeline. Two tests in `test_units_5v5.py`. On a scratch copy of 2026 (535 games), the full build took 110 seconds with units and 103 without, so about 45 seconds more on mininet now and about 2 minutes at the season's end; `league.db` grew from 3.4 to 4.4 MB with 25,103 units, and passes `verify_runtime_data.py`. This changes the daily build from the next 05:00 run.
- **Step 4, the game page.** `browser/pages/game.py` adds "5v5 lines and pairs" under each team's player tables: a forward-trio and a defense-pair table, sorted by time together, with names linking to player pages. `load_units` returns None when `league.db` has no `units_5v5`, and the section is left out. Glossary entries for Together, Stretches, CF and CA, CF%, and CF/60 and CA/60 in `browser/glossary.py` (with header definitions) and a "Lines and pairs" section in `GLOSSARY.md`. Tests in `browser/tests/test_game_units.py`.
  - Checked locally against a 2026 `league.db` built with units: game 2026020427's EDM trios start with Draisaitl, McDavid, and Podkolzin, 17:24 together over 23 stretches, 16 attempts for and 10 against. Neither desktop nor 390-pixel width scrolls sideways.

## Design

### What exists today

- **Line numbers.** `pipeline/competition/compute_competition.py` (`assign_forward_lines`) counts every forward trio's 5v5 seconds in a game, assigns lines 1 to 4 greedily, and keeps only each player's line number. Defense pairs get a pair number the same way. The game page shows those numbers in its player tables.
- **On-ice attempts.** `pipeline/build_dbs/build_league_db.py` builds `onice_5v5`: for each game and player, 5v5 shot attempts for and against (`corsi_for_game`), crediting an attempt to the skaters the timeline has on the ice at its second. Attempts are goals, shots on goal, missed shots, and blocked shots (`_CORSI_TYPES`), at `1551` only.
- **Positions.** The `competition` table holds each player's position (`F`, `D`, `G`) and team for each game.
- **The site's data.** `league.db` is published after each run (v3.5.0), so a new table reaches the site with no deploy. `browser/verify_runtime_data.py` lists the tables a `league.db` must have.

### What counts as a unit

- **A forward trio:** three forwards of one team on the ice together at a `1551` second. **A defense pair:** two defensemen likewise. Positions come from `competition`.
- **Strictly 5v5:** only `1551` seconds count, for time and for attempts.
- **Four forwards or three defensemen on the ice:** every trio or pair within them gets the second, as the line numbers already do. These seconds are rare: a defenseman playing forward, or the reverse.
- **Which units are listed:** a unit that played at least one unbroken 5v5 stretch of 20 seconds together. A stretch ends when the unit breaks up or the second isn't `1551`. Measured on 2026-12-13 over 435 games: a team-game keeps a median of 13 forward units covering 90% of its 5v5 time, and 9 pairs covering 98%. A total-time cutoff would keep change-time noise that recurs, such as a trio with 41 seconds over 7 stints, none longer than 11.

### What each unit carries

- `seconds`: 5v5 seconds together in the game. `stints`: how many separate stretches. `longest_stint`: the longest, in seconds.
- `cf`, `ca`: 5v5 shot attempts for and against while every member was on the ice, found the way `corsi_for_game` finds them, so unit and player numbers agree.
- On the page: CF%, `cf / (cf + ca)`, and CF/60 and CA/60, `cf × 3600 / seconds`. The per-60 numbers are blank under 2:00 together, where a single attempt moves them too far.

### Storage

- A new `league.db` table, `units_5v5`: `gameId`, `team`, `kind` (`F` or `D`), `player1`, `player2`, `player3` (empty for pairs; IDs in ascending order), `seconds`, `stints`, `longest_stint`, `cf`, `ca`. Only listed units are stored.
- Built in `build_league_db.py` in the same pass over each game as `onice_5v5`, so each timeline is read once. The unit logic is a pure function, `units_for_game(timeline_rows, flat_df, positions, teams)`, tested on synthetic rows.
- Size: about 1,312 games × 2 teams × 22 units, about 58,000 rows a season.
- Not added to `REQUIRED_TABLES`: a `league.db` without it (the 2025 copy until it's rebuilt, or the image's baked copy) must still deploy. The game page leaves the section out when the table is missing.
- 2025-26 gets the table when its `league.db` is rebuilt by hand on mininet, after the build change lands. 2024-25 isn't offered in the browser's season bar, so it waits for its next rebuild.

### The daily build

- The build takes about 6.5 minutes on mininet against a 30-minute limit (`pipeline/orchestrator/tools/build.py`). Before the change joins the daily run, measure the added time on the laptop for a full season and scale it by mininet's 6 to 7 times. If it adds more than a few minutes, move the unit pass where it costs less before landing.

### The game page

- A section per team, "5v5 lines and pairs," after the player tables: a forward-trio table and a defense-pair table, sorted by time together.
- Columns: the players (last names, each linking to its player page), time together (`MM:SS`), stretches, CF, CA, CF%, CF/60, CA/60.
- On a phone, each table scrolls in its own box, as the page's other tables do.
- Glossary entries for CF, CA, CF%, CF/60 and CA/60, and "time together" and "stretches," in `GLOSSARY.md` and `browser/glossary.py`, with header definitions on the new tables.

### What this release doesn't do

- No season view of a team's most-used units. It's the natural next step, and `units_5v5` holds what it needs.
- No change to the line numbers or how they're assigned.
- No expected goals or goals for and against per unit.

### Order of work

Each step is one commit on `master` with the full test suite passing. mininet pulls `master` before every 05:00 run, so a commit that changes the build lands only after it's measured.

1. `units_for_game` and its tests. Not called by the build.
2. Measure it on the laptop over a full season (2025-26): time, rows, and a consistency check that a unit's CF never exceeds any member's `onice_5v5` CF in the same game.
3. `build_units_5v5_table` wired into `build_league_db.py`, sharing the `onice_5v5` pass. This changes the daily build; the next morning, confirm the run's build time and that the published `league.db` has the table.
4. The game page section and the glossary entries. oiler approves a deploy.
5. Rebuild 2025-26's `league.db` on mininet by hand, and publish. oiler runs the commands.

### Tests

- `units_for_game` on synthetic timelines, one test per rule: a trio with a 20-second stretch is listed and one with only 19 isn't; a stretch breaks when the unit breaks up and when the second isn't `1551`; four forwards credit all four trios; pairs are found the same way; IDs are stored in ascending order; an attempt counts for the unit only when every member is on the ice; `cf` and `ca` follow the shooter's side.
- The build step: a missing timeline skips the game, as `onice_5v5` does.
- The game page: the section is left out when `units_5v5` is missing, and per-60 cells are blank under 120 seconds.

## Human test

1. The morning after step 3, the daily run's log shows the build's time, and the published `league.db` for 2026 holds `units_5v5`.
2. On the live site, open an EDM game. The forward table's top row is the trio that played most; check that its time together is plausible against the players' 5v5 ice time in the player tables above it.
3. Check one unit's CF and CA against `/plays` for the same game: filter to shot attempts at 5v5 and count those with all three members on the ice.
4. On the phone, the new tables scroll in their own boxes.

## Results

### Deploy, 2026-12-15

- **Run by:** Claude, with oiler's approval.
- **Result:** Deployed as Fly release v46, built with `--no-cache`. The live game page for 2026020427 shows its four player tables with no errors, and no lines-and-pairs section yet, as designed: the published `league.db` was built before `units_5v5` existed. The section should appear after the next 05:00 run publishes a `league.db` with the table.

### Human test, 2026-12-16

- **Run by:** Claude, steps 1 to 3. Step 4, the phone, is oiler's.
- **Result:**
  - **1 (passed).** The 05:00 run built and published `units_5v5`: 25,596 units over all 546 games. File times put the `league.db` build at about 7.5 minutes (05:38:37 to 05:46:14).
  - **2 (passed).** The live page for 2026020427 shows both teams' sections with no errors. EDM's top trio is Draisaitl, McDavid, and Podkolzin, 17:24 together.
  - **3 (passed).** Counted separately from the public play files with DuckDB, that trio has 1,044 seconds together (17:24), 16 attempts for, and 10 against, the same as the page.
- **Found:** a trial rebuild of 2025-26 in a scratch folder on the laptop added `units_5v5` (60,990 units) and left every other table the same, except 7 `competition` rows that differ by 0.0001 in `pct_vs_top_fwd`, consistent with the Python 3.11 to 3.12 rounding noted in v3.3.0. It took 583 seconds, against 110 for 2026 at 535 games, so the build grows faster than the number of games. Scaled from mininet's 7.5 minutes, a full season could take about 40 minutes there, past the daily run's 30-minute limit.
- **Changed:** `build_competition_table` adds an index on `competition (gameId, playerId)`, approved by oiler. The elite steps update that table one player-game at a time, and each update scanned every row. The same 2025-26 rebuild now takes 97 seconds instead of 583, with every table identical, so a full season should take under 10 minutes on mininet. A test checks that the updates use the index.

### Step 5, the 2025-26 rebuild, 2026-12-16

- **Run by:** oiler, on mininet, with `build_league_db.py 2025` and then `publish_data.py`.
- **Result:** Passed. `units_5v5` has 60,990 units over 1,312 games, the same as the trial build, and set `20261216T144903Z` published. On the live page for 2025021311 (VAN at EDM), the top trio and pair of each team match the trial build in minutes together, stretches, CF, and CA. At 390 pixels, in headless Chrome, the page doesn't scroll sideways.
- **Step 4, the phone:** not run. oiler folded it into a later front-end overhaul on 2026-12-17 (D178).
- **Known gap:** a skater playing out of position, such as Victor Hedman at forward since 2026-12-12, is still counted at his listed position, so his units in those games are wrong. `BACKLOG.md`, "Detect a skater playing out of position in a game."

## Close-out

- [x] Every file in this folder listed under "This folder" (the folder holds only this README), and the human test recorded under "Results"
- [x] The version added to `CHANGELOG.md`
- [x] The milestone's row and log entry added to `docs/history.md`
- [x] The milestone removed from `ROADMAP.md`, so the next milestone is first in its list
- [x] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
