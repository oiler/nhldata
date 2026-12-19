# Roadmap

Planned work, in order. When a milestone finishes, it moves to `docs/history.md`.

The project is past its first release: `docs/history.md` lists the releases through v3.7.0. This file holds only the work that's planned next.

- **Current milestone:** Re-check recent games for corrections.
- **Order:** set by oiler on 2026-11-17 (Decision Queue D37 and D40). The season toggle ships on the current code layout, the code restructure follows as its own release, and the daily pipeline moves machines after that. The Dependabot fix, added at high priority on 2026-11-17, was folded into v3.1.0 the same day.

## Milestones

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

### Rebuild the games the NHL corrected

**Added:** 2026-12-19 (D185)

**Problem:** Most games' shot attempts, hits, and blocks are corrected after the daily run fetches them, and the site keeps the first version.

**Want:** The re-check replaces a changed game's raw files and deletes its derived files, so the next 05:00 run regenerates the game, rebuilds `league.db`, and publishes. `docs/versions/3.8.0/README.md`, "A later version: rebuild changed games," has the outline and what it needs: a lock against the daily run, a rule for a failed regeneration, and a ruling on changes limited to video links.

**Depends on:** about two weeks of v3.8.0's log.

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
