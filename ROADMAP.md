# Roadmap

Planned work, in order. When a milestone finishes, it moves to `docs/history.md`.

The project is past its first release: `docs/history.md` lists the releases through v3.10.0. This file holds only the work that's planned next.

- **Current milestone:** Inner Fenwick on the site (D207). Then the corrections rebuild, which waits for about two weeks of the re-check's log, until about 2027-01-02 (D195).
- **Order:** set by oiler on 2026-11-17 (Decision Queue D37 and D40). The season toggle ships on the current code layout, the code restructure follows as its own release, and the daily pipeline moves machines after that. The Dependabot fix, added at high priority on 2026-11-17, was folded into v3.1.0 the same day.

## Milestones

### Inner Fenwick on the site

**Added:** 2026-12-28 (D207)

**Problem:** Corsi and Fenwick count every attempt alike, though attempts from above the circles or the wide strips rarely score. A team's share of the unblocked 5v5 attempts from between the faceoff dots, at or below the top of the circles, predicted its future 5v5 goal share better than CF% or FF% over five seasons (`research/inner_fenwick/docs/2026-12-28-inner-fenwick-report.md`).

**Want:** Inner Fenwick on the site, labeled experimental until the April 2027 confirmation. To design first: team only, or skaters and lines too (a skater-level version hasn't been tested), which pages, and what the label says.

**Depends on:** nothing.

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

### Confirm inner Fenwick on 2026-27

**Added:** 2026-12-28 (D207)

**Want:** The confirmation run fixed in `research/inner_fenwick/docs/2026-12-28-inner-fenwick-confirmation.md`, and the full write-up of the study: whether inner Fenwick keeps its place on the site, drops the experimental label, or leaves.

**Depends on:** the end of the 2026-27 regular season, in April 2027.

---

### Scheduled and on-demand Edge refresh

**Added:** 2026-09-29

**Problem:** The Edge burst data (`data/<season>/generated/edge/player_bursts.csv`) behind SB/a60 and Max MPH is built by hand: `NHL_SEASON=<season> python pipeline/edge/fetch_skater_detail.py`, then `compute_burst_rates.py`. During the season the numbers go stale between manual runs.

**Want:**

- One command that refreshes Edge data for the active season, runnable on demand (for example, `python pipeline/orchestrator/runner.py "refresh edge"` or a standalone script).
- A monthly schedule (launchd, like the daily orchestrator), kept out of the daily run so about 800 Edge requests don't add a failure mode every morning.
- The same season guards as the daily run: read `NHL_SEASON`, require the season's `league.db` to exist (the skater list comes from it), and write a log to `data/<season>/logs/`.

**Depends on:** the season-toggle work (per-season burst loading in the browser).
