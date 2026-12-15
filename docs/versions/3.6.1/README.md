# v3.6.1: The game page links to its plays

**Created:** 2026-12-15 07:46

A follow-up to v3.6.0, within the `ROADMAP.md` milestone "Keep the live site current, and publish the play data." oiler agreed on 2026-12-15 to link each game page to `/plays` for that game, as a first step before part 3's play table on the game page. Everything stays inside `browser/`.

## What the release changes

- `browser/pages/game.py`: a "Plays" link under the date and score, to `/plays?game=<id>`.
- `browser/tests/test_season_pages.py`: a test that the game page links to its plays.

## Human test

1. On the live site, open a game page and follow "Plays". `/plays` opens with that game selected and its events listed.

## Results

### Machine-led tests, 2026-12-15

- **Run by:** Claude, on the laptop, with the local app in headless Chrome and the production security headers.
- **Result:** Passed. The full suite gives 540 passed. From `/game/2026020427`, the link opened `/plays?game=2026020427` with "2026-11-28 · EDM at SEA, 3–2" selected and 307 of 307 events.
- **Found:** `/plays` selects the game only when it belongs to the season chosen in the season bar; a 2025-26 game page followed while 2026-27 is selected opens `/plays` with no game picked.
- **Changed:** Nothing.

### Deploy, 2026-12-15

- **Run by:** Claude, with oiler's approval.
- **Result:** Deployed as Fly release v45, built with `--no-cache`. On the live site, following "Plays" from `/game/2026020427` opened `/plays?game=2026020427` with the game selected and 307 of 307 events. That is the human test, run headless; it passed.
