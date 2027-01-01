# v3.11.2: Inner Fenwick on the game page

**Created:** 2027-01-01 09:57

A patch release after v3.11.1, asked for by oiler on 2027-01-01: the game page's skater tables show each skater's inner Fenwick in the game, as raw counts, as single-game tables do (oiler, 2026-12-29).

**Status:** shipped 2027-01-01 as Fly v58; waiting for oiler's human test. oiler may add lines and pairs after looking.

## What the release changes

| Path | What it is |
|---|---|
| `browser/pages/game.py` | `load_inner` and `add_inner`; InF, InA, and InF% after OZ, NZ, and DZ in each team's forward and defense tables. Left out for a `league.db` without inner Fenwick. |
| `browser/tests/test_game_units.py` | The counts and share, and an older `league.db`. |

## Design

- From `onice_5v5`'s `inf` and `ina` (v3.11.0), already built for every season; no rebuild.
- A skater on for no inner attempt shows 0 and 0, with a blank InF%.
- **Not in this release:** lines and pairs. Their InF and InA would need two more counts in `units_5v5` and a rebuild of each season's `league.db` on mininet; oiler's answer on 2027-01-01 didn't choose between the two options, so the skater tables came first.

## Progress

- **Built (2027-01-01).** Two tests; 656 pass. Checked locally under gunicorn with the production headers against the baked 2026 `league.db`, at 1280 and 390 pixels: game 2026020578 shows the three columns in all four skater tables, and Hedman's InF 2, InA 6, and InF% 25.0% match `onice_5v5`. No console errors beyond the known Bootstrap one, and no sideways scrolling.

## Human test

1. Open a game page and check InF, InA, and InF% in both teams' skater tables.
2. Record in "Results".

## Results

### Deploy, 2027-01-01

- **Run by:** Claude, with oiler's approval of the deploy.
- **Result:** Deployed as Fly v58 with `fly deploy --remote-only --no-cache`, after a fresh mirror and `sync-runtime-data.sh` (2026-27 through 2026-12-31, 649 games). Live, in headless Chrome at 1280 and 390 pixels: game 2026020578 shows the columns in all four skater tables, Hedman at InF 2, InA 6, InF% 25.0%. No console errors beyond the known Bootstrap one.
- **Found:** Nothing.
- **Changed:** Nothing.

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
