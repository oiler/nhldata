# v3.10.0: The position played, shift by shift

**Created:** 2026-12-22 10:43

**Last modified:** 2026-12-23 12:16

The second part of the Hedman position fix, and the current milestone in `ROADMAP.md`. For each skater and each of his shifts in a game, the position he played, forward or defense, found from who he was on the ice with and from the faceoffs he took. Lines and pairs, line numbers, quality of competition, deployment score, the elite models, and wPPI read that position instead of the roster's, and the game page shows when a skater played out of position. 2025-26 and 2026-27 are rescored.

Rulings: D195 (this release follows deployed starts), D194 (deployed starts), D177 (lines and pairs), D128 (new data reaches the site without a deploy), and D76 (mininet is the only writer of season data). D197 to D201 (the rule, per shift, game and season position, storage and pages, the rescore), all accepted by oiler on 2026-12-22, and D204 (D/F on the skaters leaderboard), 2026-12-23.

**Status:** shipped 2026-12-23 as Fly v48, with D204's leaderboard label as Fly v49. Signed off 2026-12-22. The pipeline change lands with oiler's rescore on mininet (D201).

## What the release changes

| Path | What it is |
|---|---|
| `pipeline/competition/positions.py` | New. `positions_played`, the rule (D197, D198); `faceoff_takers`, `row_positions`, `seconds_by_position`, `game_positions`, and `position_at`. |
| `pipeline/competition/compute_competition.py` | `run_game` writes `generated/positions/<gameId>.csv` and reads the position at each row in quality of competition, lines and pairs, and deployment score; the competition file's `position` is the game position, with `listed_position`, `fwd_seconds`, and `def_seconds`. |
| `pipeline/build_dbs/build_league_db.py` | The `positions_5v5` table; `units_5v5` and the elite quality-of-competition columns use the position at each second, from the listed positions. |
| `browser/metrics.py`, `browser/db.py` | `season_positions`, `position_note`, `position_split`, and `position_labels` (D204); `has_positions` and `with_positions`. |
| `browser/pages/game.py`, `player.py`, `skaters.py`, `team.py`, `home.py` | The "Played" column, the season position and split, and "D/F" on the leaderboard. |
| `browser/glossary.py`, `GLOSSARY.md` | "Pos," "Played," and "Position played." |
| Tests | `pipeline/competition/tests/test_positions.py`, additions to `test_compute_competition.py`, `pipeline/build_dbs/tests/test_positions_tables.py`, additions to `test_units_5v5.py`, and `browser/tests/test_position_played.py`. |
| `README.md`, `AGENTS.md`, `docs/data-limitations.md` | The position step in "How the Data Gets Built," the file map, and the seasons before 2025-26. |

## Progress

- **Step 1, the rule (2026-12-22).** `positions_played`, `faceoff_takers`, and `position_at` in `pipeline/competition/positions.py`, not called by the pipeline yet. 13 tests in `pipeline/competition/tests/test_positions.py`.
  - Each of 10 mutations, one per condition of the rule, turns its named test red: the 75% share, the 2:00 minimum, the faceoff, the faceoff only for a listed defenseman, no flip without a `1551` second, highest share first, the recount, the shift's end at a period break, and the odd lineup for each position. A first run of the mutations was invalid, because Python reused cached bytecode between two mutations of the same length; the rerun had caching off.
  - Over the mirror, from the plays JSON and the timelines, it finds the same 33 skater-games in 2025-26 and 18 in 2026-27 as the prototype, in about 45 ms a game with parsing.
- **Steps 2 and 3, the pipeline (2026-12-23).** `compute_competition.py` writes `generated/positions/<gameId>.csv` and reads the position at each row (`row_positions`) in quality of competition, lines and pairs, and deployment score, with the game position (`game_positions`) in the competition file's `position` and the new `listed_position`, `fwd_seconds`, and `def_seconds`. `build_league_db.py` loads `positions_5v5` and applies it to `units_5v5` and to the elite quality-of-competition columns, from `listed_position` (or `position` for older files).
  - Tests for each: the opponents' position at each second in `score_game`, lines and pairs, the deployment score's game position, a flipped trio in `units_5v5`, and the listed-position fallback. A mutation of each turns its test red. 616 tests pass.
  - On a scratch copy of 2026 (589 games), the competition step took 111 seconds and the `league.db` build 60.7 seconds, against 57.7 in v3.9.0. 533 of the 571 games with no flipped stretch give the same competition file as before; the other 38 differ only in height, weight, and heaviness, from player files fetched after their first scoring, which the rescore refreshes. The 18 flagged games change.
  - Game 2026020578: TBL's pairs now hold 12 DZ starts, the team's 12, against 18 before; Hedman is a forward on line 2, with Girgensons and Mikheyev. The elite lists are unchanged.
  - Until the browser deploy, the live pages read the new `position` as they read the old: the game page puts Hedman in the forwards' table, and the skaters leaderboard's "Pos" is his first game's position in the range.
- **Step 4, the pages (2026-12-23).** `season_positions`, `position_note`, and `position_split` in `browser/metrics.py`; `has_positions` and `with_positions` in `browser/db.py`, so each page reads the new columns only from a `league.db` that has them. The game page adds a "Played" column to a team's table when one of its skaters played out of position; the player page shows "Position: D, 17% of 5v5 at F" and a "Played" column in the game log; the skaters, team, and home pages use the season position, and the player page ranks a skater against players at his season position. "Pos" and "Played" in `browser/glossary.py`. Tests in `browser/tests/test_position_played.py`; 622 tests pass.
  - Checked locally under gunicorn with the production headers, against the scratch 2026 `league.db`, in headless Chrome at 1280 and 390 pixels: games 2026020578 and 2026020552, Hedman's player page, `/team/TBL`, `/skaters`, and `/`. No console errors beyond the known Bootstrap one. `/team/TBL` scrolls sideways at 390 pixels, as it does on the live site; `BACKLOG.md` has it.

## Design

### Measured, 2026-12-22

A scratch prototype ran over the laptop's mirror (2025-26: 1,312 games; 2026-27: 589 games), from the timelines, the competition files' listed positions, and the flattened plays. The scripts are in the session's scratchpad, not the repo.

- **The baseline.** With listed positions, 98.8% of team-side `1551` seconds have exactly two listed defensemen, in both seasons. The rest is mostly line changes.
- **Faceoffs taken by a listed defenseman.** 12 of 146,992 in 2025-26 (Ian Moore took 2), and 3 of 67,234 in 2026-27, all Hedman's. Decisive, but too rare to carry the method.
- **A game share alone flags teammates.** In 2025-26, 32 listed defensemen's games have 25 to 75% of their 5v5 time with two other listed defensemen beside them; 31 of those are in a game where a teammate is at 75% or more, mostly Anaheim's defensemen beside Moore. On 2026-12-12, McDonagh had more such seconds than Hedman, though a lower share, because he played more.
- **Shifts are clean.** A shift here is a skater's own unbroken stretch on the ice within a period, at any strength. Of the 678 shifts of the skaters the prototype flagged, 631 were at least 90% or at most 10% odd (odd: a listed defenseman with two other defensemen on his side, or a listed forward with one or none), 3 were in between, and 44 had no `1551` second. A skater plays one position for a shift and changes position between shifts.
- **Deployed starts agree with the seconds.** In 317 of the 318 flagged shifts that held a deployed start, the lineup at the faceoff gave the same answer as the shift's seconds. The one that didn't is Hedman's 80-second shift at 11:43 of the second on 2026-12-17: three defensemen at the faceoff, and 36 of 80 seconds odd.
- **Faceoffs taken agree too.** All 8 flagged shifts in which a listed defenseman took a faceoff were already more than half odd.

### The rule, as measured (D197, D198)

For each game, starting from the listed positions:

1. For each skater, count the `1551` seconds in which his side's lineup is odd for him under the current positions, and his share of his `1551` seconds.
2. For each shift of his, flip it to the other position when at least 75% of its `1551` seconds are odd, or, for a listed defenseman, when he took a faceoff in it.
3. A skater is a candidate when the flipped shifts hold at least 2:00 of `1551` time.
4. Take the candidate with the highest share, apply his flipped shifts, and go back to step 1, so a teammate who looked odd only because of him drops out. Stop when no candidate is left.

- A shift with no `1551` second keeps the position listed. Only `1551` seconds, and the empty-net seconds the competition step also scores, read a position, so this affects only empty-net seconds in a flipped game.
- Deployed starts are a check, not an input: the tests and the release's measurement count the deployed starts whose side doesn't have exactly two defensemen after the fix.

**What the rule finds.** 51 skater-games: 33 in 2025-26 and 18 in 2026-27. Every flipped shift but one is at least 90% odd.

| Skater | Listed | Season | Games | Notes |
|---|---|---|---|---|
| Ian Moore, ANA | D | 2025-26 | 24 | 21 mostly at forward; 3 with 2:19 to 5:08 at forward (2025-10-19, 12-01, 12-03). |
| Adrian Kempe, LAK | F | 2025-26 | 4 | 2:12 to 3:40 at defense, late in each game. |
| Emil Andrae, PHI | D | 2025-26 | 2 | |
| Arber Xhekaj, MTL; Olen Zellweger, ANA; Sam Lafferty, CHI (F to D) | | 2025-26 | 1 each | Zellweger and Moore both at forward on 2026-04-07. |
| Tyrel Bauer, WPG | D | 2026-27 | 10 | From 2026-11-01 to 12-12. |
| Victor Hedman, TBL | D | 2026-27 | 6 | 2026-12-12 to 12-20; 12-17 is 8:30 at forward and 3:54 at defense. |
| Max Crozier, TBL; Kyle Capobianco, DAL | D | 2026-27 | 1 each | Crozier at forward for most of the second and third on 2026-11-08, which is why Hedman read 23% that day. |

- **What changes in such a game.** With the listed positions, game 2026020578 has TBL starts with three listed defensemen in 3 of 12 DZ, 6 of 17 NZ, and 4 of 14 OZ. With the rule, all 43 have exactly two. Hedman's main trio on 2026-12-20 is Hedman, Girgensons, and Mikheyev, 8:36 together.
- **Each affected game goes from about 87% of `1551` side-seconds with two defensemen to about 99%**, the league's level.
- **Season splits.** Moore 2025-26: 25% of his 5v5 time at forward. Hedman 2026-27: 17%. Bauer 2026-27: 24%.

### The cutoffs tested (D197)

| Gate | 2025-26 skater-games | 2026-27 | What changes |
|---|---|---|---|
| Game share at least 50%, 2:00 odd | 26 | 17 | Misses Moore's and Kempe's partial games, and Crozier. |
| Share ordering, 2:00 flipped, shifts 75% odd | 33 | 18 | Recommended. |
| Same, shifts 50% odd | 36 | 18 | Adds Marner, Laferriere, and Celebrini, each one long shift that isn't clean. |
| Same, 1:30 flipped | 35 | 20 | Adds Bauer on 2026-10-30 (1:56), Nylander, Chatfield, Laferriere. |
| Same, 1:00 flipped | 112 | 58 | Mostly one or two shifts after a penalty or a change; noise. |

### How the position carries (D198)

- The unit is the skater's shift, as measured above. Between faceoffs, he keeps the position of the shift he's in; a new shift is decided afresh.
- Not anchored to faceoffs: about half of a flagged skater's shifts hold no deployed start, and where they do, the start agrees with the seconds.
- A shift that switches mid-way (3 of 678) gets the position of most of its seconds. Splitting a shift isn't worth the rule it needs.

### Game position and season position (D199)

- **Game position:** the position with most of a skater's 5v5 seconds in the game. Each skater keeps one competition row per game, so every per-game table stays one row per skater.
- **Per-second numbers follow the shift.** Lines and pairs, line numbers, quality of competition, and the opponents' positions in everyone's quality of competition read the position at each second.
- **Line number and deployment score** are for the game position, from the seconds at that position. A score that adds a defenseman's points (12 minus the opposing lines) to a forward's (8 minus the opposing pairs) has no meaning.
- **Season position:** the position with most of his 5v5 seconds over the games selected. Moore 2025-26, Hedman and Bauer 2026-27 stay defensemen; the player page shows the split, such as "D, 25% of 5v5 at F".
- **The elite models and wPPI** take each skater-game at its game position, so Moore's 21 forward games count as forward games. Each model's gate (10 games) applies per position.

### Storage (D200)

- **`generated/positions/<gameId>.csv`**, written by `compute_competition.py` for every game: `playerId`, `period`, `start`, `end` (seconds into the period, inclusive), `position`. Only the stretches played away from the listed position, so most files hold only the header; the file's presence says the game was checked.
- **The competition CSV and table:** `position` becomes the game position. New: `listed_position`, and `fwd_seconds` and `def_seconds`, the `1551` seconds at each.
- **`positions_5v5`**, a new `league.db` table loaded from the position files, for the game page's mark and for checks.
- **`units_5v5` and `starts_5v5`:** `build_onice_5v5_table` applies the position files to each second before `units_for_game`. Starts don't read a position.
- The faceoff takers come from the plays JSON that `run_game` already loads, so the step reads nothing new.
- The pages leave the mark out when a season's `league.db` has no `positions_5v5`, as for 2024-25 and earlier.

### The pages (D200)

- **Game page.** A skater who played away from his listed position appears in the table of his game position, with a mark and his time at each, such as "F 8:30 · D 3:54 (listed D)".
- **Player page.** The season position and the split; the game log marks out-of-position games.
- **Skaters, team, teams, and home.** The season position in place of `first` or `MAX` of the competition rows.
- **Glossary.** "Position played": the rule in a sentence, and that it reads 5v5 lineups, not what the coach called the position.

### Seasons and the rescore (D201)

- The daily run reads only new games, so existing games change only when rescored.
- The pipeline change lands in one commit, after the build time is measured on a scratch copy of 2026, and only on a day oiler can run the rescore before the next 05:00 run.
- On mininet, in `~/nhl`, with the settings from `~/.config/nhl/pipeline.env` exported, for each of 2025 and 2026 (N is the season's boxscore count):

  ```bash
  ~/.local/bin/uv run --no-sync python pipeline/competition/compute_competition.py 1 <N> <season>
  ~/.local/bin/uv run --no-sync python pipeline/build_dbs/build_league_db.py <season>
  ~/.local/bin/uv run --no-sync python pipeline/publish_data.py
  ```

  The exact commands go in the release's step list once measured. `build_league_db.py` logs elite additions and removals, which the rescore will produce.
- 2024-25 and earlier keep listed positions until their next rebuild; `docs/data-limitations.md` says so.
- The browser changes need one Fly deploy, with oiler's approval.

### What the method can't see

- A skater who moves position on a line that has two other skaters also playing out of position. None found.
- Positions within a forward line (center or wing) and side (left or right defense).
- Seconds at strengths other than 5v5. Power-play and penalty-kill units mix positions by design.
- Where three listed defensemen are on together and different ones play forward on different shifts, the rule gives every such shift to the one with the highest share. None found.

### Order of work

1. `positions_played` and its tests: one per rule, including the teammate drop-out, the faceoff, a shift with no `1551` second, and the 2:00 gate.
2. `compute_competition.py` reads the position at each second; tests that a flipped skater's line number, deployment score, and opponents' quality of competition follow it.
3. The build: position files into `units_5v5` and `positions_5v5`. Measure the whole step on a scratch copy of 2026 (`NHL_DATA_DIR`), and check the 51 skater-games and the deployed-start count.
4. The pages and the glossary, checked locally against a scratch `league.db`.
5. Commit and push, then oiler runs the rescore on mininet; then the deploy, with approval.
6. Revisit whether the glossary should say unit counts don't add up to a team's total (`ROADMAP.md`, "Found since"). Moved to `BACKLOG.md` at the close-out.

## Human test

1. On the game page for 2026020578 (TBL, 2026-12-20), check that Hedman is in TBL's forwards table, with "F 10:53 · D 0:03 (listed D)" under "Played" and line 2. In "5v5 lines and pairs," check that Hedman, Girgensons, and Mikheyev is a trio, and that TBL's pairs add up to 12 DZ starts.
2. On the game page for 2026020552 (2026-12-17), check that Hedman shows his time at both positions, "F 8:30 · D 3:54 (listed D)".
3. On Hedman's player page for 2026-27, check "Position: D, 20% of 5v5 at F" (as of 2026-12-22; it moves with each game) and the "Played" column in the game log for his games at forward.
4. Switch to 2025-26 and open Ian Moore's player page (8482178): check "Position: D, 25% of 5v5 at F" and that his games from 2026-01-13 on are marked.
5. On `/skaters`, filter the player column for Bauer: check that "Pos" is D/F (D204).
6. Record in "Results": the games checked, and anything that looked wrong.

## Results

### Rescore, publish, and deploy, 2026-12-23

- **Run by:** oiler ran the rescore and the publish on mininet; Claude deployed, with oiler's approval.
- **Result:** Deployed as Fly v48.
  - The rescore took 41 minutes on mininet for both seasons: 600 and 1,312 games, none failed. `positions_5v5` holds 224 stretches in 20 games of 2026-27 (the 18 measured, plus Hedman and Capobianco on 2026-12-22) and 406 in 32 games of 2025-26 (the 33 skater-games measured). TBL's pairs in game 2026020578 add up to 12 DZ starts.
  - One elite change each season: Cale Makar added as an elite defenseman in 2026-27, and Roman Josi removed in 2025-26. Not traced; deployment score, one of the elite gates, changes with the opponents' line numbers.
  - oiler published set `20261223T181120Z`. Claude mirrored, ran `sync-runtime-data.sh`, and ran `fly deploy --remote-only --no-cache`.
  - Live, in headless Chrome at 1280 and 390 pixels: the game pages for 2026020578 and 2026020552 show the "Played" column, with Hedman, Girgensons, and Mikheyev as a trio; Hedman's player page shows "Position: D, 20% of 5v5 at F" and marks his 7 games at forward; `/team/TBL` and `/` render. No console errors beyond the known Bootstrap one.
- **Found:** The check command given for mininet ended with `tail -4` over two files, which mininet's `tail` refuses; it ran after the rescore and changed nothing.
- **Changed:** Nothing.

### Human test, 2026-12-23

- **Run by:** oiler.
- **Result:** Passed, on Fly v48.
- **Found:** oiler asked for skaters with real time at both positions to show as "D/F" on the leaderboard.
- **Changed:** D204, deployed as Fly v49 and checked live: Hedman and Bauer show D/F. `position_labels` in `browser/metrics.py` gives "D/F" or "F/D", majority first, at 10% or more of 5v5 seconds at the other position, in the skaters leaderboard's "Pos"; the glossary's "Pos" says so. Two tests in `browser/tests/test_position_played.py`; 624 tests pass. Checked locally against the rescored 2026 `league.db`: Hedman and Bauer show D/F, Kucherov F, and a "D/F" filter lists exactly those two.

## Close-out

- [x] Every file in this folder listed under "This folder" (the folder holds only this README), and the human test recorded under "Results"
- [x] The version added to `CHANGELOG.md`
- [x] The milestone's row and log entry added to `docs/history.md`
- [x] The milestone removed from `ROADMAP.md`, so the next milestone is first in its list
- [x] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
