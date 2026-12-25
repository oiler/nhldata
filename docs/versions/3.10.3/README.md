# v3.10.3: Name the season, and hide the old one while the new one loads

**Created:** 2026-12-25 12:47

A patch release after v3.10.2, from oiler's human test on 2026-12-25: the season pages didn't say which season their results show, and after a switch the old season's tables stayed until the new ones arrived. Agreed in chat the same day.

**Status:** shipped 2026-12-25 as Fly v53 (v52 had the flaw described under Progress); human test passed 2026-12-25.

## What the release changes

| Path | What it is |
|---|---|
| `browser/filters.py` | `season_caption_text`, `season_results`, and `with_season_caption`. |
| `browser/pages/skaters.py`, `teams.py`, `games.py`, `team.py`, `player.py` | The results area comes from `season_results`, and the results callback is wrapped in `with_season_caption`. |
| `browser/assets/style.css` | `.season-caption` and `.season-results`. |
| `browser/tests/test_season_caption.py`, `test_season_pages.py` | The caption text and its place in the output; the not-ready tests read the message after the caption. |

## Design

- **The caption:** the first line of each page's results, such as "2024-25 · Oct 4, 2024 to Apr 17, 2025": the season and the date filter's range. The results callback renders it, first in its output, from the same `season`, `date_start`, and `date_end` (`with_season_caption`), so the caption and the tables under it always arrive together.
- **Hiding the old season:** the results, caption included, sit in a `dcc.Loading`. While the callback runs, the loading component hides them and shows a spinner, so the old season's tables never sit under the new choice. `delay_show=250` keeps loads under a quarter second, such as a quick filter change, from flashing a spinner.
- **Pages:** skaters, teams, games, team, and player, the pages with the season bar and results. The plays page's game list updates with the season in a dropdown and its table loads in the visitor's browser, so it's unchanged.

## Progress

- **Built (2026-12-25).** Four tests for the caption text; 635 tests pass.
  - Checked locally under gunicorn with the production headers, against the synced four-season data, in headless Chrome at 1280 and 390 pixels: on each of the five pages, switching seasons changes the caption to the new season and dates. On skaters and player, which take 300 to 550 ms, the old results are hidden during the load. Teams, games, and team replace theirs in 50 to 160 ms, inside the 250 ms delay, so no spinner shows. No console errors beyond the known Bootstrap one.

- **Fixed after the first deploy (2026-12-25).** v52 gave the caption its own callback, which finished first: live, on a switch the caption named the new season about 0.2 seconds before the loading component hid the old tables. The caption now comes from the results callback, through `with_season_caption`. Locally, sampling every 0.1 seconds on three switches, the skaters page shows the old caption with the old tables, then neither, then the new caption with the new tables. 636 tests pass.

## Human test

1. On `/skaters`, check the caption above the table names the season and its dates, then switch from 2023-24 to 2024-25: the old table goes away, a spinner shows, and the new table arrives with "2024-25" in the caption.
2. Do the same on `/teams`.
3. Record in "Results": what you checked, and anything that looked wrong.

## Results

### Deploys, 2026-12-25

- **Run by:** Claude, with oiler's approval of each deploy.
- **Result:** Fly v53 passes.
  - v52: live, in headless Chrome at 1280 and 390 pixels, each of the five pages showed the new season's caption once settled, with no console errors; but the caption changed about 0.2 seconds before the old tables were hidden.
  - v53, with the caption in the results callback: sampling the skaters page every 0.1 seconds over three switches, the old caption stays with the old tables, then both are hidden, then the new caption arrives with the new tables.
- **Found:** On the first switch after the deploy, the old tables stayed up for 2.4 seconds before the spinner, while the date filter's callback ran on a fresh machine; later switches hid them after about 0.5 seconds. The old caption stays with them, so they never carry the new season's name.
- **Changed:** The caption moved into the results callback (66a2e9e).

### Human test, 2026-12-25

- **Run by:** oiler.
- **Result:** Passed, on Fly v53.
- **Found:** Nothing.
- **Changed:** Nothing.

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
