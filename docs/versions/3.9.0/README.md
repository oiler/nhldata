# v3.9.0: Deployed starts

**Created:** 2026-12-21 15:07

**Last modified:** 2026-12-22 09:17

The first part of the Hedman position fix. For each skater and game, the 5v5 faceoffs he was on the ice for, by zone: offensive (OZ), neutral (NZ), and defensive (DZ). The team that iced the puck doesn't count the faceoff that follows, because it couldn't change its players. The stat is named "deployed starts" so it isn't read as the zone starts other sites publish, which count every faceoff. The next release uses it to find the position each skater played, shift by shift.

Rulings: D194 (the definition, agreed in chat on 2026-12-21), D195 (this release and the position fix go ahead of the corrections rebuild), D128 (new data reaches the site without a deploy), and D76 (mininet is the only writer of season data).

**Status:** shipped 2026-12-22 as Fly v47. Signed off and built 2026-12-21.

## What the release changes

| Path | What it is |
|---|---|
| `pipeline/build_dbs/build_league_db.py` | `deployed_starts_for_game`, a pure function; the `starts_5v5` table; `oz`, `nz`, and `dz` columns on `units_5v5`. |
| `pipeline/build_dbs/tests/test_deployed_starts.py` | One test per rule, on synthetic plays and timelines. |
| `browser/pages/game.py` | OZ, NZ, and DZ in each team's player tables and in "5v5 lines and pairs." |
| `browser/pages/player.py` | Season totals of deployed starts. |
| `browser/pages/skaters.py` | OZ, NZ, and DZ columns, summed over the leaderboard's date range. |
| `browser/glossary.py`, `GLOSSARY.md` | "Deployed starts," with the icing rule. |

## Progress

- **Step 1, the rule (2026-12-21).** `deployed_faceoffs` and `deployed_starts_for_game` in `pipeline/build_dbs/build_league_db.py`, and `units_for_game` counts each unit's starts when given `home_team_id`. Ten tests in `pipeline/build_dbs/tests/test_deployed_starts.py`; a mutation of each rule turns its test red. Not called by the build yet.
- **Step 2, in the build (2026-12-21).** `build_onice_5v5_table` writes `starts_5v5` and the units' `oz`, `nz`, and `dz` in its one pass over each game, with each game's home team from the flattened boxscores. This changes the daily build from the next 05:00 run.
  - A faceoff counts only when the timeline is also `1551` at its second. Game 2026020348 had a faceoff the play-by-play marks `1551` at 18:58 of the third, where the timeline, built from the shifts and penalties, has 4 on 4. Lines and pairs already use only the timeline's `1551` seconds. Over 2026-27, 11 faceoffs are left out this way.
  - On a scratch copy of 2026 (566 games), the full build took 57.7 seconds against 52.6 without deployed starts, about 10% more, so about 35 seconds more on mininet. `league.db` grew from 5.1 to 5.5 MB, with 20,364 skater-game rows.
  - Checked against a count written separately from the play-by-play and the timelines: every team-game's OZ, NZ, and DZ match it, and each team's starts are a multiple of five skaters. 45,349 team-side starts counted and 4,437 left out after an icing.
- **Step 3, the pages (2026-12-21).** `browser/pages/game.py` (`load_starts`, `add_starts`, and OZ, NZ, and DZ in the skater and unit tables), `browser/pages/player.py` (summary cells and game log columns), and `browser/pages/skaters.py` (columns summed over the filters' games), with `has_table` in `browser/db.py` and `deployed_starts_totals` in `browser/metrics.py`. Each page leaves the columns out for a `league.db` without the table. The glossary entry "OZ, NZ, DZ" in `browser/glossary.py`, as each column's header definition, and a section in `GLOSSARY.md`. Tests in `browser/tests/test_game_units.py` and `browser/tests/test_deployed_starts_totals.py`.
  - Checked locally under gunicorn with the production headers, against the scratch `league.db`, in headless Chrome at 1280 and 390 pixels: the game page for 2026020540 shows the columns in all 8 tables, the player page and leaderboard in theirs, with no console errors beyond the known Bootstrap one and no sideways scrolling. Hedman's season totals, 108 OZ, 122 NZ, and 67 DZ, agree on the player page and the leaderboard.

## Design

### Measured, 2026-12-21

A scratch prototype ran over the laptop's mirror, from the flattened plays and the timelines.

- **Zones.** Each faceoff's `details.zoneCode` (`O`, `N`, or `D`) is from the point of view of the team that won it, `details.eventOwnerTeamId`. The other team's zone is the opposite one; `N` is `N` for both.
- **Icings.** The stoppage before the faceoff has `details.reason` `icing` and names no team. The faceoff after an icing is always in the icing team's defensive zone, so that team is the one with `DZ`.
- **Who was on the ice.** The timeline's skaters at the faceoff's second. The lineup there and at the next second differ in 21 of 24,892 5v5 faceoffs in 2026-27.
- **Volume.** 2026-27, 566 games: 49,808 team-side 5v5 faceoffs (one faceoff counts once for each team). 4,437, or 9%, are the icing team's defensive-zone faceoff and aren't counted. The rest split 17,806 NZ, 16,001 OZ, and 11,564 DZ. 2025-26, 1,312 games: 113,636, with 10,112 left out.
- **What it shows about position.** At 99.5% of 5v5 faceoffs, a team's five skaters include exactly two listed defensemen. Hedman's side had three listed defensemen at nearly every faceoff he was on the ice for from 2026-12-12 on, and two before.

### The definition (D194)

- **A deployed start:** a 5v5 faceoff (situation `1551` on the faceoff event, and in the timeline at its second) that a skater was on the ice for, credited to the zone it was in from his team's side: OZ, NZ, or DZ.
- **After an icing:** a faceoff whose previous event, skipping a delayed penalty, is a stoppage for icing doesn't count for the team in the defensive zone, the team that iced. The other team counts it as an OZ start. NHL Rule 81.1: the team that ices the puck can't change players before the faceoff.
- **Counted:** every other 5v5 faceoff, including those at a period's start and after a goal, which are NZ starts.
- **No share.** The stat is the three counts; no OZ percentage.
- **The rule's exceptions aren't modeled.** The team that iced may still replace an injured player, or a goalkeeper pulled for an extra attacker; and a penalty makes the faceoff something other than 5v5. The data can't show the first, and the other two leave `1551`.
- **No official source publishes it.** The check is internal: for each team and game, OZ + NZ + DZ + the faceoffs left out equals the 5v5 faceoffs in the play-by-play, and each faceoff credits five skaters a side.

### Storage

- **`starts_5v5`**, a new `league.db` table: `gameId`, `playerId`, `oz`, `nz`, `dz`. A row for each skater with at least one start.
- **`units_5v5`** gains `oz`, `nz`, and `dz`: the faceoffs every member of the unit was on the ice for, by the same rule.
- Built in `build_onice_5v5_table`, in the same pass over each game as `onice_5v5` and `units_5v5`, so each timeline and flattened plays file is still read once. The rule is a pure function, `deployed_starts_for_game(flat_df, timeline_rows, game_id, home_team_id)`, with the home team's ID from the flattened boxscores.
- Neither is added to `REQUIRED_TABLES`, so an older `league.db` still deploys, and each page leaves the columns out when the table or columns are missing.
- Build time: measured on the laptop for a full season before it joins the daily run, as v3.7.0 did.

### The pages

- **Game page.** OZ, NZ, and DZ in each team's skater tables, and in the trio and pair tables of "5v5 lines and pairs."
- **Player page.** Season totals beside the other 5v5 numbers.
- **Skaters leaderboard.** OZ, NZ, and DZ, summed over the date range and home or away filter, like the event counts.
- **Glossary.** A "Deployed starts" entry in `browser/glossary.py`, with header definitions on the new columns, and a section in `GLOSSARY.md`. It states the icing rule and that other sites' zone starts count icings.

### Seasons

- 2026-27 gets the tables from the first daily run after the change lands, and they reach the site with the next publish (D128). The build change lands only after its time is measured.
- 2025-26 gets them when its `league.db` is rebuilt by hand on mininet: `uv run python pipeline/build_dbs/build_league_db.py 2025`, with the settings from `~/.config/nhl/pipeline.env` exported. 2024-25 waits for its next rebuild.
- The game page and the browser changes need one Fly deploy, with oiler's approval.

### What this release doesn't do

- Decide anyone's position. That's v3.10.0 (D195).
- Count starts at other strengths, or include faceoff wins.
- Rebuild games the NHL corrected. The roadmap's rebuild milestone does that, and a corrected faceoff zone then flows through.

### Next: the position played, shift by shift (v3.10.0)

To design after this release ships, from the backlog item "Detect a skater playing out of position in a game."

- **Per shift, not per game.** oiler, 2026-12-21: a skater such as Ian Moore can play both positions in one game, and deployed starts and his linemates show which he's in on each shift. Measured: Moore is listed as a defenseman in all 67 of his 2025-26 games and played mostly forward in 21. In 3 games he played at least 2:00 at each position, switching between 20-second stretches 5 to 7 times.
- **The signal.** Coaches put three forwards and two defensemen out at 5v5. At a deployed start with three listed defensemen on one side, the one present in each such lineup is the forward; between faceoffs, the share of seconds with two other listed defensemen on the ice carries the position until the next change. Taking a faceoff is decisive when it happens: Hedman took one draw on each of 2026-12-12, 12-13, and 12-17, and no other listed defenseman took one all season.
- **What it changes:** the position each 5v5 second credits a skater with, which feeds lines and pairs, line numbers, quality of competition, deployment score, and the elite models; and the game page marks the games where a skater played out of position.

### Order of work

1. `deployed_starts_for_game` and its tests.
2. The two tables in the build, and the build time measured on a scratch copy of 2026.
3. The pages and the glossary, checked locally against a `league.db` built with the tables.
4. Commit and push; the next 05:00 run builds the tables. Then the deploy, with oiler's approval.

## Human test

1. On the game page for 2026020540 (TBL, 2026-12-15), check that each skater row and each trio and pair shows OZ, NZ, and DZ. Hedman still shows as a defenseman until v3.10.0.
2. In the same game, add up one team's skaters' DZ and divide by 5. On `/plays` for the game, count that team's 5v5 faceoffs in its own zone, less the ones right after it iced. Check that the two numbers match.
3. Open the glossary, and check that "Deployed starts" states the icing rule.
4. Record in "Results": the game checked, and anything that looked wrong.

## Results

### Deploy and human test, 2026-12-22

- **Run by:** Claude, with oiler's approval of the deploy. oiler rebuilt 2025-26 on mininet and logged Fly in again.
- **Result:** Passed.
  - The 05:00 run built `starts_5v5` for 2026-27 (21,192 rows) and published it. oiler's rebuild of 2025-26 on mininet added 47,172 rows over its 1,312 games, and Claude republished the set from mininet (`20261222T141310Z`), whose manifest lists the rebuilt 2025 `league.db`.
  - `fly deploy --remote-only --no-cache` made release v47, after a fresh mirror and `sync-runtime-data.sh`, so the baked copy holds both seasons' tables.
  - Live, in headless Chrome: data through 2026-12-21; OZ, NZ, and DZ in all 8 tables of the game page for 2026020540 and of 2025020091, on Hedman's player page, and on the skaters leaderboard; the glossary entry "OZ, NZ, DZ" cites Rule 81.1. No console errors beyond the known Bootstrap one.
  - Step 2, in 2026020540: TBL had 9 5v5 faceoffs in its own zone, 1 right after its own icing, and 8 DZ starts; PIT had 18, 3, and 15. TBL's 18 OZ starts are PIT's 15 DZ plus its 3 icings.
- **Found:**
  - Fly's login had expired. Inside Claude Code's sandbox every `fly` command reports that anyway, so the check runs outside it; oiler logged in from a separate terminal.
  - A command over SSH to mininet needs uv's full path, `~/.local/bin/uv`, because a non-interactive shell doesn't read the profile that puts it on `PATH`.
- **Changed:** Nothing.

### A test failure found after tagging, 2026-12-22

- **Found:** The release commit was tagged with one test failing on the laptop, `test_game_page_links_to_its_plays` in `browser/tests/test_season_pages.py`. The script that ran the tests piped them through `tail`, which hid the failure from `set -e`. The test fakes the game page's queries, but `has_table` reads the real `league.db`, which gained `starts_5v5` with the morning's mirror; `add_starts` then merged into a player frame with no columns. The live page always has player rows, and the live check rendered it.
- **Changed:** `add_starts` leaves an empty player frame as it is, with a test in `browser/tests/test_game_units.py`, in the commit after the tag. 593 tests pass.

## Close-out

- [x] Every file in this folder listed under "This folder" (the folder holds only this README), and the human test recorded under "Results"
- [x] The version added to `CHANGELOG.md`
- [x] The milestone's row and log entry added to `docs/history.md`
- [x] The milestone removed from `ROADMAP.md`, so the next milestone is first in its list
- [x] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
