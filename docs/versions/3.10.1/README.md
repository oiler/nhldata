# v3.10.1: Unit counts in the glossary, and a new player's height and weight

**Created:** 2026-12-23 18:52

A patch release after v3.10.0, with two `BACKLOG.md` items oiler picked on 2026-12-23: the glossary says that unit counts don't add up to a team's, and the browser's database fills a call-up's missing height and weight in his first games.

Rulings: D200 (the competition file's `position` is the game position), D128 (new data reaches the site without a deploy), and D76 (mininet is the only writer of season data).

**Status:** shipped 2026-12-23 as Fly v50. Step 2 of the human test waits for the 05:00 run of 2026-12-24.

## What the release changes

| Path | What it is |
|---|---|
| `pipeline/build_dbs/build_league_db.py` | `fill_missing_physicals`: competition rows with no height or weight take them from the players table, with heaviness and the game's team heaviness recomputed. |
| `pipeline/build_dbs/tests/test_fill_physicals.py` | Tests on a synthetic `league.db`. |
| `browser/glossary.py`, `GLOSSARY.md` | A sentence in the lines-and-pairs entries: units under 20 seconds together aren't listed, so their counts can fall short of the team's. |

## Progress

- **Built (2026-12-23).** `fill_missing_physicals` in `pipeline/build_dbs/build_league_db.py`, called after `_recover_missing_players`, with six tests in `pipeline/build_dbs/tests/test_fill_physicals.py`; a mutation of each condition turns its test red. The glossary sentence in `browser/glossary.py` and `GLOSSARY.md`. 630 tests pass.
  - On a copy of the rescored 2026 `league.db`, 60 rows in 54 games had their height, weight, and heaviness set to 0 and their games' team heaviness spoiled; the fill restored every value exactly. A first version used each player's stored heaviness, rounded to 4 places, and came out up to 0.0001 off; it now uses weight over height, as the scoring step does.
  - The rescored 2025-26 and 2026-27 have no missing rows, so the next builds fill 0; the step acts on a call-up's games until his file arrives and the next build runs.

## Design

### Unit counts

- The glossary's lines-and-pairs entries say which units are listed, but not that the listed ones don't add up to the team. In game 2026020578, TBL's pairs hold all 12 of its DZ starts, but its listed trios hold 8.
- One sentence in `GLOSSARY.md`, "Lines and pairs," and in the "Together" entry of `browser/glossary.py`, which the trio and pair tables' header definitions read.

### A new player's height and weight

- **The cause:** `compute_competition.py` reads height and weight from the player's file when it scores a game, and never scores the game again. The daily run fetches a new player's file in `backfill_players`, after `compute_competition`. His first games keep `height_in` and `weight_lbs` at 0, with heaviness 0, and he's left out of his team's TOI-weighted heaviness in those games. The rescore of 2026-27 on 2026-12-23 changed these columns in 38 games.
- **Already right:** PPI and wPPI in `player_metrics` take each player's largest height and weight over the season, so one game with a file is enough.
- **The fix, in the build, not the scoring step:** `fill_missing_physicals`, after the players table is built, takes `heightInInches` and `weightInPounds` from it for each competition row with a height or weight of 0 or none, recomputes that row's `heaviness`, and recomputes `weighted_forward_heaviness`, `weighted_defense_heaviness`, and `weighted_team_heaviness` for every row of each game it touched, as `compute_team_heaviness` does: TOI-weighted over the skaters with a heaviness above 0, split by game position.
  - The build runs every morning, so the fix reaches every season's next `league.db` without a rescore, and corrects a call-up's games the morning after his file arrives.
  - Only missing values are filled. A height or weight that's there stays as scored, so a player's change during a season, or a frozen snapshot for a backfilled season (`docs/data-limitations.md`), isn't overwritten.
  - The competition CSVs keep their zeros; `league.db` holds the fix.
- **Not fixed here:** fetching new players before the scoring step, which the `fetch_players` timeout item in `BACKLOG.md` would touch.
- **The check:** on a copy of the rescored 2026 `league.db`, zero the height and weight of a sample of rows, run the fill, and compare every heaviness column to the rescored values.

### Seasons and the deploy

- The build change lands with the next 05:00 run, on mininet, for 2026-27; other seasons get it at their next rebuild. Nothing for oiler to run.
- The glossary sentence needs a Fly deploy, with oiler's approval.

## Human test

1. In the glossary, check that "Together" says units under 20 seconds together aren't listed, so the listed units' counts can fall short of the team's.
2. After the next 05:00 run, check the build's output on mininet (`journalctl --user -u nhl-pipeline.service`): it prints `physicals: filled 0 rows`, or `filled N rows in M games` when a call-up's file arrived late.
3. Record in "Results": what you checked, and anything that looked wrong.

## Results

### Deploy, 2026-12-23

- **Run by:** Claude, with oiler's approval of the deploy.
- **Result:** Deployed as Fly v50 with `fly deploy --remote-only --no-cache`; the baked data was unchanged since v49. Live, in headless Chrome: the game page for 2026020578 shows the new sentence in the "Together" definition. No console errors beyond the known Bootstrap one.
- **Found:** Nothing.
- **Changed:** Nothing.

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
