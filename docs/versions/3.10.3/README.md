# v3.10.3: Name the season, and hide the old one while the new one loads

**Created:** 2026-12-25 12:47

A patch release after v3.10.2, from oiler's human test on 2026-12-25: the season pages didn't say which season their results show, and after a switch the old season's tables stayed until the new ones arrived. Agreed in chat the same day.

**Status:** built 2026-12-25; waiting for the deploy.

## What the release changes

| Path | What it is |
|---|---|
| `browser/filters.py` | `season_caption_text`, `season_results`, and `register_season_caption`. |
| `browser/pages/skaters.py`, `teams.py`, `games.py`, `team.py`, `player.py` | The results area comes from `season_results`, with its caption callback. |
| `browser/assets/style.css` | `.season-caption` and `.season-results`. |
| `browser/tests/test_season_caption.py` | The caption text. |

## Design

- **The caption:** the first line of each page's results, such as "2024-25 · Oct 4, 2024 to Apr 17, 2025": the season and the date filter's range. Its own callback reads the same inputs as the results (the season and the two dates), so it names the season the tables under it show.
- **Hiding the old season:** the caption and the results sit in one `dcc.Loading`. While either is waiting on its callback, the loading component hides both and shows a spinner, so the old season's tables never sit under the new choice. `delay_show=250` keeps loads under a quarter second, such as a quick filter change, from flashing a spinner.
- **Pages:** skaters, teams, games, team, and player, the pages with the season bar and results. The plays page's game list updates with the season in a dropdown and its table loads in the visitor's browser, so it's unchanged.

## Progress

- **Built (2026-12-25).** Four tests for the caption text; 635 tests pass.
  - Checked locally under gunicorn with the production headers, against the synced four-season data, in headless Chrome at 1280 and 390 pixels: on each of the five pages, switching seasons changes the caption to the new season and dates. On skaters and player, which take 300 to 550 ms, the old results are hidden during the load. Teams, games, and team replace theirs in 50 to 160 ms, inside the 250 ms delay, so no spinner shows. No console errors beyond the known Bootstrap one.

## Human test

1. On `/skaters`, check the caption above the table names the season and its dates, then switch from 2023-24 to 2024-25: the old table goes away, a spinner shows, and the new table arrives with "2024-25" in the caption.
2. Do the same on `/teams`.
3. Record in "Results": what you checked, and anything that looked wrong.

## Results

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
