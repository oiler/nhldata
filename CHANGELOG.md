# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [3.11.2] - 2027-01-01
### Added
- Each skater's inner Fenwick in the game, InF, InA, and InF%, in the game
  page's skater tables.

## [3.11.1] - 2026-12-31
### Changed
- The player page ranks a skater only against players with at least a third of
  a team's games in the selected range (14 over the season so far), not 5, so a
  handful of games can't rank ahead of a full season. The summary says how many
  games the ranks need.

## [3.11.0] - 2026-12-31
### Added
- Inner Fenwick, an experimental stat: the unblocked 5v5 attempts from between
  the faceoff dots, at or below the top of the circles, while a skater is on the
  ice. InF/60, InA/60, and InF% in the team page's skater tables and the player
  page's season summary, each game's InF, InA, and InF% in the player's game log,
  and InF% on the skaters leaderboard, for 2023-24 through 2026-27. A team's
  share of these attempts predicted its future 5v5 goal share better than Corsi
  or Fenwick over five seasons; 2026-27 confirms it in April.

## [3.10.5] - 2026-12-28
### Fixed
- On a phone or tablet, tapping a column header to sort no longer leaves its
  glossary tip over the table. Touch screens don't show the header tips; the
  glossary below each table has every definition.

## [3.10.4] - 2026-12-28
### Added
- Deployed starts, OZ, NZ, and DZ, in the team page's forward and defense
  tables, over the team's games in the date range and home or away filter.

## [3.10.3] - 2026-12-25
### Changed
- The skaters, teams, games, team, and player pages name the season and dates
  their results cover, such as "2024-25 · Oct 4, 2024 to Apr 17, 2025".
- After a season switch, the old season's tables are hidden behind a spinner
  until the new season's arrive, instead of staying on the page.

## [3.10.2] - 2026-12-24
### Added
- 2023-24 and 2024-25 on the site, in the season bar beside 2025-26 and 2026-27,
  rebuilt with the current code: lines and pairs, deployed starts, and the
  position played, which finds Kurtis MacDermid, Jacob MacDonald, and Brendan
  Smith playing forward in 2023-24.

## [3.10.1] - 2026-12-23
### Fixed
- A player called up mid-season no longer shows a height and weight of 0, and
  isn't left out of his team's heaviness, in the games scored before his player
  file arrived. The browser's database fills them from the players table.

### Changed
- The glossary says that the listed lines and pairs can add up to less than the
  team's attempts and deployed starts, because units under 20 seconds together
  aren't listed.

## [3.10.0] - 2026-12-23
### Added
- The position each skater played, forward or defense, on each 5v5 shift, found
  from the lineups and the faceoffs he took, for 2025-26 and 2026-27. A skater
  such as Victor Hedman, listed as a defenseman and playing forward since
  2026-12-12, now counts as a forward on those shifts.
- A "Played" column on the game page and the player's game log for games played
  out of position, such as "F 8:30 · D 3:54 (listed D)".
- The player page shows a skater's season position and his share at the other,
  such as "D, 20% of 5v5 at F". The skaters leaderboard shows "D/F" or "F/D" for
  anyone with 10% or more of his 5v5 time at the other position.

### Changed
- Lines and pairs, line numbers, quality of competition, deployment score, and
  the elite models use the position played. In a game where Hedman played
  forward, he's in a forward trio, not three defense pairs, and the trios' and
  pairs' zone starts match the team's.
- A skater's position on the skaters, team, and home pages is the one with most
  of his 5v5 time over the games selected.

## [3.9.0] - 2026-12-22
### Added
- Deployed starts: OZ, NZ, and DZ, the 5v5 faceoffs a skater was on the ice
  for, by zone from his team's side. After an icing, the faceoff doesn't count
  for the team that iced, which can't change players (NHL Rule 81.1). Shown on
  each game page, for skaters and for lines and pairs, on the player page's
  summary and game log, and on the skaters leaderboard, for 2025-26 and 2026-27.
- A glossary entry for deployed starts, which explains why they differ from
  other sites' zone starts.

## [3.8.0] - 2026-12-20
### Added
- A second daily job on mininet, at 16:00, fetches the last 7 days' games again
  and logs the ones the NHL corrected: play-by-play, boxscores, and shifts. It
  keeps a copy of each corrected file.
- `pipeline/mirror-data.sh` prints the latest re-check's summary.

### Known issues
- The site still shows each game as it was first fetched. Most games' shot
  attempts, hits, and blocks are corrected later, and nothing is rebuilt from
  the corrections yet.

## [3.7.0] - 2026-12-16
### Added
- Each game page lists every 5v5 forward trio and defense pair that played
  together, for 2025-26 and 2026-27: time together, number of stretches, shot
  attempts for and against (CF, CA), CF%, and both per 60 minutes. A unit
  appears when it played at least 20 seconds together in one stretch.
- Glossary entries for the new columns.

### Changed
- The `league.db` build is about six times faster for a full season, so the
  daily run stays inside its time limit as the season grows.

### Known issues
- A skater playing out of position is counted at his listed position, so his
  lines and pairs in those games are wrong.

## [3.6.1] - 2026-12-15
### Added
- Each game page links to its plays: "Plays" under the score opens `/plays`
  with that game selected.

## [3.6.0] - 2026-12-15
### Added
- A Plays page, `/plays`: pick a game and see every event in order, with the
  skaters and goalie each team had on the ice at that second, the players
  involved, and the running score. Filter by strength (5v5 or not) and by event
  (goals, shot attempts, penalties, hits, faceoffs). `/plays?game=<id>` opens a
  game directly.
- Public play files. Each morning mininet publishes, per season from 2023-24,
  the play-by-play, second-by-second on-ice timelines, and game rosters as
  Parquet files to a public bucket, `https://nhl-play-data.t3.tigrisblob.io`.
  The Plays page reads them in your browser, one game at a time; anyone can
  query them with DuckDB or similar. The bucket's `README.md` describes every
  column. The NHL's raw game data isn't republished.

## [3.5.0] - 2026-12-14
### Added
- The live site updates itself. After each successful daily run, mininet checks
  the site's data files the way a deploy does and publishes them to a private
  bucket in Fly's object storage. The app sees the newer set within about ten
  minutes of a visit, verifies every file's checksum, and switches to it, so
  "Games through" moves each morning with no deploy.
- The publish refuses a set that fails a check or holds fewer games than the
  one already published. The app rejects a manifest that names an unknown file
  or a file that doesn't match its checksum, and keeps serving what it has.
- The image still carries a checked copy of the data, so the app starts and
  serves data when storage can't be reached.

### Fixed
- The daily run gives the `league.db` build 30 minutes instead of 5. From
  2026-12-11 the build outgrew the 5-minute limit and was stopped partway,
  leaving a database without its last two tables; the live site wasn't
  affected.

## [3.3.0] - 2026-11-30
Released after 3.4.0 to 3.4.4, which were built in parallel and shipped first.

### Changed
- The daily pipeline runs on mininet, an always-on machine, at 05:00 Eastern,
  from a systemd timer. It no longer depends on the laptop being awake and
  online at 08:00, which had failed 17 mornings since 2026-10-03.
- mininet is the only writer of each season's data. The laptop keeps a
  read-only mirror, and a deploy starts with `./pipeline/mirror-data.sh`.
- The pipeline runs on Python 3.12. A value that sits on a rounding boundary
  can differ from the Python 3.11 build by one unit in its last decimal place;
  at the cutover that was 4 of 15,443 competition rows.

### Added
- `pipeline/mirror-data.sh`, which pulls season folders from mininet and pushes
  the research outputs in `data/generated/` back.
- `pandas` and `numpy` are declared in `pyproject.toml`. numpy stays on 2.3,
  because mininet's CPU can't run 2.4.

### Removed
- `pipeline/orchestrator/run.sh` and the launchd plist.

## [3.4.4] - 2026-11-27
### Changed
- The "NHL Data" wordmark in the header links to the home page.

## [3.4.3] - 2026-11-27
### Fixed
- On a phone, the open menu lists its links one under another instead of running them off the screen.
- On a phone, the game page fits the screen: the team summary table scrolls sideways in its own box, and the two teams' player tables stack.

## [3.4.2] - 2026-11-27
### Fixed
- On a phone, the header's links no longer run off the screen. Below 640px wide, a Menu button opens the links as a list, and the menu closes after a link is followed or on a tap outside it.

## [3.4.1] - 2026-11-27
### Changed
- The home page shows the season's latest games, each linked to its game page, and the top 5 forwards and top 5 defensemen by wPPI+. It replaces the welcome text and the example links.

### Fixed
- A link with a query string, such as one carrying tracking tags, shows its page instead of an empty one.

## [3.4.0] - 2026-11-27
### Added
- The season bar shows how current the data is, such as "Games through Nov 25, 2026", for the selected season.
- Hovering a column header shows the stat's glossary definition. A dotted underline marks the headers that have one.

### Changed
- The selected All/Home/Away button is navy, the app's active-state color, instead of bright blue.
- At phone width, the "NHL Data" wordmark stays on one line, each date label stays beside its date picker, and the season choices stay on one row.

## [3.2.0] - 2026-11-22
### Changed
- The code lives in three top-level folders: `browser/` (the Dash app), `pipeline/` (the daily run, the season rebuild, and the database builds), and `research/` (the goalie and off-wing studies). They replace `v1/`, `v2/`, and `tools/`. The browser's pages, data, and the daily schedule are unchanged.
- The code installs as an editable package (`pip install -e . --no-deps`) and imports by package name. After a fresh clone, run that install in the Python environment the daily run uses, and `uv sync`.
- New commands: `python pipeline/orchestrator/runner.py` for the daily run, `python pipeline/orchestrator/sync_season.py <season>` for a rebuild, and `./browser/sync-runtime-data.sh && fly deploy` for a deploy. `python -m pytest` runs every test.

### Added
- `NHL_DATA_DIR` points the pipeline and research code at a `data/` folder outside the repository.

### Fixed
- Pipeline and research scripts find `data/` from any working directory. A script started outside the repository root used to write a new `data/` tree there.
- The off-wing research tests run in CI.

### Removed
- The unused `v1/` scripts. Rule 26 and the coincidental-penalty notes moved to `resources/`.

## [3.1.2] - 2026-11-18
### Added
- Glossary entries for G/A/P, P/60, 5v5 TOI, Line/Pair, Dep Score, and a
  "Teams and games" section: P%, RW, 5v5 GF/GA/GD, team PPI and wPPI,
  heaviness, and Game wPPI+.

### Fixed
- The SB/a60 glossary entry gives typical ranges from 2025-26 data, and the
  DPS+ and DPL entries cover both forwards and defensemen.

## [3.1.1] - 2026-11-18
### Changed
- The browser opens on 2026-27. The deploy now requires 2026-27 and treats
  2025-26 as optional, so a failing 2025-26 check leaves it out of the image
  with a warning instead of blocking the deploy.

### Fixed
- A failing optional season no longer deletes the other files in its
  `runtime_data/` folder, such as `2025/edm.db`.

## [3.1.0] - 2026-11-18
### Security
- Closed 14 Dependabot alerts (2 critical, 6 high, 6 moderate) in `certifi`,
  `anyio`, `urllib3`, and `soupsieve`. `uv.lock` now resolves the patched
  versions, the image's `requirements.txt` raises the `urllib3` floor to 2.8.0
  and adds `certifi>=2026.10.18`, and `pyproject.toml` requires Python 3.11.5+,
  which the patched `soupsieve` needs.

### Changed
- The daily pipeline fetches and builds 2026-27 (since 2026-09-29).

### Fixed
- A season's first weeks no longer break pages: the build creates every table
  and column the pages read before any 5v5 goal or elite exists, and the game
  page shows em dashes while season metrics are empty.
- `league.db` builds before any skater reaches 5 games played. Early in a
  season the build stopped with `no such table: player_metrics`.
- Missing goalie time on ice shows as an em dash instead of a wrong per-60.
- Production 502 on 2026-07-29. The `Deploy to Fly` Action deployed on every push
  to master, but builds from a bare `git checkout` — which lacks the gitignored
  `v2/browser/runtime_data/{2024,2025}/`. `pages/skaters.py` loads the burst CSV at
  import, so the dataless image crash-looped gunicorn past Fly's restart cap.
  - `Dockerfile` now fails the **build** when any of the five runtime files is
    missing or empty, so a dataless image never reaches the registry.
  - `fly-deploy.yml` is `workflow_dispatch`-only; deploys are local-only.

### Added
- A season filter on the games, teams, team, skaters, player, and goalies
  pages, with 2025-26 and 2026-27. It opens on 2025-26 and keeps the selected
  season across page loads in the same tab. A season without verified data
  says "<season> data isn't available yet."
- 2026-27 Edge speed bursts (SB/a60 and Max MPH) on the skaters page, from a
  manual Edge run on 2026-11-17. Each season shows its own bursts.
- Age comes from each player's birth date, so it shows with or without Edge
  data. Missing numbers show as an em dash and still sort numerically.
- The deploy sync ships 2025-26 as required and 2026-27 as optional: a failing
  2026-27 is left out with a warning instead of blocking the deploy. A failing
  required file now leaves `runtime_data/` unchanged.
- Goalie pages have a situation dropdown: all situations or strict 5v5. The
  goalies list, the goalie page, the team goalie section, and the glossary
  follow it. Deployed 2026-07-21.
- GSAx/60 and xGA/60 on the goalie pages in both situations, using 5v5 goalie
  time on ice built from the per-second timelines.
- A notes page, with a goalie note and a goalie glossary.
- `Tests` workflow — runs `pytest v2/` on push to master and on PRs. Tests that
  read the gitignored `data/` tree are marked `requires_data` (registered in
  `pyproject.toml`) and deselected in CI; 295 of 298 run there.

## [3.0.0] - 2026-07-19
### Added
- Goalies in the browser, built from the goalie evaluation models:
  - `/goalies`: a goalie index for each season.
  - `/goalie/<id>`: season cards, a per-game ledger, and a freeze-value line
    stated relative to the median goalie.
  - A goalie environment section on each team page.
- `goalies.db`, a cross-season database the browser reads beside `league.db`.
  `tools/sync-runtime-data.sh` copies and checks it before a deploy.

### Notes
- This entry was written on 2026-11-17 from the commit history. The `v3.0.0`
  tag was created without one.

## [2.3.0] - 2026-06-22
### Added
- Two individual 5v5 shot stats on the player page (`/player/<id>`, each with a
  league rank) and the `/skaters` leaderboard (sortable columns):
  - **iSA/60** — individual shot attempts (Corsi, blocked attempts included) per 60
    minutes of 5v5 ice time. Measures the shot volume a skater generates himself.
  - **P/100iSA** — 5v5 points (G+A) per 100 individual shot attempts. Measures shot
    efficiency; playmakers score high. Ranked/displayed only for skaters with ≥ 50
    attempts in the window so small samples don't distort the leaderboard sort.
- New `events_5v5.ishots` column (individual 5v5 shot attempts, credited to the
  shooter; a blocked shot still credits the blocker's `blocks`). New
  `points_per100_shots` helper and `events_per60` now emits `ishots_per60`.

### Removed
- `PPI` column from the `/skaters` leaderboard (its `PPI+`/`wPPI+` companions and the
  player-page PPI cell remain).

## [2.2.0] - 2026-06-18
### Added
- Individual player page (`/player/<id>`) now shows, each with a league rank:
  - Carry-over leaderboard stats: `SB/a60`, `Max MPH`, `DPL`, `DPS+`.
  - 5v5 per-60 individual events: `Hits/60`, `Blocks/60`, `TK/60`, `GV/60`.
  - 5v5 on-ice possession: `CF/60`, `CA/60`, `CF%`.
- New `league.db` tables: `events_5v5` (per-game 5v5 hits/blocks/takeaways/giveaways)
  and `onice_5v5` (per-game on-ice 5v5 Corsi for/against, built by joining
  play-by-play to the per-second on-ice timelines).
- Shared per-60 helpers in `v2/browser/metrics.py`: `carryover_per_player`,
  `events_per60`, `corsi_per60`. New tests in `v2/browser/test_rate_metrics.py`.

### Removed
- Raw `wPPI` cell on the player page (the normalized `wPPI+` remains).

### Notes
- On-ice Corsi uses the timeline-derived shooter side (not `eventOwnerTeamId`,
  which is the blocking team on blocked shots). Games missing a timeline are
  skipped gracefully and picked up automatically on the next DB rebuild; their
  TOI is excluded from the `CF/60` denominator so the rate is not diluted.
