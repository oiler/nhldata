# Roadmap

Planned work, in order. When a milestone finishes, it moves to `docs/history.md`.

The project is past its first release: `docs/history.md` lists the releases through v3.4.4. This file holds only the work that's planned next.

- **Current milestone:** Keep the live site current, and publish the play data.
- **Order:** set by oiler on 2026-11-17 (Decision Queue D37 and D40). The season toggle ships on the current code layout, the code restructure follows as its own release, and the daily pipeline moves machines after that. The Dependabot fix, added at high priority on 2026-11-17, was folded into v3.1.0 the same day.

## Milestones

### Keep the live site current, and publish the play data

mininet publishes data to Fly's object storage (Tigris) after each daily run, and the live site and a play-by-play viewer read it from there. Since v3.5.0 (2026-12-14) the site's own data does this, so `app.nhldata.org` updates each morning without a deploy; since v3.6.0 (2026-12-15) the public play files and the `/plays` viewer do too. The play table on the game page is next.

- **Decided:**
  - D109 (2026-11-28): play data goes to Tigris as one Parquet file per season, read in the visitor's browser by a separate viewer and by the game page. D108, which would have shipped play CSVs in the image, is withdrawn.
  - D128 (2026-12-01): the site's own data files go to object storage too. mininet uploads them with a manifest after each successful run, and the app downloads a newer set when it sees one. Code deploys stay manual, with oiler's approval. A daily `fly deploy` from mininet was rejected, because mininet pulls `master` before each run and every push would ship unapproved.
  - D129 (2026-12-01): one milestone, with mininet doing the uploading for both. This replaces D109's upload from the laptop. D79 still holds: code deploys stay on the laptop.
  - D130 (2026-12-01): two buckets. A public one for the play files, and a private one for the site's databases, read by the app with its own key.
  - oiler moved this ahead of the correction re-check on 2026-11-30.
  - D167 to D173 (2026-12-14): part 2's design rulings. Timelines ship beside the plays, a per-game roster file names the players, the viewer is an app page that reads a public organization bucket (`nhl-play-data`) in the browser with hyparquet, the NHL's raw play log isn't republished, and mininet writes Parquet with fastparquet, with skaters as text (D174, which replaces D172 because DuckDB can't run on mininet's CPU). `docs/versions/3.6.0/README.md`.
- **Parts, each released on its own:**
  1. Done: v3.5.0, shipped 2026-12-14. The site's data files: a publish step on mininet, and the app's download and swap. `docs/versions/3.5.0/README.md`.
  2. Done: v3.6.0, shipped 2026-12-15. The per-season play files, published the same way, and the `/plays` viewer. `docs/versions/3.6.0/README.md`.
  3. The play table on the game page.
- **Constraints carried over:**
  - A dataless or partial data set must never be served. Today the sync script and the Dockerfile `RUN` guard enforce that for the image; the publish step and the app's download need the same checks, and the image keeps a baked copy so the app starts when storage can't be reached.
  - `build_league_db.py` deletes `league.db` and rebuilds it table by table. The publish step runs after the build finishes; a build that writes to a temporary file and replaces the old one would remove the window entirely. Source: orko-review finding `data/F-5` on the season-toggle spec.
  - The daily run builds only `league.db`. Edge bursts (`player_bursts.csv`), `edm.db`, and `goalies.db` are built by hand, so the published set carries whatever copies mininet holds.
  - The app loads the Edge burst file once at startup and caches it, so a data swap has to clear that cache.
- **Open points from D109:** settled by D170 (CORS), D174 (the Parquet writer), D173 (the browser reader, which avoids DuckDB-Wasm), and D171 (no raw play log).
- **Before part 2:** build the per-season Parquet files locally and browse them with DuckDB or Datasette, to settle which columns the viewer and the game page need.
  - **Started 2026-12-13** on the laptop's mirror (435 games of 2026-27). With DuckDB, the season's flattened plays are 139,000 rows in a 2.1 MB Parquet file (17 MB of CSVs), and the second-by-second timelines are 1.6 million rows in 2.4 MB (181 MB of CSVs); each converts in about a second. A full season should be about 6 to 8 MB per file, small enough for the viewer to download whole, which sidesteps D109's Firefox range-request concern.
  - **A combined view.** No generated file joins the two today; `corsi_for_game()` and `compute_competition.py` join them in memory only. Joining timelines to plays on game, period, and second gives one row per second with who was on the ice and any event in that second (a second with two events gets two rows); 304 of 307 events in game 2026020427 matched. This is likely the core of both the viewer and the game page's play table.
  - **Gotcha:** DuckDB's CSV reader parses the plays' `timeInPeriod` ("MM:SS") as a time of day ("MM:SS:00"). Read it as text.
  - **Timelines:** settled by D167; they ship as their own file.
  - **Storage constraint:** settled by D170: an organization-owned bucket, and the existing write key gains access to it.
- **Depends on:** nothing. mininet has run the daily pipeline since v3.3.0.

### Re-check recent games for corrections

A second run on mininet that fetches recent games again and finds the ones the NHL changed after the daily run took them. Moved from `BACKLOG.md` on 2026-11-23.

- **Decided (D82, 2026-11-23):** its own milestone, right after the move to mininet. The first version measures: it stores a checksum of each game's play-by-play, fetches games from the last few days again on a second timer, and logs which ones changed, before anything is rebuilt from them.
- **Depends on:** nothing. The move to mininet shipped as v3.3.0.
- **Evidence (2026-11-30):** at the v3.3.0 cutover the two machines had fetched 8 games at different times, hours or a day apart, and the later copies differed: hits and blocked shots credited to different players, shots on goal changed, and in one game an assist changed. `docs/versions/3.3.0/README.md`, "Cutover," lists them.

**Problem:** Our 5v5 goal counts occasionally differ by 1-2 goals from NHL.com official stats (e.g., LAK 5v5 GF: 113 vs NHL's 114 for 2025 season). The NHL likely makes post-game corrections to play-by-play data, but we only download each game once.

**Research findings (2026-03-15):**

- The public NHL API (`api-web.nhle.com`) has no changelog, no `Last-Modified` header, and no `updatedAt` field in the JSON response.
- HTTP ETags are request-time-based (not content-based), so they can't detect changes.
- The `gameState` transition from `FINAL` to `OFF` is the best proxy for "data is probably stable," but corrections may still happen after.
- Cache TTLs on completed games are only 3-5 seconds, suggesting the NHL expects clients to re-fetch and that data can change.
- No open-source library (Hockey-Scraper, chickenstats, nhl-api-py) implements automatic staleness detection.
- chickenstats maintains a 570-line manual corrections file (`_fixes.py`) for known NHL data errors spanning 2010-2025, confirming that errors are real and persistent.
- The commercial Sportradar NHL API has a "Daily Change Log" endpoint, but the free public API does not.

**Possible approaches:**

1. **Hash-and-compare** — Store a checksum of each game's play-by-play JSON at download time. Periodically re-fetch and flag games where the checksum changed.
2. **Scheduled re-download window** — Re-fetch play-by-play for games played within the last N days as part of the daily pipeline, since corrections are most likely shortly after games.
3. **Accept small discrepancies** — Document that our 5v5 data uses strict `1551` situation codes from a single point-in-time download and may differ slightly from NHL.com.

### Extend the goalie pipeline to 2026-27

**Added:** 2026-09-29

**Problem:** The goalie pipeline covers 2021-22 through 2025-26 only. `SEASONS = ("2021", ..., "2025")` is hard-coded in 10 modules under `research/goalies/` and in `pipeline/build_dbs/build_goalies_db.py`. Until it's extended, the browser shows "not yet available" for 2026-27 on `/goalies` and in the team page's goalie section.

**Decision needed first:** how to score an in-progress season against models fit on 2021–2025. The GSAx baseline, game difficulty, arena adjustments, and freeze pricing were all fit on the five completed seasons.

- **Score against the frozen baseline.** Keep the 2021–2025 fits fixed and apply them to 2026-27 games. Stable and comparable across the season, but the baseline drifts out of date as the league changes.
- **Refit including 2026-27.** Adds the new season to the pooled fits. Moves every historical number on each rebuild, and early-season samples are thin.

**Other work:**

- Replace the per-module `SEASONS` tuples with one shared definition so the next season is a one-line change.
- Decide whether goalies.db rebuilds join the daily orchestrator run or stay manual.
- Check the research honesty guardrails on `/goalie/<id>` against small in-season samples (for example, the freeze-percentile eligibility of `MIN_SAVES_FOR_PCT = 500` saves).

**Depends on:** the season-toggle work.

---

### Scheduled and on-demand Edge refresh

**Added:** 2026-09-29

**Problem:** The Edge burst data (`data/<season>/generated/edge/player_bursts.csv`) behind SB/a60 and Max MPH is built by hand: `NHL_SEASON=<season> python pipeline/edge/fetch_skater_detail.py`, then `compute_burst_rates.py`. During the season the numbers go stale between manual runs.

**Want:**

- One command that refreshes Edge data for the active season, runnable on demand (for example, `python pipeline/orchestrator/runner.py "refresh edge"` or a standalone script).
- A monthly schedule (launchd, like the daily orchestrator), kept out of the daily run so about 800 Edge requests don't add a failure mode every morning.
- The same season guards as the daily run: read `NHL_SEASON`, require the season's `league.db` to exist (the skater list comes from it), and write a log to `data/<season>/logs/`.

**Depends on:** the season-toggle work (per-season burst loading in the browser).
