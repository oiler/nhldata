# Roadmap

Planned work, in order. When a milestone finishes, it moves to `docs/history.md`.

The project is past its first release: `docs/history.md` lists the releases through v3.9.0. This file holds only the work that's planned next.

- **Current milestone:** The position played, shift by shift (v3.10.0). Then the corrections rebuild, which waits for about two weeks of the re-check's log, until about 2027-01-02 (D195).
- **Order:** set by oiler on 2026-11-17 (Decision Queue D37 and D40). The season toggle ships on the current code layout, the code restructure follows as its own release, and the daily pipeline moves machines after that. The Dependabot fix, added at high priority on 2026-11-17, was folded into v3.1.0 the same day.

## Milestones

### The position played, shift by shift

**Added:** 2026-12-21 (D195)

**Problem:** A skater who plays out of position, such as Victor Hedman at forward since 2026-12-12 or Ian Moore in 21 games of 2025-26, is counted at his listed position. His lines and pairs, line number, quality of competition, and deployment score are wrong in those games. `BACKLOG.md`, "Detect a skater playing out of position in a game," has the measurements.

**Want:** The position each skater played on each 5v5 shift, from deployed starts (three forwards and two defensemen at a faceoff the coach chose) and from who he's on the ice with, since a skater can play both positions in one game. Everything that reads a position uses it, and the game page marks it. `docs/versions/3.9.0/README.md`, "Next," has the outline.

**Depends on:** deployed starts, shipped in v3.9.0.

**Found since (2026-12-22):** Hedman played forward again on 2026-12-17 and 2026-12-20 (game 2026020578: 3 of TBL's 12 DZ starts had three listed defensemen on the ice). In such a game the pair table credits each of those starts to all three pairs and no trio gets them, so the unit tables' DZ totals (5 for trios, 18 for pairs) don't match the team's 12. After this release, revisit whether the glossary should say that unit counts don't add up to a team's total, since units under 20 seconds together aren't listed (oiler, 2026-12-22).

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
