# v3.11.3: Inner Fenwick for lines and pairs

**Created:** 2027-01-02 09:17

A patch release after v3.11.2, asked for by oiler on 2027-01-02: each trio and pair in the game page's "5v5 lines and pairs" shows its inner Fenwick while every member was on the ice, as raw counts.

**Status:** built; waiting for the rebuild on mininet and the deploy.

## What the release changes

| Path | What it is |
|---|---|
| `pipeline/build_dbs/build_league_db.py` | `units_for_game` counts inner Fenwick for and against each unit, with the same `is_inner` as the skaters' counts; `units_5v5` gains `inf` and `ina`. |
| `browser/pages/game.py` | InF, InA, and InF% after OZ, NZ, and DZ in the trio and pair tables. Left out for a `units_5v5` without them. |
| `browser/glossary.py`, `GLOSSARY.md` | "InF, InA" covers lines and pairs. |
| `pipeline/build_dbs/tests/test_units_5v5.py`, `browser/tests/test_game_units.py` | The unit counts, and the game page's unit rows. |

## Design

- An attempt counts for a unit when every member is on the ice at its second, as the unit's CF and CA are counted (D177); inner is the rule of v3.11.0 (D207).
- The daily build adds the columns for 2026-27 from the next 05:00 run. Each season's `league.db` needs a rebuild on mininet for the older seasons, and the page needs a deploy.

## Progress

- **Built (2027-01-02).** Two tests; 658 pass. On a scratch copy of 2026 (649 games), the full build took 71 seconds; `units_5v5` holds 38,372 InF and 39,036 InA over 30,381 units. Checked locally under gunicorn with the production headers, at 1280 and 390 pixels: in game 2026020578, the trio Hedman, Girgensons, and Mikheyev (8:36 together) shows InF 2, InA 6, and InF% 25.0%, matching `units_5v5`, and all eight tables show the columns. No console errors beyond the known Bootstrap one, and no sideways scrolling.

## Human test

1. Open a game page and check InF, InA, and InF% in both teams' trio and pair tables.
2. Record in "Results".

## Results

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
