# v3.6.0: The play files and their viewer

**Created:** 2026-12-14 10:16

Part 2 of the `ROADMAP.md` milestone "Keep the live site current, and publish the play data." After each daily run, mininet publishes each season's play-by-play, second-by-second timelines, and game rosters as Parquet files to a public Tigris bucket, and a new page in the app, `/plays`, reads them in the visitor's browser.

Rulings: D174 (fastparquet writes the files, skaters as text; replaces D172), D109 (play data as one Parquet file per season in a public bucket, read in the browser), D129 (mininet uploads), D130 (a public bucket for the play files), D128 (code deploys stay manual), D76 (mininet is the only writer of season data), and D138 (a new package joins `uv.lock` in the commit that wires it into the service). D167 to D173 (2026-12-14): timelines ship, the columns and roster file, the viewer as an app page, the public bucket, no raw play log, the Parquet writer, and the browser's reader.

**Status:** shipped 2026-12-15. Designed and built 2026-12-14 from the design oiler signed off that day; every human test passed. Part 3, the play table on the game page, is a later release.

## What the release changes


- **Step 1, the build.** `pipeline/play_files.py` and `pipeline/tests/test_play_files.py`; not wired into anything. `duckdb==2.0.1` is installed on the laptop and in CI's install line (`.github/workflows/tests.yml`), and not in `pyproject.toml` until step 6 (D172). Changes from the design, found while building:
  - The flattened plays carry `details.typeCode`, the penalty's severity (`MIN`, `MAJ`), which is a different field from the top-level `typeCode`. It ships as `penalty_severity`.
  - Team abbreviations come from the play log's `awayTeam` and `homeTeam`, the same file as the rosters, not from the box score. One input fewer, same values.
  - 2023 to 2026 cover every scored game, so the script holds no list of known missing games.
  - Every ID and number column is cast strictly: a value that doesn't parse refuses the build, instead of becoming empty.
  - Full-season sizes, from 2023's 1,312 games: plays 7.5 MB, timelines 12.7 MB, rosters 0.15 MB; 2023 builds in 7 seconds. The design estimated 11 MB for plays and timelines together. The skater lists are most of the difference: as `|`-joined text, timelines would be 7.5 MB. They stay lists, as D167 says; showing one game costs about 0.6 MB, and three sets of four seasons stay under 250 MB.
  - The plays file's metadata footer is 217 KB, because of its 51 row groups and 38 columns, and the timelines' is 84 KB. The viewer reads both once per visit. Step 5 measures what a game costs to load, and fewer row groups is the lever if it's too much.
- **Step 1, again: fastparquet (D174).** The first hand publish on mininet crashed with exit 132, an illegal instruction: duckdb 2.0.1 needs SSE4.2, which mininet's Core 2 Duo lacks (the limit behind D80). pyarrow 26.0.1 crashed the same way, and every Polars runtime, including `polars[rtcompat]` and `polars-lts-cpu`, is built with `+sse4.2,+popcnt`. fastparquet 2026.11.0 runs there. `pipeline/play_files.py` now reads 20 games at a time with pandas and appends each as one row group with fastparquet.
  - Each side's skaters are `|`-joined text, since fastparquet can't write lists; `game_id` is a 32-bit integer, so a browser reads it as an ordinary number; only `game_id` carries statistics, which keeps the footer small.
  - A field present in some games' CSVs and absent from others is empty for those games. The first real build found this case (`details.assist2PlayerId`); a test pins it.
  - Checked on 2023 against the DuckDB build: every value matches, apart from the skaters' form. 2023 is plays 7.2 MB, timelines 7.2 MB, rosters 0.16 MB; it builds in 28 seconds and 400 MB on the laptop with mininet's numpy 2.3.5 and pandas 3.0.0, so about 3 minutes on mininet.
  - hyparquet 1.35.1 reads all three files. One game of 2023 costs about 1.15 MB each from plays and timelines, read as three requests; about 0.5 MB of that is hyparquet's first metadata read, which step 5 tunes. zstd needs `hyparquet-compressors`, served with hyparquet.
  - `duckdb` is gone from CI's install line; `fastparquet==2026.11.0` replaces it.
- **Step 5, the viewer.** `browser/pages/plays.py`, `browser/play_data.py`, `browser/assets/plays.js`, the vendored `browser/assets/vendor/hyparquet-1.35.1.mjs` (hyparquet 1.35.1 and fzstd 0.1.1, MIT, 70 KB, built with esbuild; its header says how), and `browser/tests/test_play_data.py`. The CSP's `connect-src` gains the bucket; `/plays` shows the season bar.
  - The page's game picker lists the season's scored games from `league.db`, and `?game=<id>` selects one only when it's in that list. The table's rows come from a clientside callback that returns plain text to a DataTable, so nothing from the bucket is rendered as HTML.
  - Dash puts every `.js` and `.mjs` file in `assets/` on every page, the bundle as a module script. `assets_ignore=r"\.mjs$"` keeps it off them; `plays.js` imports it when a visitor picks a game.
  - Filters: all strengths, 5v5 (`1551` only), or not 5v5; all events, goals, shot attempts, penalties, hits, or faceoffs. "Power play" from the design became "not 5v5", because the timeline's `strength` column puts the larger side first and doesn't say which team is short. The skaters column shows away v home from the event's situation code instead.
  - Overtime timelines run to 5:00 with nobody on the ice after a winning goal, including the goal's own second. The viewer takes the last second with players; `docs/data-limitations.md` and `BACKLOG.md` have the pipeline fix.
  - Checked headless in Chrome against the live bucket, with the production security headers (2026-12-14): game 2026020427 loads 307 events in 7 requests and 424 KB, with CORS passing from `http://localhost:8050`; filters give 5 goals, 3 at 5v5, and 121 shot attempts; a hostile `?game=` value is ignored; at 390 pixels the page doesn't scroll sideways, and the table scrolls in its own box. The only console error is the site's existing Bootstrap stylesheet, which the CSP already blocks on every page.
- **Step 6, publish after each run.** `fastparquet==2026.11.0` is in `pyproject.toml`; `uv lock` added fastparquet, cramjam 2.15.0, and fsspec 2026.9.0 and changed no other version, so numpy stays on 2.3.5 (D80). `nhl-pipeline.service` runs `publish_data.py --plays` as a second `ExecStartPost`, after the site's publish. The 05:00 run's `uv sync --frozen` installs the new packages; the unit change takes effect after oiler's `daemon-reload`.
  - 2026-12-14, on mininet: oiler pulled `16c5e16` and ran `uv sync --frozen --no-dev`, which installed fastparquet 2026.11.0, cramjam 2.15.0, fsspec 2026.9.0, and packaging 26.3 (already in the lock, newly needed outside the dev group). fastparquet imports with numpy 2.3.5. After `daemon-reload`, the unit shows both `ExecStartPost` lines.
- **Step 2, the publish.** `publish_data.py --plays [--seasons ...]`, with `pipeline/tests/test_publish_plays.py`; not in the service. `browser/data_store.py` gains `copy` and the `cache_control` and `content_type` settings, and `store_from_env` takes the variable's name (`PLAY_BUCKET_NAME`). `publish_data.py` imports `play_files`, and so its Parquet writer, only inside the play publish, so the site's 05:00 publish still loads on mininet without it; a test pins that.
  - The bucket's `README.md` is `pipeline/play_bucket_README.md`, uploaded with each publish, so it can't drift from the columns. That removes the README upload from oiler's step 3.
  - Checked against moto, an S3 stand-in, with the laptop's 2025 and 2026 data: a second publish rebuilt 2026, copied 2025's three files server-side, and every object kept `Cache-Control` and `Content-Type`. Tigris's copy is checked in the human test.
  - `README.md` ("How the Data Gets Built") changes when the play publish joins the daily run, at step 6.

## Design

### Decisions

All accepted 2026-12-14. D174 (2026-12-14) replaces D172 and changes D167's skaters from lists to text.

| Decision | Ruling | Sections it shapes |
|---|---|---|
| D167, timelines | Ship them, as their own file | "The files" |
| D168, columns and names | NHL fields in snake_case, team abbreviations joined, names in a per-game roster file | "The files" |
| D169, viewer home | A Dash page that reads the bucket in the browser | "The viewer" |
| D170, the bucket | Org-owned `nhl-play-data`, CORS to the app's origin, the existing write key | "Storage", "oiler's steps" |
| D171, raw play log | Not republished; derived tables only, with a source line | "The files", "The viewer" |
| D172, Parquet writer | Replaced by D174: fastparquet, pinned, added at the wiring commit, with skaters as text | "Build", "Order of work" |
| D173, browser reader | hyparquet, pinned and served from `browser/assets/` | "The viewer" |

### What exists today

- **Flattened plays.** `data/<season>/generated/flatplays/<game>.csv`, one per game, about 47 columns of the NHL's `plays` array. 2023 to 2026 have them. 2021 and 2022 have none: those seasons were backfilled without the flattening step.
- **Timelines.** `data/<season>/generated/timelines/csv/<game>.csv`, one row per second of play: period, second, situation code, strength, each goalie, and each side's skaters as a `|`-joined list of IDs. Every season from 2021 to 2026 has them; 2021 has 1,307, because of the source-defective games in `docs/data-limitations.md`.
- **Rosters.** Only in the raw play log, `data/<season>/plays/<game>.json`, as `rosterSpots`: team, player ID, name, sweater number, and position. No generated file holds them.
- **Team abbreviations.** In the play log's `awayTeam` and `homeTeam`, and in `data/<season>/generated/flatboxscores/boxscores.csv`.
- **The publish.** `pipeline/publish_data.py` stages the site's set with `browser/sync-runtime-data.sh`, refuses a set with fewer games, uploads to `sets/<set id>/`, writes `manifest.json` last, and keeps three sets. Storage sits behind `browser/data_store.py`. The service runs it as `ExecStartPost`.
- **The app's CSP.** `browser/security.py` sets `connect-src 'self'`, so the browser can't fetch from the bucket until the bucket's origin is added.

### Measured before the design (2026-12-13 and 2026-12-14)

On the laptop's mirror, 435 games of 2026-27, zstd Parquet written by DuckDB:

- Plays: 138,935 rows. Every flattened column, 2.1 MB; the columns below, 1.3 MB.
- Timelines: 1,593,600 rows, 2.4 MB.
- A full 1,312-game season is about three times that: about 4 MB of plays and 7 MB of timelines. Rosters add well under 100 KB.
- Joining timelines to plays on game, period, and second matched 304 of 307 events in game 2026020427.
- DuckDB's CSV reader parses `timeInPeriod` ("MM:SS") as a time of day. Read it as text.

### The files

Three files per season, each sorted by `game_id` and then by time, written with row groups of about 20 games, so a reader can fetch one game's rows with a few range requests.

- **`plays.parquet`**: one row per event.
  - Keys: `game_id`, `event_id`, `sort_order`, `period`, `period_type`, `seconds_into_period` (from `timeInPeriod`), `time_in_period` (the original text).
  - The event: `event_type` (`typeDescKey`), `situation_code`, `team_id`, `team_abbrev` (joined from the play log), `x`, `y`, `zone`, `shot_type`, `reason`, `secondary_reason`, `penalty_type` (`descKey`), `penalty_severity` (`details.typeCode`), `penalty_minutes`, `away_score`, `home_score`, `away_sog`, `home_sog`, `home_defending_side`.
  - The players, one column per NHL field: `shooting_player_id`, `scoring_player_id`, `assist1_player_id`, `assist2_player_id`, `goalie_in_net_id`, `hitting_player_id`, `hittee_player_id`, `blocking_player_id`, `winning_player_id`, `losing_player_id`, `committed_by_player_id`, `drawn_by_player_id`, `served_by_player_id`, `player_id`.
  - Left out: the highlight-clip and replay URLs, the French fields, the running goal and assist totals, and the fields that repeat another (`typeCode`, `maxRegulationPeriods`).
- **`timelines.parquet`**: one row per second. `game_id`, `period`, `seconds_into_period`, `seconds_elapsed_game`, `situation_code`, `strength`, `away_goalie_id`, `home_goalie_id`, `away_skater_ids` and `home_skater_ids` as `|`-joined text (D174), and both skater counts.
- **`rosters.parquet`**: one row per player per game, from `rosterSpots`. `game_id`, `team_id`, `team_abbrev`, `player_id`, `first_name`, `last_name`, `sweater_number`, `position`.
- **What's not published:** the NHL's raw JSON, in any form (D171).
- **A README in the bucket**, `README.md`, says what each file and column is, names the NHL as the source, says the site isn't affiliated with the NHL, and links to `GLOSSARY.md` for the situation codes.
- **Seasons:** 2023 to 2026, which have flattened plays. 2021 and 2022 need the flattening step run first, on mininet; that goes to `BACKLOG.md` rather than into this release.

### Build

A new script, `pipeline/play_files.py`, writes one season's three files into a folder.

- It reads the CSVs as text with pandas, 20 games at a time, converts each column strictly, and appends each batch as one row group with fastparquet (D174). `timeInPeriod` stays text, and an ID column that's empty in one game doesn't change type.
- It checks before it writes: every scored game in the season's `league.db` has plays, a timeline, and a play log; the three inputs cover the same games; no (`game_id`, `event_id`) pair repeats; and every clock reads as "MM:SS". A refused build leaves the previous files in place. A season the source can't fully supply, such as 2021 and its defect games, would need a list of known missing games in the script; 2023 to 2026 need none.
- It is a pure function of the season folder, so the tests build a folder of synthetic CSVs and JSON.

### Storage

- One public bucket for the play files, owned by the organization: `nhl-play-data` (D170). Its public address is `https://nhl-play-data.t3.tigrisblob.io/`. The `fly.storage.tigris.dev` endpoint refuses anonymous reads.
- **CORS:** `GET` and `HEAD` from `https://app.nhldata.org` and `http://localhost:8050`; the `Range` request header allowed; `Content-Length`, `Content-Range`, `Accept-Ranges`, and `ETag` exposed. A direct download by URL, by DuckDB, or by a script isn't affected by CORS.
- **Layout**, the same pattern as the site's bucket:
  - `sets/<set id>/<season>/{plays,timelines,rosters}.parquet`
  - `manifest.json`: the current set id, and for each file its path, size, SHA-256, row count, and game count. Written last.
  - `README.md`, at the top.
- **Why set folders matter more here:** a browser reading byte ranges from a file that's replaced partway through would mix two versions. Files in a set are never overwritten, and the viewer reads the manifest once per visit, then only that set's files.
- **Caching:** set files are uploaded with `Cache-Control: public, max-age=31536000, immutable`, and `manifest.json` with `max-age=300`.
- The publish keeps the newest three sets, so a visitor who loaded an older manifest can still read its files.
- **The write key:** the existing `nhl-mini-write` gains `ReadWrite` on `nhl-play-data`. `pipeline.env` gains `PLAY_BUCKET_NAME`. The app needs no key: it reads public URLs.

### Publish, on mininet

A second step in `pipeline/publish_data.py`, `publish_plays`, after the site's publish succeeds.

1. **Build.** Only the current season is rebuilt each day. Past seasons are carried into the new set by a server-side copy of the previous set's files, so a normal morning uploads one season's three files, about 11 MB at the end of a season.
2. **Refuse to go backward.** If any season has fewer games than the published manifest says, stop with nothing uploaded.
3. **Upload, check, write the manifest, prune**, as the site's publish does.
4. The site's publish and the play publish are independent steps. A failed play publish doesn't undo the site's, and it marks the service failed, which `pipeline/mirror-data.sh` already reports.

The past seasons are built once by hand (`publish_data.py --plays --seasons 2023 2024 2025`), at step 4 of "Order of work."

`browser/data_store.py` gains a `copy` method and a way to set `Cache-Control` on upload. `store_from_env` takes the variable name, so the same class serves both buckets.

### The viewer

A new page in the app, `/plays` (D169).

- **What it shows.** Pick a season and a game. The page lists every event in order: period, clock, strength, event type, team, the players involved by name and sweater number, the score, and the five skaters and the goalie each side had on the ice at that second. A strength filter (all, 5v5 `1551` only, power play) and an event-type filter narrow the list.
- **How it reads.** A small script in `browser/assets/plays.js`, with hyparquet (D173) pinned and served from `browser/assets/vendor/`. It reads `manifest.json`, then fetches the selected game's rows from the three files with range requests, joins them in the browser, and renders the table. The Dash side renders only the page shell and the game picker; the game list comes from `league.db`, which the app already has.
- **The join.** Each event is matched to the timeline row at the same game, period, and second. An event at a second where players change takes the timeline row for that second, which already follows the project's rule that the departing player has priority.
- **When the bucket can't be reached**, or a file fails to parse, the page says so in place of the table, and the rest of the site is unaffected.
- **The CSP.** `connect-src` gains the bucket's origin. Nothing else is loaded from off the site.
- **Styling** follows `DESIGN.md`. On a phone, the table scrolls inside its own box, as the other wide tables do (`feedback_phone_testing_webkit`). oiler checks it on the phone after the deploy.
- **A source line** under the table names the NHL as the source, says the site isn't affiliated with it, and links to the bucket's `README.md` for anyone who wants the files.
- **Firefox.** hyparquet uses plain `fetch` with a `Range` header, which avoids D109's DuckDB-Wasm concern. The human test checks Firefox and Safari on purpose.

### What keeps a bad file from being served

- The build checks game coverage and duplicate keys before writing.
- The publish refuses a season with fewer games than the published one.
- The manifest is written last, and set files are never overwritten.
- The viewer reads only paths the manifest names, under `sets/`, and checks each file's size against it.
- The viewer renders names and text with `textContent`, never as HTML, since the files are public and could in principle be replaced by anyone holding the write key.

### What this release doesn't do

- No play table on the game page: that's part 3, which reuses `plays.js`.
- No 2021 or 2022 play files, until those seasons are flattened.
- No NHL raw JSON in the bucket (D171).
- No change to the site's own data or its refresh.

### Order of work

Each step is one commit on `master` with the full test suite passing. mininet pulls `master` before every 05:00 run, so no commit changes what the daily run does until step 6.

1. `pipeline/play_files.py` and its tests. `fastparquet` is used through `uv run --with` by hand until step 6 (D174, D138). Not wired into anything.
2. `publish_plays` in `pipeline/publish_data.py`, behind a `--plays` flag, and the `data_store.py` additions, with tests. The daily run's command line doesn't pass `--plays`, so the service is unchanged.
3. oiler creates the bucket and extends the key, as "oiler's steps" lists. Claude gives the command that sets the CORS rule, which oiler runs on mininet.
4. Publish every season once by hand from mininet.
5. The `/plays` page, `plays.js`, the vendored reader, and the CSP change, with tests for the page's Python side. oiler approves a deploy.
6. Add `fastparquet` to `pyproject.toml` and `uv.lock`, and add `--plays` to a second `ExecStartPost` line. oiler runs `systemctl --user daemon-reload` on mininet. The next morning, confirm the viewer shows the previous night's games.

To roll back: remove the second `ExecStartPost` line, and mininet stops publishing play files. The viewer keeps reading the last set.

### Tests

- The build, from a synthetic season folder: the columns and types, `seconds_into_period` from "MM:SS", skater lists as integer lists, team abbreviations joined, a game missing its timeline fails the check, a repeated event fails it, and rows come out sorted by game.
- The publish: past seasons are copied, not re-uploaded; a season with fewer games is refused; the manifest is written last; three sets are kept.
- The page's Python side: the game picker lists a season's games from `league.db`.
- `plays.js` has no automated test; the project tests computations, not callbacks. The join rule it applies is the same as the build's coverage check, and the human test checks it against a known game.

### oiler's steps

These need the Fly account. Check the flags first with `fly storage create --help`.

1. Create the public bucket, owned by the organization, from a folder with no `fly.toml`, since inside the repository the command attaches the bucket to `nhl-browser`: `cd ~ && fly storage create --org personal --name nhl-play-data --public`. It prints credentials; they aren't needed, since mininet uses its existing key.
2. In the Tigris console (`fly storage dashboard`), edit the key `nhl-mini-write` and add `ReadWrite` on `nhl-play-data`.
3. On mininet, add `PLAY_BUCKET_NAME=nhl-play-data` to `~/.config/nhl/pipeline.env`.
4. Set the CORS rule in the Tigris dashboard, on `nhl-play-data`, with the values under "Storage". The write key can't: `PutBucketCors` with `nhl-mini-write` returned `AccessDenied` (2026-12-14).

## Human test

Claude runs steps 1 to 4. oiler runs steps 5 to 7.

1. From mininet, publish every season by hand. The bucket holds `manifest.json`, `README.md`, and one set with three files per season; each file's row count in the manifest matches a DuckDB count on the laptop.
2. From the laptop, with DuckDB and no key, query `plays.parquet` for 2026 by its public URL. It answers.
3. Run the app locally, open `/plays`, and pick game 2026020427. The event count matches the flattened CSV, a goal shows its scorer, assists, and the ten skaters on the ice, and the network panel shows range requests, not whole-file downloads.
4. Break it on purpose, locally: point the page at a bucket that doesn't exist. The page says the plays can't be loaded, and the rest of the site works.
5. oiler approves the deploy, then opens `/plays` on the live site in Firefox, Safari on the Mac, and on the phone. Each shows the same game the same way.
6. oiler checks one goal against the NHL's game center: scorer, assists, and strength match.
7. The morning after step 6 of "Order of work," with no deploy, the viewer lists the previous night's games.

Record each result under "Results."

## Results

### Step 3, the bucket, key, and CORS (2026-12-14)

- oiler created `nhl-play-data`, public and owned by the `personal` organization. Run from the repository, `fly storage create` attached it to `nhl-browser` and refused, since the app already has a bucket; run from the home folder, it worked.
- `nhl-mini-write` gained `ReadWrite` on the bucket; `PLAY_BUCKET_NAME` is in mininet's `pipeline.env`. The key can't set CORS (`AccessDenied`), so oiler set the rule in the Tigris dashboard.
- Checked from the laptop: a preflight from `https://app.nhldata.org` gets `Access-Control-Allow-Origin` for it, the allowed `Range` header, and the four exposed headers; one from `https://example.com` gets no allow-origin header.

### Human test

- **1. First publish (passed, 2026-12-14).** The first attempt crashed with exit 132 (DuckDB on mininet's CPU, see step 1, again). After the port, oiler published set `20261214T204820Z` from mininet: 2023, 2024, and 2025 with 1,312 games each, and 2026 with 530. The manifest lists 12 files with rows and games; 2026's plays are 168,806 rows in 2.9 MB. The manifest is served with `max-age=300`, the set files with `max-age=31536000, immutable` and `application/vnd.apache.parquet`, and `README.md` answers.
- **2. Query by public URL (passed, 2026-12-14).** From the laptop with DuckDB and no key, `plays.parquet` for 2026 at `https://nhl-play-data.t3.tigrisblob.io/sets/20261214T204820Z/2026/plays.parquet` returned 168,806 rows and 530 games; game 2026020427 has 3,900 timeline seconds and five goals with team abbreviations. A `Range` request returns `206 Partial Content`.
- **3. The page against the live bucket (passed, 2026-12-14, local).** See step 5 under "What the release changes."
- **5. Deploy (2026-12-14).** oiler approved; Fly release v44, built with `--no-cache` after a fresh mirror and sync. `app.nhldata.org/plays` sends the CSP with the bucket in `connect-src`. Headless Chrome on the live site: game 2026020427 loads 307 events in 7 requests (424 KB), the first goal shows Evans with the ten skaters and both goalies, and the only console error is the existing Bootstrap stylesheet. Firefox, Safari, and the phone are oiler's checks.
- **5 and 6, browsers and a goal (passed, 2026-12-14).** oiler opened `/plays?game=2026020427` in Firefox, Safari on the Mac, and on the phone, and checked a goal against the NHL's game center: all as expected.
- **7. The next morning, with no deploy (passed, 2026-12-15).** The 05:00 run published play set `20261215T104134Z` at 05:41: 2026 rebuilt with 535 games, and 2023 to 2025 copied from the previous set, each file answering at the public address. On the live site, the season bar read "Games through Dec 14, 2026", `/plays` listed the four Dec 14 games first, and VAN at SJS loaded 264 events. The latest Fly release was still v44.

## Close-out

- [x] Every file in this folder listed under "This folder" (the folder holds only this README), and the human test recorded under "Results"
- [x] The version added to `CHANGELOG.md`
- [x] The milestone's row and log entry added to `docs/history.md`
- [x] Part 2 marked done in the `ROADMAP.md` milestone, which stays open for part 3
- [x] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
