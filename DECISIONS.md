# Decisions

The project's rulings, one entry each. Controlling: `AGENTS.md` names this file.

**This file is append-only.** Add a new entry at the end; never rewrite an old one. To reverse or narrow a decision, add an entry that names the one it replaces. The only change allowed to an old entry is one appended line that points forward, such as `- **Replaced:** by D129, in part`.

- **Numbers.** Entries keep the number the decision has in oiler's Decision Queue (D1, D2, ...), so a release record that cites "D128" finds it here. The scaffold's `DEC` prefix isn't used, because the queue's numbers came first.
- **Where decisions are made.** oiler answers in the Decision Queue or in chat. When an nhl decision is answered, the session that raised it appends the ruling here in the same change as the work it governs.
- **What's here.** Started 2026-12-13 with the 22 decisions the project's documents cite. Earlier queue entries that nothing cites weren't copied.

## Entries

### D36 (2026-11-17): The morning job's connection failures

- **Ruling:** Deferred. The job moves to an always-on Linux machine after the code restructure, instead of retrying inside the run.
- **Why:** The failures came from the laptop sleeping at 08:00; a machine that's always on removes the cause.
- **Replaced:** by D75 to D81, the move to mininet.

### D37 (2026-11-17): Order of the docs migration, season toggle, and code restructure

- **Ruling:** The docs migration first, then the season toggle as v3.1.0 on the current code layout, then the code restructure as its own release with no behavior change.
- **Why:** The season-toggle plan was reviewed against the current paths, and the deployed site couldn't show 2026-27 until the toggle shipped.

### D40 (2026-11-17): What goes in ROADMAP.md and what goes in BACKLOG.md

- **Ruling:** Sequenced, committed work goes in `ROADMAP.md`. `docs/opportunities.md` and `docs/ideas/` fold into `BACKLOG.md`, the one not-promised list. The code restructure goes on the roadmap after the season toggle.
- **Why:** The scaffold treats `ROADMAP.md` as controlling and `BACKLOG.md` as not promised.

### D50 (2026-11-17): Trunk-based development

- **Ruling:** Work one change at a time on `master`. Claude commits and pushes each change once its tests pass, and pauses for oiler's approval before every Fly deploy.
- **Why:** oiler's answer, replacing the recommended per-task commits on a feature branch: keep things clean, one thing at a time.

### D57 (2026-11-19): The browser keeps its own data-path lookup

- **Ruling:** `browser/runtime_paths.py` keeps its own root lookup, gated behind local mode, instead of importing `pipeline.paths`. A test checks that the root it finds holds `pyproject.toml`.
- **Why:** Dependencies then run one way, pipeline to browser, and the image can't fail on a missing pipeline import.
- **Replaces:** D55.

### D75 (2026-11-22): The always-on machine

- **Ruling:** mininet, a Mac mini at home running Ubuntu, reached over Tailscale, runs the daily pipeline.
- **Why:** A home address avoids nhl.com refusing data-centre requests, at no monthly cost.

### D76 (2026-11-23): Who writes which data

- **Ruling:** mininet is the only writer of every `data/<season>/` folder, for all seasons. The laptop keeps a read-only mirror, pulled with `pipeline/mirror-data.sh`, and is the only writer of `data/generated/`, which it pushes back. Laptop work that needs to write season data points `NHL_DATA_DIR` at a scratch copy.
- **Why:** One rule that never changes at a season rollover, and two copies of every file.

### D77 (2026-11-23): How the daily run is scheduled, and how code reaches mininet

- **Ruling:** A systemd timer with catch-up. Each run pulls `master`, runs `uv sync`, then the runner. Settings come from one environment file outside the repository, `~/.config/nhl/pipeline.env`.
- **Why:** A timer runs a missed job after a restart, keeps output in the journal, and can trigger a failure hook. Pulling before each run keeps the rule that whatever is on `master` runs next.
- **Replaced:** in part by D81, the run time.

### D78 (2026-11-23): How oiler hears about each run

- **Ruling:** Backlogged. The run's log on mininet is enough for now; a notification sent by the runner itself is in `BACKLOG.md`.
- **Why:** oiler's answer: as long as the information is on mininet, notifications can wait.

### D79 (2026-11-23): Code deploys stay on the laptop

- **Ruling:** The move to mininet moves only the pipeline. Fly deploys stay on the laptop, by hand, with oiler's approval.
- **Why:** One change at a time; an unattended deploy took the site down in July 2026.

### D80 (2026-11-23): numpy stays below 2.4

- **Ruling:** Use mininet and pin numpy to the 2.3 series in `pyproject.toml`.
- **Why:** mininet's Core 2 Duo lacks SSE4.2 and POPCNT, and numpy 2.4 refuses to import there.

### D81 (2026-11-23): The daily run starts at 05:00 Eastern

- **Ruling:** 05:00 Eastern.
- **Why:** After the latest games end (about 01:30) and mininet's 04:00 restart window, before its 06:00 to 07:00 update window.
- **Replaces:** D77's 08:00, in part.

### D82 (2026-11-23): A second run that re-checks recent games

- **Ruling:** Its own roadmap milestone, after the move to mininet. The first version stores a checksum of each game's play-by-play, fetches recent games again on a second timer, and logs which ones changed before anything is rebuilt.
- **Why:** The move stays a pure move, and nobody has measured how often the NHL corrects a finished game.
- **Replaced:** by D183, in part: the re-check covers boxscores and shifts too.

### D83 (2026-11-24): Python 3.12 on mininet

- **Ruling:** Accept one stored value in 13,571 moving by 0.0001, and run the pipeline on Python 3.12.
- **Why:** The 3.12 value is the more accurate one, and the image and CI already run 3.12.

### D108 (2026-11-27): Play-by-play CSVs in the deploy image

- **Ruling:** Withdrawn before it was built.
- **Replaced:** by D109.

### D109 (2026-11-28): Play data in object storage

- **Ruling:** Play-by-play goes to a public Tigris bucket as one Parquet file per season, read in the visitor's browser by a separate viewer and by the game page. Planned as a roadmap milestone after the mininet cutover; the first step is building the Parquet files locally and browsing them with DuckDB.
- **Why:** About 1,700 CSVs become a few MB, the image doesn't grow, and the viewer needs no server.
- **Replaces:** D108.
- **Replaced:** in part by D129, which moves the upload from the laptop to mininet.

### D110 (2026-11-28): Testing on a phone before a deploy

- **Ruling:** Run the local app over Tailscale or the home Wi-Fi and open it on the phone, never with `debug=True` while it listens on the network. Revisit a Fly staging app if a deploy-only problem recurs.
- **Why:** Free and immediate; Chrome at phone width can't reproduce WebKit.

### D128 (2026-12-01): How the live site stays current

- **Ruling:** mininet publishes the site's data files to Fly's object storage (Tigris) after each successful run, with a manifest, and the app downloads a newer set when it sees one. Code deploys stay manual, with oiler's approval.
- **Why:** A daily `fly deploy` from mininet would ship every push to `master` unapproved, because mininet pulls `master` before each run.

### D129 (2026-12-01): Play data and site data in one milestone

- **Ruling:** One milestone, with mininet uploading both, in three parts that ship on their own: the site's data files, the per-season play files and their viewer, and the play table on the game page.
- **Why:** One bucket setup, one write key, one publish step with one set of checks.

### D130 (2026-12-01): Two buckets

- **Ruling:** A public bucket for the play files and a private one for the site's databases, read by the app with its own key.
- **Why:** A public bucket would let anyone download the whole database in one request.

### D138 (2026-12-13): When boto3 joins the daily run's packages

- **Ruling:** boto3 goes into `pyproject.toml` and `uv.lock` in v3.5.0 step 6's commit, with the publish step, not in step 2.
- **Why:** Locking boto3 moves `python-dateutil` from 4.0.0 to 2.9.0.post0, and nothing was to change the daily run before step 6.

### D139 (2026-12-13): boto3 stays in the app

- **Ruling:** Keep boto3 in the app image and watch Fly's memory after the deploy.
- **Why:** It adds about 80 MB across two workers, and the machine still had about 200 MB available.

### D167 (2026-12-14): Timelines ship with the play files

- **Ruling:** Each season's second-by-second timelines go to the public bucket beside its play-by-play, as their own Parquet file, with each side's skaters as a list of player IDs.
- **Why:** About 7 MB a full season; the viewer can show who was on the ice for every play, and reads only one game's rows.
- **Adds to:** D109, which covered play-by-play only.

### D168 (2026-12-14): Play file columns

- **Ruling:** The play file keeps the NHL's own fields under snake_case names, without the highlight-clip URLs, French fields, or running totals. The event team's abbreviation is joined in. Player names aren't: a per-game roster file, from the play log's `rosterSpots`, names every player ID in both files.
- **Why:** Ten name columns would repeat the roster, and sweater numbers change by game.

### D169 (2026-12-14): The play viewer is a page in the app

- **Ruling:** The viewer is a Dash page, `/plays`, whose JavaScript reads the Parquet files from the public bucket in the visitor's browser. Part 3 reuses its reader.
- **Why:** A static page uploaded by mininet would ship viewer code on every push without approval, the reason D128 rejected a daily deploy.

### D170 (2026-12-14): The public play bucket

- **Ruling:** An organization-owned public bucket, `nhl-play-data`. CORS allows `GET` and `HEAD` from `https://app.nhldata.org` and `http://localhost:8050`, allows the `Range` header, and exposes `Content-Length`, `Content-Range`, `Accept-Ranges`, and `ETag`. mininet writes with the existing `nhl-mini-write` key, given `ReadWrite` on this bucket. Files go in set folders that are never overwritten, under a manifest written last.
- **Why:** Fly attaches one bucket per app, and `nhl-browser` has `nhl-site-data`. A second key would sit in the same file on the same machine. A file replaced during a browser's range reads would mix two versions.

### D171 (2026-12-14): The NHL's raw play log isn't republished

- **Ruling:** The public bucket carries only the project's derived tables, with no NHL media URLs, and the viewer and the bucket's README name the NHL as the source and say the site isn't affiliated with it.
- **Why:** No published terms cover `api-web.nhle.com`; NHL.com's terms govern "NHL Content." Publishing only derived tables lowers the exposure without removing it, and the raw log is one API call away for anyone.
- **Settles:** D109's open point on republishing the raw play log in bulk.

### D172 (2026-12-14): The Parquet writer

- **Ruling:** mininet writes the play files with the `duckdb` Python package, pinned in `pyproject.toml` and `uv.lock`, added in the commit that wires the play publish into the service.
- **Why:** `uvx` would download an unlocked version during the 05:00 run. Same timing as D138.

### D173 (2026-12-14): The browser's Parquet reader

- **Ruling:** The viewer reads Parquet with hyparquet, pinned and served from `browser/assets/`, not a CDN.
- **Why:** The viewer filters one game and joins it to the roster, which needs no SQL engine. DuckDB-Wasm downloads several MB first and has the Firefox range-request concern D109 noted.

### D174 (2026-12-14): fastparquet writes the play files, skaters as text

- **Ruling:** mininet writes the play files with fastparquet 2026.11.0, 20 games at a time, pinned in `pyproject.toml` in the commit that wires the play publish into the service. Each side's skaters ship as `|`-joined text, such as `"8477493|8477495|8477933"`, the form the timeline CSVs use.
- **Why:** mininet's Core 2 Duo lacks SSE4.2 and POPCNT (as in D80). duckdb 2.0.1 and pyarrow 26.0.1 crashed there with an illegal instruction, and every Polars runtime is built to need both features; fastparquet runs. It can't write list columns. A season's timelines measured 7.2 MB, 7.5 seconds on the laptop, and 254 MB of memory, and hyparquet (D173) reads them.
- **Replaces:** D172, and D167's list of player IDs.

### D175 (2026-12-15): No play table on the game page

- **Ruling:** Part 3 of "Keep the live site current, and publish the play data" isn't built. The game page's "Plays" link (v3.6.1) is the way to a game's play-by-play, and the milestone closes with parts 1 and 2.
- **Why:** The link reaches the full viewer in one click; a second copy of the viewer on the game page would add upkeep and length for little gain.
- **Replaces:** the third part of D129.

### D176 (2026-12-15): Lines and pairs go ahead of the corrections re-check

- **Ruling:** A new milestone, "Lines and pairs in a game" (v3.7.0), comes next on the roadmap, ahead of "Re-check recent games for corrections."
- **Why:** oiler's call on 2026-12-15. It's self-contained and builds on data already trusted; a later correction shifts a unit's attempts as it shifts players' numbers today.
- **Changes:** the order set by D82.

### D177 (2026-12-15): How lines and pairs are found and shown

- **Ruling:** For each game, every 5v5 forward trio and defense pair that played at least one unbroken 20-second `1551` stretch together, stored in a new `league.db` table, `units_5v5`, built in the same pass as `onice_5v5`. Seconds with four forwards or three defensemen credit every trio or pair within them. Each unit carries its time together, stretches, longest stretch, and 5v5 shot attempts for and against while every member was on the ice. The game page shows them per team with CF%, and CF/60 and CA/60 left blank under 2:00 together. `docs/versions/3.7.0/README.md` is the design.
- **Why:** A minimum unbroken stretch separates real units from line-change noise better than a total-time minimum (measured 2026-12-13). Building next to `onice_5v5` keeps unit and player numbers consistent, and `league.db` reaches the site without a deploy.

### D178 (2026-12-17): The corrections re-check stays next

- **Ruling:** "Re-check recent games for corrections" is the next milestone. Detecting a skater playing out of position stays in `BACKLOG.md`. oiler's phone review of the new game-page tables folds into a later front-end overhaul, so v3.7.0 closes without it.
- **Why:** oiler's call on 2026-12-17.

### D181 (2026-12-19): When the corrections re-check runs, and how far back

- **Ruling:** 16:00 daily on mininet, re-checking every game played in the last 7 days. Tune the window from the log after about three weeks.
- **Why:** 157 of 206 games fetched the morning after they were played changed later, against 4 of 22 fetched two or more days after (measured 2026-12-17). 16:00 is clear of the 05:00 run, the 04:00 restart, and the 06:00 updates.

### D182 (2026-12-19): What counts as a correction

- **Ruling:** A different SHA-256 of the canonical JSON (keys sorted, no whitespace), with a shift file's `source` block left out. Video-link changes count. The log says what kind of change each one was.
- **Why:** The raw response is never stored, and no field in the API feeds changes on every fetch. A shift file's `source` holds its fetch time.

### D183 (2026-12-19): Which feeds the re-check covers

- **Ruling:** Play-by-play, boxscores, and shifts. Not landing.
- **Why:** Boxscores changed alone in 5 of 231 games, and a shift report changed in 1 of 70. No derived file reads landing.
- **Replaces:** D82's play-by-play only.

### D184 (2026-12-19): Where the re-check's results live

- **Ruling:** Checksums, the change log, and a copy of each changed file go in `data/<season>/recheck/`, with a run log in `data/<season>/logs/recheck/`. `pipeline/mirror-data.sh` prints the latest summary line.
- **Why:** The mirror already brings the season folders to the laptop. The copies, roughly 150 to 200 MB a season, let a change be inspected or rebuilt from.

### D185 (2026-12-19): Changed games get rebuilt in the next release

- **Ruling:** The release after v3.8.0 rebuilds changed games automatically, once the re-check has logged about two weeks. It replaces a changed game's raw files and deletes its derived files, so the 05:00 run regenerates it.
- **Why:** 68% of the sampled games changed after the daily fetch, nearly all in shot attempts, hits, and blocks, so those numbers are a day-one snapshot until something rebuilds them.

### D194 (2026-12-21): Deployed starts

- **Ruling:** A new 5v5 stat, "deployed starts": the faceoffs a skater was on the ice for at `1551`, as OZ, NZ, and DZ counts from his team's side, with no share. The team that iced doesn't count the faceoff that follows (NHL Rule 81.1); the other team does. Faceoffs at a period's start and after a goal count, as NZ. The rule's exceptions aren't modeled. `docs/versions/3.9.0/README.md` is the design.
- **Why:** oiler's answers in chat on 2026-12-21. Counting only faceoffs where the coach chose the players makes the stat a signal of how a skater is used, and the name keeps it apart from zone starts that count icings.

### D195 (2026-12-21): Deployed starts and the position fix go first

- **Ruling:** v3.9.0, deployed starts, then v3.10.0, the position played shift by shift, then "Rebuild the games the NHL corrected," then the browser changes from 2026-12-19.
- **Why:** The rebuild waits for about two weeks of the re-check's log anyway, and the position fix corrects numbers that are wrong on the site now.
- **Changes:** the order in `ROADMAP.md`, where the rebuild was the current milestone.

### D197 (2026-12-22): When a skater played out of position on a shift

- **Ruling:** A shift (a skater's unbroken stretch on the ice within a period) flips to the other position when at least 75% of its `1551` seconds have a lineup that's odd for him (three defensemen counting him at D, or one or none at F), or when a listed defenseman took a faceoff in it. A shift with no `1551` second keeps the listed position. A skater qualifies when his flipped shifts hold at least 2:00 of `1551` time in the game. Candidates are applied highest share of odd seconds first, recounting after each. `docs/versions/3.10.0/README.md` is the design.
- **Why:** oiler accepted the recommendation, 2026-12-22. Measured on the mirror: 51 skater-games over 2025-26 and 2026-27, all plausible; a game-share cutoff alone flags teammates and misses partial games, and a 1:00 minimum triples the count with noise.

### D198 (2026-12-22): The position is decided per shift

- **Ruling:** Each shift is decided on its own seconds. Deployed starts are the release's check, not an input.
- **Why:** oiler accepted the recommendation, 2026-12-22. The lineup at a deployed start agreed with the shift's seconds in 317 of 318 flagged shifts that held one, and about half of the shifts hold none.

### D199 (2026-12-22): Game position and season position

- **Ruling:** A skater's game position is the one with most of his 5v5 seconds in the game; line number and deployment score are for that position, from its seconds. Lines and pairs and quality of competition read the position at each second. His season position is the one with most of his 5v5 seconds over the games selected, and the player page shows the split. The elite models and wPPI take each game at its game position.
- **Why:** oiler accepted the recommendation, 2026-12-22. A deployment score that mixes the forward and defense formulas has no meaning, and two rows per skater would split small samples.

### D200 (2026-12-22): Where the position is stored and shown

- **Ruling:** `compute_competition.py` writes `generated/positions/<gameId>.csv`, the stretches away from the listed position. The competition `position` becomes the game position, with new `listed_position`, `fwd_seconds`, and `def_seconds`. `league.db` gains `positions_5v5`, and `units_5v5` uses the position at each second. The game page shows a skater in his game position's table with his time at each; the player page shows the season position and split; the skaters, team, teams, and home pages use the season position; the glossary gains "Position played."
- **Why:** oiler accepted the recommendation, 2026-12-22. Changing what `position` means makes the elite models, wPPI, and the game page follow without edits.

### D201 (2026-12-22): The rescore

- **Ruling:** oiler rescores all of 2025-26 and 2026-27 on mininet the day the pipeline change lands, before the next 05:00 run: `compute_competition.py` over the season, `build_league_db.py`, then a publish. 2024-25 and earlier keep listed positions until their next rebuild, noted in `docs/data-limitations.md`.
- **Why:** oiler accepted the recommendation, 2026-12-22. A flip changes both teams' numbers in the game and the elite models are season-wide, so a whole season is one command with no list of games to get wrong.

### D204 (2026-12-23): D/F on the skaters leaderboard

- **Ruling:** The skaters leaderboard's "Pos" shows "D/F" or "F/D", majority position first, for a player with at least 10% of his 5v5 seconds at the other position over the games selected. Display only: DPS+ and the player page's rankings keep the majority position (D199). The team page splits players into forward and defense tables and keeps them there.
- **Why:** oiler, after the v3.10.0 human test, 2026-12-23. A single "D" hid that Hedman (20% at forward), Bauer (24%), and Moore in 2025-26 (25%) also played forward; 10% leaves out skaters like Kempe (1% at defense).

### D207 (2026-12-28): Inner Fenwick goes on the site now; the full analysis in April

- **Ruling:** Inner Fenwick, between the faceoff dots (an unblocked 5v5 attempt from the offensive zone with `|x| >= 54` and `|y| <= 22`), goes on the site now as a labeled experimental stat. The 2026-27 confirmation run and the full write-up follow when the regular season ends, in April 2027. The definitions that run tests are fixed now: between the dots primary, the pre-registered one (at or below the top of the circles, any width) secondary (`research/inner_fenwick/docs/2026-12-28-inner-fenwick-confirmation.md`). The stat goes ahead of the corrections rebuild, which waits for the re-check's log until about 2027-01-02.
- **Why:** oiler's answer in the Decision Queue, 2026-12-28: "can we queue to add the new stat now and then write up the full analysis in april?" Between the dots is the definition the recommendation named; over 160 team-seasons it predicted future 5v5 goal share at r 0.656, against 0.576 for FF%, but it was chosen after the pre-registered result, so April's run confirms it.
- **Changes:** the order in `ROADMAP.md`.

### D208 (2026-12-29): The inner Fenwick stats' names

- **Ruling:** InF, InA, and InF%: on-ice inner Fenwick for, against, and share; InF/60 and InA/60 for the rates. The glossary calls them "Inner Fenwick for, against, and share."
- **Why:** oiler accepted the recommendation, 2026-12-29. On the site a leading "i" means a skater's own numbers (iSA/60, iTOI%), and other sites use iFF for a player's own Fenwick, so iFf would read as the attempts he took.
