# v3.8.0: Re-check recent games for corrections

**Created:** 2026-12-17 15:08

**Last modified:** 2026-12-20 08:46

The `ROADMAP.md` milestone "Re-check recent games for corrections," next per D178. A second timer on mininet fetches each recent game again, compares it with what it saw before, and logs which games the NHL changed. This release measures only: it changes no raw file, no derived file, and nothing the 05:00 run or the site reads (D82).

Rulings: D82 (the first version stores checksums, re-fetches on a second timer, and logs changes before anything is rebuilt), D76 (mininet is the only writer of season data), D128 (new data reaches the site through the publish step, not a deploy), and D178 (this milestone is next). D181 to D185 settle the questions in "Design": oiler accepted every recommendation on 2026-12-19.

**Status:** shipped 2026-12-20. Signed off and built 2026-12-19.

## What the release changes

| Path | What it is |
|---|---|
| `pipeline/recheck.py` | The re-check: picks recent games, fetches them again, compares, and writes the checksums, the change log, and the run log. |
| `pipeline/tests/test_recheck.py` | Tests of game selection, the canonical checksum, and the change summary, on synthetic JSON. |
| `pipeline/orchestrator/systemd/nhl-recheck.service`, `nhl-recheck.timer` | The second timer and its service. |
| `pipeline/mirror-data.sh` | Prints the latest re-check's summary line. |
| `AGENTS.md`, `README.md`, `docs/commands.md`, `docs/data-limitations.md`, `DECISIONS.md`, `ROADMAP.md`, `BACKLOG.md` | The new files, command, and the known gap, per "Keep the documents in sync." |

## Design

### Measured, 2026-12-17

Claude fetched games again from the laptop into a scratch folder, about 15:00, and compared them with the laptop's mirror of mininet's raw files. Nothing was written to `data/`.

- **Sample.** 231 games of 2026-27: every game from 2026020400 to 2026020550 (2026-11-27 to 2026-12-16), and every fifth game from 2026020001 to 2026020396. Play-by-play, landing (`meta/`), and boxscore for each. Shift reports for 70 of them.
- **Nothing changes from one fetch to the next on its own.** The same game fetched twice returns identical bytes, and 73 games matched their stored copy in all three API feeds after days or weeks. The API has no field like a fetch time. The shift files have one, `source.fetchedAt`, which `nhlgame.py` writes.
- **Most games change after the daily run fetches them.** 158 of 231 games (68%) differ from the stored copy in at least one API feed: play-by-play in 154, boxscore in 134, landing in 93. Only 1 play-by-play change and 2 landing changes touch nothing but video links.
- **The changes are scorer's corrections to events, not to goals or penalties.** Ignoring fields that move only because another event moved (`sortOrder`, the running shot totals, players' season totals):
  - 142 games have a real change in play-by-play.
  - 78 change an event's type, mostly a missed shot that becomes a shot on goal (59 events).
  - 63 add or remove events: blocked, missed, and on-goal shots, plus a few hits and giveaways. 49 events removed and 32 added in all.
  - 74 change the player credited: hits, blocks, shooters, faceoff winners.
  - 48 change a location; 16 change an event's time.
  - 4 change a goal or penalty: one added second assist (2026020404), two penalties' drawn-by player, and one penalty that became a bench minor. No goal was added or removed, and no `situationCode` changed.
- **The changes land within a few days.** Of the 206 games fetched the morning after they were played, 157 changed. Of the 22 fetched two or more days after, 4 changed: three of the cutover games fetched two days after (2026020423, 424, 426), and one game fetched after 27 days whose change is one play-by-play field. The window that matters is the first two or three days, with a tail.
- **Shift reports change too, rarely.** 1 of 70 sampled games (2026020540) changed: one player's shift count dropped by one and his time on ice by 22 seconds, another's rose by 18 seconds. That changes the game's timeline.

What it means for the project's numbers:

- Goals, penalties, and the situation timeline rarely change, so 5v5 goals and time on ice are mostly stable. The 2025-26 one-goal gap in the roadmap's problem statement isn't explained by this sample, which saw no goal added.
- Shot attempts do change, in most games. That moves `onice_5v5` CF and CA, `units_5v5`, and the flattened plays and play files.

### When it runs, and how far back (D181)

- **Recommendation: once a day at 16:00, re-checking every game played in the last 7 days.**
  - 16:00 is about 10 hours after the 05:00 run's latest finish (06:10 on 2026-12-17), and clear of the 04:00 restart and the 06:00 updates. Games played that day aren't stored yet, so an afternoon game in progress is never fetched.
  - 7 days covers the measured window with room for the tail, at about 100 games a day. Each run records the day each change appeared, so after three weeks the window can shrink to what the log shows.
  - Requests: about 100 games × 2 API feeds and 2 shift reports. With the daily run's delays (9 seconds between API requests, 5 between shift reports), about 45 minutes a day.
- **Alternative: 03:00, just before the 05:00 run.** A later version could then hand changed games straight to that morning's rebuild. But a run of about 45 minutes ends close to the 04:00 restart, and a slow one would run into it. Later days in the window catch late changes either way.
- **Which games.** Each stored play-by-play file's `gameDate`, no API call: every game whose date is within the window, as of the run's start. A game with no stored files isn't re-checked; the daily run hasn't fetched it.
- **No overlap with the daily run.** The service skips its run when `nhl-pipeline.service` is active (`ExecCondition`). The re-check writes only its own folder, so a daily run that starts while it's running is unaffected.

### What counts as a change (D182)

- **Recommendation: a SHA-256 of the canonical JSON**: the parsed content, keys sorted, no whitespace. For shift files, the `source` block is removed first.
  - Raw bytes aren't an option: `nhlgame.py` stores `json.dump(data, indent=2)` of the parsed response, so the response's bytes are never on disk. The canonical form hashes the stored file and a new fetch the same way.
  - The measurement found no field that changes on every fetch in the API feeds, so nothing more is stripped. Video-link changes count; they change the flattened plays CSV and the play files too.
- **The log says what kind of change it was.** For play-by-play, events are matched by `eventId`, and the log counts events added, removed, and changed, and names changed goals and penalties. For a boxscore, the changed player stats. For shifts, the players whose totals changed. The cascade fields listed under "Measured" are left out of the counts.

### Which feeds (D183)

- **Recommendation: play-by-play, boxscore, and shifts. Not landing.**
  - Play-by-play feeds the flattened plays, timelines, competition, and `league.db`.
  - The boxscore feeds the flattened boxscores, the `games` table, and the timeline's player mapping. 5 of the 231 games changed only in it.
  - Shifts feed the timelines. They changed in 1 of 70 games, and they're what time on ice is built from.
  - Landing (`meta/`) is read only by the file checks (`gamecheck.py`, `validate.py`), never by a derived file.
- **Alternative: play-by-play only**, as D82 states it. A quarter of the requests, and it misses shift and boxscore-only changes.

### Where results live, and how oiler sees them (D184)

All under `data/<season>/recheck/` on mininet, so the mirror brings them to the laptop.

- **`checksums.json`**: for each game and feed, the checksum last seen, when it was first stored, when it was last checked, and the dates it changed. The first run takes its baseline from the stored raw files. A later run compares with the last seen checksum, not the raw file, so a change is logged once.
- **`changes.jsonl`**: one line per change: run date, game, game date, feed, old and new checksums, days since the game, and the summary from "What counts as a change." Append-only.
- **`copies/<game>/<feed>-<run date>-<checksum>.json`**: the changed copy, as fetched. The first 12 characters of the checksum are in the name, so two changes on one day both stay, and the next run finds the version it saw last. It lets anyone diff a change, and a later version rebuild from it. A stored play-by-play averages 198 KB and a boxscore 24 KB, so if 68% of a season's 1,312 games change once, the copies take roughly 150 to 200 MB, depending on formatting, and more when a game changes again.
- **`logs/recheck/<date>.md`** under the season folder: the run log: games checked, games changed by feed, and one line per change. A separate folder, so `mirror-data.sh`'s check for today's daily log doesn't read it.
- **How oiler sees them:**
  - `./pipeline/mirror-data.sh` prints the latest re-check's summary, such as "Re-check 2026-12-18: 98 games checked, 31 changed (plays 29, boxscores 22, shifts 1)."
  - `journalctl --user -u nhl-recheck.service` on mininet.
  - No notification: `notify.py` uses `osascript`, which does nothing on mininet.
- Writes are atomic: each file is written beside its target and renamed, so a mirror during a run never copies half a file.

### A later version: rebuild changed games (D185)

- **Recommendation: yes, as the next release, after v3.8.0 has logged about two weeks.** With 68% of games changing, the site's shot-attempt numbers are a day-one snapshot until something rebuilds them.
- **How it would work:** the re-check replaces a changed game's raw file and deletes that game's derived files (`generated/flatplays/<game>.csv`, `generated/timelines/csv/<game>.csv`, `generated/competition/<game>.csv`). The next 05:00 run's `pending_games` already sends a game with missing derived files to "generate," so the daily run regenerates it with no change to the runner.
- **What it would touch:**
  - Raw files: `plays/`, `boxscores/`, `shifts/` for each changed game.
  - Derived, per game: flattened plays, the timeline, and competition.
  - Derived, per season: `flatboxscores/boxscores.csv`, which `flatten_boxscores` rebuilds whole each run, and `league.db`, which the daily run rebuilds whole.
  - Published: the site's data set and the play files, both rebuilt and published after each successful run (D128, D129). No deploy.
  - Not touched: player data (`get_players`), Edge data, `goalies.db`, and closed seasons.
- **What it needs that v3.8.0 doesn't:** a lock, so the re-check never replaces files while the daily run reads them; a rule for a changed game whose regeneration fails (keep the old derived files, or leave the game out); and a decision on whether a change limited to video links is worth a rebuild.

### What this release doesn't do

- Change any raw or derived file, or the 05:00 run, the publish, or the site.
- Re-check closed seasons. Whether to re-fetch 2025-26 once, to look for the one-goal gaps, is a `BACKLOG.md` item.
- Re-check the landing feed.

### Order of work

1. `pipeline/recheck.py` with its tests, runnable by hand with a scratch `NHL_DATA_DIR` on the laptop. Lands on `master` safely: nothing runs it.
2. A run on the laptop against a scratch copy of 2026, to check the log against this measurement.
3. The systemd units and the `mirror-data.sh` line. Linked units do nothing until oiler links and enables the timer.
4. oiler installs the timer on mininet (the commands are under "Human test").
5. After about two weeks, a summary of the log in "Results," which sets D181's window for good and opens the rebuild release.

## Human test

1. On mininet, after the commit with the units is pulled (the 05:00 run pulls it): link and start the timer.

   ```bash
   cd ~/nhl && git log -1 --oneline
   systemctl --user link ~/nhl/pipeline/orchestrator/systemd/nhl-recheck.service \
                         ~/nhl/pipeline/orchestrator/systemd/nhl-recheck.timer
   systemctl --user enable --now nhl-recheck.timer
   systemctl --user list-timers | grep nhl
   ```

   Check: two timers, `nhl-pipeline.timer` at 05:00 and `nhl-recheck.timer` at 16:00.
2. Run it once by hand: `systemctl --user start --no-block nhl-recheck.service`. About 45 minutes later, run `journalctl --user -u nhl-recheck.service -n 30`. Check: it exits 0, and `~/nhl-data/2026/recheck/checksums.json` and `~/nhl-data/2026/logs/recheck/<today>.md` exist.
3. On the laptop: `./pipeline/mirror-data.sh`. Check: it prints the re-check summary line, and `data/2026/recheck/` has arrived.
4. The next morning, check the 05:00 run as usual: same game count, and the publish succeeded. The re-check changed nothing it reads.
5. Record in "Results": the summary line, how many games changed, and anything unexpected.

## Results

### Machine-led test against the real API, 2026-12-19

- **Run by:** Claude, on the laptop, with `NHL_DATA_DIR` set to a scratch copy of 2026.
- **Result:** Passed. The first run checked the 15 games of 2026-12-15 and 2026-12-16, and logged 9 as changed (plays 9, boxscores 8, shifts 1), with no failed fetches. They're the same 9 games the 2026-12-17 measurement found changed. A second run over the 4 games of 2026-12-16 logged nothing, so a change is logged once. Every raw file's checksum was the same before and after both runs.
- **Found:** The copies took 1.4 MB for the 9 games. The scratch copy came from the 2026-12-17 mirror, so none of these 15 games changed again in the two days after it.
- **Changed:** Nothing. The systemd units haven't run yet; the human test covers them.

### Human test, steps 1 to 3, 2026-12-19

- **Run by:** oiler turned on the timer and started the first run on mininet. Claude checked the log and ran the mirror.
- **Result:** Passed. The service ran from 11:47 to 12:13 and exited 0: "Re-check 2026-12-19: 53 games checked, 32 changed (plays 30, boxscores 25, shifts 4), 0 fetches failed." `nhl-recheck.timer` is next due at 16:00 and `nhl-pipeline.timer` at 05:00. No raw file was written during the run. `mirror-data.sh` printed the summary line and brought `recheck/` to the laptop.
- **Found:**
  - The 7-day window held 53 games, not the 100 the design estimated. The run took 26 minutes, about 30 seconds a game, not 45 minutes.
  - Shift reports changed in 4 of 53 games, against 1 of 70 in the 2026-12-17 sample. Each one can change that game's timeline and time on ice.
  - One change touched a goal or penalty: the bench minor in 2026020521, which the measurement had already found.
  - The first run compares with the 05:00 fetch, so it shows that a game changed, not on which day. Later runs show the day.
- **Changed:** The run time in `docs/commands.md`.

### Human test, step 4, and the first timed re-check, 2026-12-20

- **Run by:** Claude, from mininet's journal and data.
- **Result:** Passed. The 05:00 run fetched and processed the 9 games of 2026-12-19 (2026020567 to 2026020575), rebuilt `league.db` with 575 games, published the site's data and the play files, and exited 0 at 05:43. 575 play-by-play files and 575 timelines match it.
- **Found:**
  - The timer started the re-check at 16:00 on 2026-12-19. It finished at 16:27: 53 games checked, 1 changed, no failed fetches. The change, a goal's shot type in 2026020565, came about four hours after the first run, so a second run logs only what's new.
  - `fetch_players` timed out in the 05:00 run, and `backfill_players` found no one missing. The same timeout is in 51 of the season's run logs, from 2026-10-01 on, so it predates this release. It's in `BACKLOG.md`.
- **Changed:** Nothing.
- **After this release:** the two-week and three-week looks at the log belong to the next milestone, "Rebuild the games the NHL corrected" (D181, D185).

## Close-out

- [x] Every file in this folder listed under "This folder" (the folder holds only this README), and the human test recorded under "Results"
- [x] The version added to `CHANGELOG.md`
- [x] The milestone's row and log entry added to `docs/history.md`
- [x] The milestone removed from `ROADMAP.md`, so the next milestone is first in its list
- [x] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
