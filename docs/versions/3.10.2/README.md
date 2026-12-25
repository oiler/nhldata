# v3.10.2: 2023-24 and 2024-25 on the site

**Created:** 2026-12-24 08:02

A patch release after v3.10.1, agreed with oiler on 2026-12-24: the site offers 2023-24 and 2024-25 beside 2025-26 and 2026-27, rebuilt with the current code, so they have lines and pairs, deployed starts, and the position played.

Rulings: D199 and D200 (the position played), D128 (new data reaches the site without a deploy), and D76 (mininet is the only writer of season data).

**Status:** shipped 2026-12-24 as Fly v51; human test passed 2026-12-25.

## What the release changes

| Path | What it is |
|---|---|
| `browser/seasons.py` | `SEASONS` holds 2023 and 2024. |
| `browser/sync-runtime-data.sh` | 2024 and 2023 are optional seasons, each a `league.db` and a `player_bursts.csv`; 2024's lone `league.db` leaves the always-required files. |
| `browser/data_manifest.py` | The known paths gain 2023's two files and 2024's bursts; `2024/league.db` is no longer required. |
| `Dockerfile` | `2024/league.db` leaves the required files; the `birthDate` check covers 2023 and 2024. |
| `browser/tests/test_seasons.py`, `test_sync_runtime_data.py` | The four seasons; an older season ships as optional. |
| `browser/glossary.py`, `GLOSSARY.md`, `docs/data-limitations.md`, `README.md` | Positions from 2023-24; the four seasons. |

## Progress

- **Built (2026-12-24).** The season list, the shipping files, and the text, with one new test (`test_older_seasons_ship_as_optional`) and three tests that named the old two seasons. 631 tests pass. Committed on the laptop, not pushed, until the deploy.
  - Checked locally under gunicorn, with the scratch 2024-25 `league.db`: the season bar shows the four seasons and fits at 390 and 1280 pixels, and choosing 2024-25 loads the skaters leaderboard.

## Design

### Measured, 2026-12-23

- The site offered only 2025-26 and 2026-27. 2024-25's `league.db` shipped anyway, required by the Dockerfile and the manifest, but no page read it: it was left from July 2026, when the site offered 2024-25 and 2025-26 (commit f6c30a4).
- The 2023-24 and 2024-25 `league.db` files were built in June 2026. They lack `players.birthDate`, so the skaters page fails with a server error, and `units_5v5`, `starts_5v5`, and `positions_5v5`, so the game page has no lines and pairs.
- 2024-25 rebuilt on a scratch copy of the laptop's mirror, with the v3.10.1 code: 1,312 games, no failures; 214 position stretches; it passes `verify_runtime_data.py` with 100% burst and `birthDate` coverage. Served locally with 2024 added to `SEASONS`, the games, teams, skaters, team, player, game, plays, and goalies pages all show 2024-25, games through Apr 17, 2025, with no errors.
- Already covered: `goalies.db` has 2021-22 through 2025-26, and the public play files start with 2023-24.

### The change

- **The rebuild,** on mininet (D76): `compute_competition.py` and `build_league_db.py` for 2024 and 2023. Nothing else in the daily run changes; those seasons are closed.
- **The season bar** offers 2023-24 through 2026-27, with 2026-27 the default.
- **Shipping:** 2024 and 2023 join 2025 as optional seasons in `sync-runtime-data.sh`: a season ships only when its `league.db` and its bursts pass the checks, and the browser shows it as not available otherwise. The published set grows by about 26 MB, to about 80 MB; the daily refresh downloads only the files that changed.
- **Height and weight** in these seasons are a later snapshot, frozen in July 2026 (`docs/data-limitations.md`), so PPI and wPPI carry that caveat, as they already did in the research.
- **Not in this release:** 2021-22 and 2022-23. They were never scored, have no flattened plays or Edge bursts, and 2021-22 has 5 games without a timeline.

### Order, because of the live app

- The live app (Fly v50) rejects a published set with a path it doesn't know (`browser/data_refresh.py`), and keeps serving its last set. A set with 2023's files would be rejected until the deploy.
- So the deploy comes before any publish from the new code: rebuild on mininet, mirror, `sync-runtime-data.sh`, `fly deploy`, then push the commit, and publish from mininet. The commit stays on the laptop until the deploy, because mininet pulls `master` before its 05:00 run and publishes after it.

## Human test

1. Choose 2023-24 in the season bar on `/skaters`: check the leaderboard loads, with "Games through Apr 18, 2024" and an Age column.
2. Open a 2024-25 game page from `/games`, and check "5v5 lines and pairs" and OZ, NZ, and DZ.
3. On a phone, check that the season bar's four choices fit without scrolling sideways.
4. Record in "Results": what you checked, and anything that looked wrong.

## Results

### Rebuild and deploy, 2026-12-24

- **Run by:** oiler rebuilt both seasons on mininet, after restarting it for the morning's `libc6` update; Claude deployed, with oiler's approval.
- **Result:** Deployed as Fly v51.
  - The rebuild took 11 minutes for both seasons, 1,312 games each, none failed. 2024-25: 214 stretches in 25 skater-games, the same as the laptop's scratch build. 2023-24: 806 stretches in 82 skater-games over 80 games, mostly three defensemen who played forward: Kurtis MacDermid (COL, 29 games), Jacob MacDonald (SJS, 27), and Brendan Smith (NJD, 9).
  - Claude mirrored and ran `sync-runtime-data.sh`: four seasons in the image, the three older ones optional, every check passed; `runtime_data/` is 81 MB. Then `fly deploy --remote-only --no-cache`, and the push of 7eda7cc after it.
  - Live, in headless Chrome at 390 and 1280 pixels: the season bar shows the four seasons and fits; for 2023-24 and 2024-25, the skaters leaderboard loads with ages, games through Apr 18, 2024 and Apr 17, 2025, and the game pages for 2023020100 and 2024020100 show lines and pairs and deployed starts. No console errors beyond the known Bootstrap one.
- **Found:** While setting up the local check on 2026-12-23, a scratch folder's symlink to `browser/runtime_data/2024` let an `rm` delete the baked `2024/league.db`; `sync-runtime-data.sh` restored it, identical to its source, before any deploy.
- **Changed:** Nothing.

### Human test and first daily run, 2026-12-25

- **Run by:** oiler (human test); Claude read the 05:00 run's output.
- **Result:** Passed. The 05:00 run on 7eda7cc published set `20261225T100053Z` with 10 files, the four seasons' databases and bursts plus `edm.db` and `goalies.db`.
- **Found:** oiler: the skaters and teams pages don't say which season they show, and after switching seasons the old season's tables stay on the page until the new ones load. Proposed as a follow-up.
- **Changed:** Nothing.

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
