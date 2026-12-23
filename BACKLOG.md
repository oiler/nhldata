# Backlog

Everything not promised yet. An item gains authority only when it moves into `ROADMAP.md`.

## Items

### Re-fetch 2025-26 once, to explain the one-goal gaps

- Some 2025-26 team 5v5 goal totals differ from NHL.com by one (LAK 113 against 114). The v3.8.0 measurement saw no goal added in 231 games of 2026-27, so a late correction may not be the cause. Fetching the closed season again into a scratch folder and comparing would settle it. Noted 2026-12-17.

### Lines and pairs: what comes after v3.7.0

- v3.7.0 (`docs/versions/3.7.0/`) took the two 2026-12-13 items on every 5v5 line and pairing in a game and their shot attempts. Left for later: a season view of a team's most-used units, and goals or expected goals per unit.

### Add SECURITY.md (soon)

The `PATHWAYS.md` trigger for it, a first internet-facing deployment, fired long ago, and v3.5.0 added bucket credentials on two machines. oiler asked on 2026-12-13 for it soon.

- **What it covers:** what's public (the site, the repository), what's private (the data bucket, the Anthropic key), where each secret lives (Fly secrets; `~/.config/nhl/pipeline.env` on mininet, mode 600), and how to rotate each key.
- **With it:** a security review before each release, using the `web-security` skill, as the pathway says.

### The CSP blocks the Bootstrap stylesheet on every page

- `browser/app.py` loads `dbc.themes.BOOTSTRAP` from cdn.jsdelivr.net, and the CSP's `style-src` allows only `'self'`, so production browsers block it and log an error on every page. The site's look comes from `assets/style.css`, so nothing visibly breaks.
- Either serve the Bootstrap CSS from `assets/` or drop it after checking which `dbc` components rely on it. Don't widen the CSP to a CDN.
- Found while testing `/plays` with the production headers (2026-12-14). Pre-existing.

### A front-end overhaul

- oiler plans one, and will fold in a phone review of the pages, starting with v3.7.0's lines-and-pairs tables on the game page (D178, 2026-12-17). Related items: the CSP blocking the Bootstrap stylesheet, and `/plays` following a game's season.

### Browser changes oiler asked for on 2026-12-19

- **Page title tags:** each page's `<title>` reads "NHL Data - 5v5 - Home," where "Home" is that page's title.
- **Nav order:** Home, Games, Teams, Skaters, Goalies, Plays, Notes. `_nav_links` in `browser/app.py` builds both the header row and the phone menu.
- **Home page text:** one `h2`, "NHL Data - 5v5 stats for every NHL game," replaces the "NHL Data" heading and the paragraph under it, including "Showing 2026-27."
- **Home page leaders:** remove wPPI+, and show tTOI% leaders for forwards and for defensemen instead.
- **Stat glossary:** collapsed by default, and opens when clicked. The skaters page's "Jump to glossary" link has to open it too.
- **Team page, game log:** the date, such as 2026-09-29, also links to the game page, as "View" does now.
- **Game page, player tables:** each player's name in the upper section links to the player page, as names in "5v5 lines and pairs" already do.
- **Games page, one team's games:** the filters pick a home team or an away team, but not every game one team played. Today that takes the team page's game log. Added 2026-12-22.

### `fetch_players` times out in most daily runs

- 51 of 2026-27's run logs, from 2026-10-01 to 2026-12-20, report a timeout, and `backfill_players` then finds anyone missing. The step's limit is 30 minutes (`pipeline/orchestrator/tools/generate.py`), so it may be most of the 05:00 run's 40 minutes. Find out what it fetches that the backfill doesn't, and drop or shorten it. Noted 2026-12-20.

### The team page scrolls sideways on a phone

- At 390 pixels, `/team/TBL` is 579 pixels wide, on the live site and locally. The game page and leaderboards scroll their tables in a box instead.
- Found while checking v3.10.0 (2026-12-23).

### Detect a skater playing out of position in a game

oiler raised this on 2026-12-16: Victor Hedman (TBL), a defenseman, has been playing forward. Positions come from each game's NHL roster (`build_lookups` in `compute_competition.py`), which still lists him as `D`.

- **The signal:** the share of a listed defenseman's `1551` time with two or more other listed defensemen on his side. For a listed forward, the share with one or no listed defensemen. Measured on the mirror for every skater-game with at least 5:00 at 5v5.
- **Hedman:** 0 to 3% through 2026-12-10, apart from 23% on 2026-11-08, then 98 to 100% on 2026-12-12, 12-13, and 12-15. TBL dressed 11 F and 7 D in those games, but also in most of his games on defense, so the dressed count doesn't show it.
- **Across the league:** 98.7% or more of listed defensemen's games each season are under 10%. At 90% or more: 6 games in 2026-27 (Hedman 3, Tyrel Bauer of WPG 3), and 24 in 2025-26, mostly Ian Moore of ANA, who has 21 games over 50%. The reverse, a listed forward playing defense, shows up once: Sam Lafferty of CHI on 2026-04-11.
- **Faceoff starts:** oiler's idea was to look at who starts after stoppages other than icings, when the coach picks freely. For Hedman it gives the same answer in all 28 games. All of 5v5 time is simpler and has more data, so use starts as a check for games in between.
- **Teammates look odd too:** on 2026-12-12, McDonagh (71%) and Cernak (65%) passed 50% only because Hedman was on the ice with them. Reclassify the highest share first and recompute, or set the cutoff near 80 to 90%.
- **What's wrong today in such a game:** on 2026-12-15 `units_5v5` gives Hedman six defense pairs and no forward trio, and leaves out the lines he played on. His line number is pair 4. The same listed position feeds quality of competition, deployment score, and the elite models.
- **Likely fix:** set the position per game where `compute_competition.py` reads it, so everything downstream follows, and show on the page that he played forward. Then rescore the affected games.
- **Questions for the design:** the cutoff; what a minimum of 5v5 time should be; how a season view should treat a player with games at both positions.

### Trim the empty overtime seconds from timelines

- After an overtime winner, the timeline keeps counting to 5:00 with situation code `0000`, including the goal's own second. `docs/data-limitations.md` has the detail.
- The fix: end the overtime period at the game's last second in `pipeline/timelines/generate_timeline.py`, then rebuild. Check that no stat reads the padded seconds first.
- Found while building the `/plays` viewer (v3.6.0, 2026-12-14).

### `/plays` follows a game's season

- `/plays?game=<id>` selects the game only when it's in the season chosen in the season bar, so a link from a 2025-26 game page while 2026-27 is selected opens with no game picked. The game id carries its season, so `/plays` could switch the season bar to it.
- Found in v3.6.1 (2026-12-15).

### Flattened plays for 2021-22 and 2022-23

- `data/2021/` and `data/2022/` have timelines but no `generated/flatplays/`: those seasons were backfilled without the flattening step. v3.6.0 publishes play files for 2023 onward only.
- The fix: run `pipeline/flatten_plays.py` for each season on mininet (D76), then publish both seasons' play files by hand.
- Found while designing v3.6.0 (2026-12-14).

### Idea notes

- **Shooters:** off-wing and handedness effects on shot quality. A research direction. `research/shooters/docs/2026-05-10-shooters.md`
- **Lines:** forward roles (driver, shooter, complementer) and defense-pair shots against per 60, weighted by zone starts. `docs/context/ideas/lines.md`
- **Timeline viewer:** a read-only, row-by-row tool for browsing timeline data. `docs/context/ideas/timelines.md`

---

### Pipeline follow-ups from the 2026-11-17 catch-up fix

- `pipeline/orchestrator/tools/fetch.py` accepts a `season` argument and ignores it. The fetcher reads `NHL_SEASON` from the environment.
- `download_shifts_only` in `pipeline/nhlgame.py` still stops a range at the first game without shifts. The full-download loop no longer does.
- A game whose shift reports never become available is fetched again every morning. No 2026-27 game is in that state.
- The manual backfill left two things unchecked: `points_5v5` covers 319 of 325 games (six games with no 5v5 goals is plausible), and `elite_defensemen` held 2 rows against 40 `elite_forwards`.

---

### Found during the v3.2.0 restructure

- `fetch_players` times out in the daily run (2026-11-20 and 2026-11-22 logs, before and after the move). `backfill_players` recovers the new players, so no data is lost, but the step never finishes.
- A deploy check that loads a season. `/healthz` passed while Fly release v31 read no data. A post-deploy check, or a readiness field in `/healthz`, would catch that class of failure.

---

### Browser ideas not built in v3.4

- Group the player page's 25 summary tiles (usage, production, deployment, events, shot attempts) and show each tile's glossary definition on hover, as the column headers do.
- Link the Elites page (`/elites`), which nothing links to. Decide first whether it's hidden on purpose.
- A play-by-play table on the game page. D109 (accepted 2026-11-28) puts it in the `ROADMAP.md` milestone "Keep the live site current, and publish the play data," as part 3: the page reads the play data from object storage, not from the image. D108 is withdrawn.
- Test on a phone before deploying: Decision Queue D110. Playwright's WebKit browser, about a 100 MB download, would let Claude check iPhone layout locally.

---

### Found during v3.4.0

- A deploy can ship stale data. Fly release v34 (2026-11-27) served the previous 2026 `league.db` although `runtime_data/` held a newer one; `fly deploy --remote-only --no-cache` fixed it in v35. Either deploy with `--no-cache` every time, or check after each deploy that the live "Games through" date matches the synced `league.db`. Either touches the deploy process, so it needs oiler's approval.

---

### A notification the runner sends itself

- Today the agent sends the run's notification through `send_notification`, a macOS desktop notification. When the agent can't start, nothing is sent, so a failed run looks like a quiet one. On mininet the tool does nothing.
- Wanted: the runner sends one message per run with the result, and systemd sends one when the job fails. ntfy.sh is reachable from mininet and needs no account.
- oiler deferred this on 2026-11-23 (Decision Queue D78): the run log on mininet is enough while the project is being worked on daily. Until it's built, `pipeline/mirror-data.sh` warns when mininet has no run log for today.
- The current tool also builds an `osascript` command from the agent's text without escaping it. Replace it; don't port it.

---

### mininet follow-ups

mininet is the Mac mini (Macmini4,1, Ubuntu 24.04) that the daily pipeline is moving to. Found while checking the machine on 2026-11-22 and 2026-11-23.

- **Run the disk's full surface test.** No SMART self-test has ever run on its drive, the original 2010 Toshiba MK3255GSXF. `sudo smartctl -t long /dev/sda` takes about 2.5 hours in the background, and `sudo smartctl -l selftest /dev/sda` shows the result. The drive passed its health check with no reallocated or pending sectors.
- **Recheck `Load_Cycle_Count`.** It read 3,848,578 on 2026-11-23, about six times the usual rating for a laptop drive. `hdparm -B 254` turns off the aggressive head parking that causes it. A day or more after that change, confirm the count has stopped climbing.
- **Build `league.db` into a temporary file and rename it.** `build_league_db.py` deletes `league.db` and writes it table by table, so a build that's killed leaves a partial file. From 2026-12-11 to 12-13 the orchestrator's 300-second limit killed it every morning, and the file lacked `player_metrics` and `constants`. The limit is now 1800 seconds; a rename at the end would remove the partial-file window entirely. `ROADMAP.md` lists this as a constraint on the current milestone. Found during v3.5.0.
- **Make the runner fail when a step fails.** On those three mornings the agent reported the timed-out build in its summary, but the service exited 0, so `mirror-data.sh` gave no warning. Found during v3.5.0.
- **Power loss needs a person.** The mini doesn't turn itself back on after a power cut; someone has to press the button. oiler is putting it on a battery backup. Until the run's notification covers a run that never started, a power cut shows up only as silence.

---

### NHL EDGE Skating & Tracking Data

**Opportunity:** The free public NHL API exposes player-level EDGE tracking data (speed bursts, skating distance, zone time, shot speed) that we could incorporate into player profiles and team analysis.

**Status (2026-11-17):** speed bursts shipped in May 2026 (`pipeline/edge/`, SB/a60 and Max MPH in the browser; plan in `docs/plans/2026-05-04-edge-player-data-and-burst-per-60.md`). The other endpoints below are unused.

**Research findings (2026-03-15):**

- Endpoints live at `api-web.nhle.com/v1/edge/{endpoint}/{playerId}/{season}/{gameType}`
- Parameters: `playerId`, `season` (e.g., `20252026`), `gameType` (`2` = regular season, `3` = playoffs)
- Originally built for NHL broadcast graphics — may be less stable than core stats endpoints
- `nhl-api-py` (which we already use) has a dedicated `client.edge.*` module wrapping these

**Available skater endpoints:**

| Endpoint | Data |
|----------|------|
| `skater-skating-speed-detail` | Top 10 speeds, max speed, burst counts (22+ mph, 20-22 mph, 18-20 mph) |
| `skater-skating-distance-detail` | Skating distance per game/period |
| `skater-zone-time` | Time spent in offensive/defensive/neutral zones |
| `skater-shot-speed-detail` | Shot velocity data |
| `skater-shot-location-detail` | Shot location data |
| `skater-detail` | General EDGE overview for a player |

**Also available:** Team-level rollups (`team-skating-speed-detail`, etc.), top-10 leaderboards (`skater-speed-top-10`, etc.), and goalie tracking data.

**Possible uses:**

1. **Player profiles** — Add speed/burst stats to the player page in the browser
2. **Team averages** — Aggregate skating metrics on the teams leaderboard
3. **PPI correlation** — Explore relationship between physical size (PPI) and skating speed/deployment

**References:**
- [NHL EDGE endpoints discovery (Issue #69)](https://github.com/Zmalski/NHL-API-Reference/issues/69)
- [nhl-api-py EDGE module](https://github.com/coreyjs/nhl-api-py)
- [Zmalski/NHL-API-Reference](https://github.com/Zmalski/NHL-API-Reference)

---

### Historical Season Replay for Elite Changelog

**Opportunity:** Once the 2025-26 season is complete, replay the full season day-by-day to retroactively populate the elite changelog and stress-test the pipeline.

**Concept:** Download the complete season's data from the NHL API, then simulate the nightly build process incrementally — day 1 processes only games from opening night, day 2 adds the next day's games, and so on through the final game. Each simulated day rebuilds the league DB and diffs the elite sets, appending any additions, removals, or type changes to `elite_changelog.csv`.

**Value:**

1. **Full elite changelog** — Produces a complete history of when players entered and exited elite status throughout the season, useful for understanding how the model responds to real data over time
2. **Pipeline regression testing** — Running 180+ sequential builds against real data is likely to surface edge cases and bugs that synthetic tests miss (traded players mid-season, injury absences dropping below GP thresholds, late-season threshold crossings)
3. **Model tuning** — The changelog would reveal how volatile the elite thresholds are — if players are churning in and out daily, the thresholds may need adjustment

**Implementation sketch:**

- Collect full-season play-by-play, shifts, boxscores, and timelines
- Write a replay script that filters data by game date, copies the subset into the working directories, and runs `build_league_db.py` for each day
- The existing `_read_old_elites` / `_log_elite_changes` machinery handles the diffing automatically
- Output: a single `elite_changelog.csv` spanning the entire season
