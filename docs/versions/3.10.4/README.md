# v3.10.4: Deployed starts on the team page

**Created:** 2026-12-28 19:48

A patch release after v3.10.3, agreed with oiler in chat on 2026-12-28: the team page's forward and defense tables show each skater's deployed starts, OZ, NZ, and DZ, over the games its filters keep.

Rulings: D194 (deployed starts).

**Status:** shipped 2026-12-28 as Fly v54; human test passed 2026-12-28.

## What the release changes

| Path | What it is |
|---|---|
| `browser/pages/team.py` | OZ, NZ, and DZ after 5v5 TOI/GP in both skater tables, summed with `deployed_starts_totals` over the team's games in the date range and home or away filter. Left out for a `league.db` without `starts_5v5`. |
| `browser/tests/test_team_starts.py` | The columns' place and values, and their absence without the data. |

## Design

- The skaters leaderboard already sums deployed starts with `deployed_starts_totals` in `browser/metrics.py`; the team page uses it over its own rows, so there's no new logic.
- A traded player's starts count only for this team's games, as his points and TOI on the page do.
- The glossary's "OZ, NZ, DZ" entry gives the headers their definition.

## Progress

- **Built (2026-12-28).** Two tests; 638 tests pass. Checked locally under gunicorn with the production headers, against the synced 2026 `league.db`, at 1280 and 390 pixels: both of TBL's skater tables show the columns, and Hedman's 119 OZ, 139 NZ, and 75 DZ match a sum over `starts_5v5` for his TBL games. No console errors beyond the known Bootstrap one.

## Human test

1. On a team page, check OZ, NZ, and DZ in the forward and defense tables, after 5v5 TOI/GP.
2. Narrow the date range or choose Home: check the numbers go down.
3. Record in "Results".

## Results

### Deploy, 2026-12-28

- **Run by:** Claude, with oiler's approval of the deploy.
- **Result:** Deployed as Fly v54 with `fly deploy --remote-only --no-cache`, after a fresh mirror and `sync-runtime-data.sh` (2026-27 through 2026-12-27, 618 games; all four seasons passed). Live, in headless Chrome at 1280 and 390 pixels: both of TBL's skater tables show OZ, NZ, and DZ, and Hedman's 119, 141, and 79 match a sum over `starts_5v5` for his TBL games. No console errors beyond the known Bootstrap one.
- **Found:** Nothing.
- **Changed:** Nothing.

### Human test, 2026-12-28

- **Run by:** oiler.
- **Result:** Passed, on Fly v54.
- **Found:** On a phone, a header's glossary tip stays up after tapping to sort. Proposed as a follow-up.
- **Changed:** Nothing.

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
