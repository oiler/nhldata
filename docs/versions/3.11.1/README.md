# v3.11.1: A games minimum for the player page's ranks that follows the date range

**Created:** 2026-12-31 09:18

A patch release after v3.11.0, from oiler's human test on 2026-12-31: the player page ranked a skater against everyone at his position with 5 or more games in the range, so players with a handful of games could rank ahead of him on swings a small sample makes. Agreed in chat the same day.

**Status:** shipped 2026-12-31 as Fly v57; human test passed 2027-01-01.

## What the release changes

| Path | What it is |
|---|---|
| `browser/metrics.py` | `rank_min_games`: a third of the games the median team played in the range, rounded up, at least 1. |
| `browser/pages/player.py` | The rank pool uses it in place of 5, and the season summary says "Ranks are among forwards with at least N games in this range." |
| `browser/tests/test_rate_metrics_rank.py` | The minimum, including one team's schedule and short ranges. |

## Design

- **Measured before the change,** 2026-27 through 2026-12-28, forwards, a pool of 492 with a median of 34 games: of the 24 ranked ahead of McDavid (41 games) in CF%, 6 had fewer than 20 games and 5 fewer than 10, and three of the top ten had 6 to 9. In InF%, 15 of the 68 ahead had fewer than 20.
- **The minimum** scales with the date filter: about 13 games over the season so far, 7 over a 20-game range, 1 for a range of a game or two. The median team keeps one team's schedule from setting it. With home or away chosen, the counts are of those games only.
- **What it leaves alone:** P/100iSA keeps its extra floor of 50 attempts, and the skaters leaderboard has no minimum, since it shows each player's own numbers, not a rank.
- A short range now gets a lower minimum than the old flat 5: a 10-game range needs 4.

## Progress

- **Built (2026-12-31).** Three tests; 654 pass. Checked locally under gunicorn with the production headers against the baked 2026 `league.db` (through 2026-12-28): McDavid's summary says "Ranks are among forwards with at least 13 games in this range," the pool is 441 in place of 492, and his ranks move from 25 to 20 in CF%, 69 to 59 in InF%, and 121 to 111 in InF/60. No console errors beyond the known Bootstrap one.

## Human test

1. On McDavid's page, check the line under "Season Summary" and that the ranks' pool is smaller than before.
2. Narrow the date range to his last 10 games: check the line says at least 4 games, and the ranks change.
3. Record in "Results".

## Results

### Deploy, 2026-12-31

- **Run by:** Claude, with oiler's approval of the deploy.
- **Result:** Deployed as Fly v57 with `fly deploy --remote-only --no-cache`, after a fresh mirror and `sync-runtime-data.sh` (2026-27 through 2026-12-30, 641 games). Live, in headless Chrome: McDavid's summary says "Ranks are among forwards with at least 14 games in this range," with a pool of 441; CF% 18th, InF% 57th, InF/60 103rd. No console errors beyond the known Bootstrap one.
- **Found:** `gh`'s login had expired, so the GitHub Releases for v3.11.0 and v3.11.1 wait for oiler to log in again; both tags are pushed.
- **Changed:** Nothing.

### Human test, 2027-01-01

- **Run by:** oiler.
- **Result:** Passed, on Fly v57.
- **Found:** Nothing.
- **Changed:** Nothing.

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
