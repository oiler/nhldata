# History

Finished milestones, and a dated log of what happened along the way. `ROADMAP.md` holds the planned work. When a milestone finishes, add its row to "Finished milestones" and an entry to "Log."

## Finished milestones

| Milestone | Version | Done | Release folder |
|---|---|---|---|
| Player page stat expansion | 2.2.0 | 2026-06-18 | `docs/versions/2.2.0/` |
| Skater shot stats (iSA/60 and P/100iSA) | 2.3.0 | 2026-06-22 | `docs/versions/2.3.0/` |
| Goalies in the browser | 3.0.0 | 2026-07-19 | `docs/versions/3.0.0/` |
| Season toggle | 3.1.0 | 2026-11-18 | `docs/versions/3.1.0/` |
| Default to 2026-27 | 3.1.1 | 2026-11-18 | `docs/versions/3.1.1/` |
| Glossary entries | 3.1.2 | 2026-11-18 | `docs/versions/3.1.2/` |
| Restructure the code into browser, pipeline, and research | 3.2.0 | 2026-11-22 | `docs/versions/3.2.0/` |
| Browser improvements: data date, header definitions, polish | 3.4.0 | 2026-11-27 | `docs/versions/3.4.0/` |
| Current-season home page and query-string fix | 3.4.1 | 2026-11-27 | `docs/versions/3.4.1/` |
| Phone menu | 3.4.2 | 2026-11-27 | `docs/versions/3.4.2/` |
| Phone fixes for the open menu and the game page | 3.4.3 | 2026-11-27 | `docs/versions/3.4.3/` |
| The wordmark links home | 3.4.4 | 2026-11-27 | `docs/versions/3.4.4/` |
| Move the daily pipeline to mininet | 3.3.0 | 2026-11-30 | `docs/versions/3.3.0/` |
| The live site updates itself (part 1 of "Keep the live site current, and publish the play data") | 3.5.0 | 2026-12-14 | `docs/versions/3.5.0/` |
| The play files and their viewer (part 2) | 3.6.0 | 2026-12-15 | `docs/versions/3.6.0/` |
| The game page links to its plays | 3.6.1 | 2026-12-15 | `docs/versions/3.6.1/` |
| Lines and pairs in a game | 3.7.0 | 2026-12-16 | `docs/versions/3.7.0/` |
| Re-check recent games for corrections | 3.8.0 | 2026-12-20 | `docs/versions/3.8.0/` |
| Deployed starts | 3.9.0 | 2026-12-22 | `docs/versions/3.9.0/` |
| The position played, shift by shift | 3.10.0 | 2026-12-23 | `docs/versions/3.10.0/` |
| Inner Fenwick on the site | 3.11.0 | 2026-12-31 | `docs/versions/3.11.0/` |

Work from January to June 2026 predates version tags: the timeline generator, the fetcher, the competition score, the browser app, the orchestrator, the elite models, deployment metrics, Edge bursts, the Fly.io deploy, and the frontend redesign. Its designs and plans are in `docs/plans/`, named by date.

The goalie evaluation research (phases P0 to P6, the freeze-value study, and the 5v5 re-check) ran from June to July 2026. Its design, plans, pre-registration, and report are in `research/goalies/docs/`. Research documents live in `research/<study>/docs/`, beside where the study's code moves in the code restructure (Decision Queue D46).

## Log

- 2026-01-30: Project created, with the v1 scripts and the plan for v2. `docs/context/kickoff.md` is the kickoff note.
- 2026-06-10: Frontend redesign. `docs/context/session-logs/2026-06-10-frontend-redesign.md`
- 2026-06-18: v2.2.0, player page stat expansion. `docs/context/session-logs/2026-06-18-player-page-stat-expansion-v2.2.0.md`
- 2026-06-18: Security upgrades and a skater burst fix. `docs/context/session-logs/2026-06-18-security-upgrades-and-skater-burst-fix.md`
- 2026-06-22: v2.3.0, skater shot stats.
- 2026-06-24: Backfilled Edge and off-wing data for 2024-25. `docs/context/session-logs/2026-06-24-2024-25-edge-offwing-backfill.md`
- 2026-07-19: v3.0.0, goalies in the browser.
- 2026-07-21: Goalie 5v5 re-check finished, and the goalie situation dropdown deployed.
- 2026-07-29: Production returned 502 after a CI deploy built an image with no data. Deploys became local-only, and the Docker build now fails without the runtime files.
- 2026-07-30: Goalie evaluation phases P4 through post-P6. `docs/context/session-logs/2026-07-30-goalie-eval-p4-through-postp6.md`
- 2026-08-11: 5v5 goalie time on ice merged.
- 2026-09-29: The daily pipeline switched to 2026-27. The season-toggle spec and plan were written and reviewed.
- 2026-11-13 to 2026-11-15: Fifteen failed daily runs since 2026-10-03 had left 130 of 325 games of 2026-27 missing. They were fetched by hand and the season was rebuilt from raw files.
- 2026-11-17: The daily run now fetches every finished game that isn't on disk, not only yesterday's, and one game without shift reports no longer stops a fetch range (Decision Queue D35).
- 2026-11-17: Project documents moved to the project-scaffold-ai layout. `AGENTS.md`, `PROJECT.md`, `ROADMAP.md`, this file, `docs/context/`, and `docs/versions/` were added, and existing specs, plans, and reviews moved by `git mv` (D37 to D42). Research documents moved to `research/goalies/docs/` and `research/shooters/docs/` (D46).
- 2026-11-18: v3.1.0, the season toggle. The browser switches between 2025-26 and 2026-27, the deploy sync ships seasons in required and optional tiers, and 14 Dependabot alerts were closed. Built on `master` without superpowers, by trunk-based development (D50). Deployed as Fly release v28.
- 2026-11-18: v3.1.1, the browser opens on 2026-27, and 2026-27 became the required deploy season. Deployed as Fly release v29. Claude took over release tagging.
- 2026-11-18: v3.1.2, glossary entries for uncovered columns. Deployed as Fly release v30.
- 2026-11-22: v3.2.0, the code restructure. `v1/`, `v2/`, and `tools/` became `browser/`, `pipeline/`, and `research/`, installed as an editable package, with one data-path helper (D43 to D45, D54 to D57). Built on `master` from 2026-11-20 and verified by the 08:00 runs on 2026-11-21 and 2026-11-22. Deployed as Fly release v31, which read no seasons because `fly.toml` still set the old `DATA_DIR`; release v32 fixed it the same day.
- 2026-11-27: v3.4.0, browser improvements built alongside the v3.3.0 mininet move: the season bar's data date, glossary definitions in column headers, and a navy home/away button and phone layout fixes. Fly release v34 served the old 2026 data from a cached build; v35, built with `--no-cache`, fixed it.
- 2026-11-27: v3.4.1, a current-season home page (latest games, wPPI+ leaders by position) and a fix for links with a query string.
- 2026-11-27: v3.4.2, a Menu button in place of the header's link row on phones, after oiler's iPhone showed the links running off the screen.
- 2026-11-27: v3.4.3, phone fixes found by oiler's iPhone check of v3.4.2: the open menu's links and the game page's width.
- 2026-11-27: v3.4.4, the header's wordmark links to the home page.
- 2026-11-27: The browser-improvements milestone, approved by oiler to run alongside the v3.3.0 mininet move, closed after v3.4.0 to v3.4.4 shipped and passed oiler's iPhone check. Its unbuilt ideas moved to `BACKLOG.md`.
- 2026-11-30: v3.3.0, the daily pipeline moved to mininet, an always-on Mac mini running Ubuntu. A systemd timer runs it at 05:00 Eastern, mininet is the only writer of season data, and the laptop mirrors it with `pipeline/mirror-data.sh`. Seven unattended mornings ran clean before the cutover, and the two machines' output matched apart from 8 games the NHL had corrected between their fetches and the Python 3.12 rounding D83 accepts. The laptop's launchd job is removed.
- 2026-12-14: v3.5.0, the live site updates itself. mininet publishes the site's data files to a private Tigris bucket after each successful run, and the app downloads and switches to a newer set with no deploy. The first hand publish refused a partial `league.db` and uncovered the daily build outgrowing its 5-minute limit since 2026-12-11; the limit is now 30 minutes. The first unattended publish ran on 2026-12-14 and the site showed Dec 13's games without a deploy.
- 2026-12-15: v3.6.0, the play files and their viewer. mininet publishes each season's plays, timelines, and rosters as Parquet to a public bucket after each run, and `/plays` reads one game at a time in the browser. The first hand publish crashed on mininet: DuckDB, pyarrow, and Polars all need SSE4.2, which its Core 2 Duo lacks, so fastparquet writes the files, with skaters as text (D174, replacing D172). The first unattended play publish ran on 2026-12-15.
- 2026-12-15: v3.6.1, each game page links to `/plays` for that game, a first step before part 3's play table. Deployed as Fly v45.
- 2026-12-15: the milestone "Keep the live site current, and publish the play data" closed with parts 1 (v3.5.0) and 2 (v3.6.0). Part 3, a play table on the game page, isn't built (D175); v3.6.1's link to `/plays` covers it.
- 2026-12-16: v3.7.0, lines and pairs in a game. `league.db` gains `units_5v5`, built in the daily run, and each game page lists its 5v5 trios and pairs with time together and shot attempts (Fly v46). A trial rebuild of 2025-26 showed the build growing with the square of the season; an index on `competition` cut it from 583 to 97 seconds. oiler rebuilt 2025-26 on mininet the same day.
- 2026-12-20: v3.8.0, the corrections re-check. A second timer on mininet fetches the last 7 days' games again at 16:00 and logs what the NHL changed. The first run found 32 of 53 games corrected since the daily fetch, nearly all in shot attempts, hits, and blocks. Nothing is rebuilt from the corrections yet; that's the next milestone (D185). No deploy.
- 2026-12-22: v3.9.0, deployed starts. Each skater's 5v5 faceoffs by zone, leaving out the icing team's faceoff after an icing, on the game, player, and skaters pages for 2025-26 and 2026-27 (Fly v47). It's the first part of the position fix (D194, D195): a faceoff with three listed defensemen on one side shows one of them playing forward.
- 2026-12-23: v3.10.0, the position played, shift by shift. Each skater's position on each 5v5 shift, from the lineups and the faceoffs he took (D197 to D201, D204), feeding lines and pairs, line numbers, quality of competition, deployment score, and the elite models. 2025-26 and 2026-27 rescored on mininet; 51 skater-games, mostly Ian Moore, Tyrel Bauer, and Victor Hedman at forward. Shown on the game, player, and skaters pages (Fly v48 and v49).
- 2026-12-31: v3.11.0, inner Fenwick on the site. On-ice unblocked 5v5 attempts from between the faceoff dots, at or below the top of the circles, as InF, InA, and InF% on the team, player, and skaters pages for 2023-24 through 2026-27, labeled experimental (D207, D208; Fly v56). From the inner Fenwick study (`research/inner_fenwick/`), confirmed on 2026-27 in April.
