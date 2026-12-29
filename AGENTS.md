# AGENTS.md

NHL game data analytics: a data pipeline that turns public NHL API data into second-by-second timelines and 5v5 metrics, a Dash browser app that serves them, and research built on the same data. `PROJECT.md` says why the project exists.

## Files

- `README.md`: what the project does and how to deploy it. Links to `PROJECT.md`.
- `AGENTS.md`: a map of the project's files and the project's own rules.
- `CLAUDE.md`: imports `AGENTS.md`.
- `PROJECT.md`: why the product exists and what guides its tradeoffs. Evergreen.
- `DESIGN.md`: the browser's visual design system. Evergreen.
- `ROADMAP.md`: planned work, in order. The controlling document.
- `DECISIONS.md`: the project's rulings, append-only, numbered as in the Decision Queue. Controlling: a later entry that names an earlier one replaces it. When an nhl decision is answered, append it here in the same change as the work it governs.
- `BACKLOG.md`: everything not promised yet. Not promised.
- `CHANGELOG.md`: what shipped, for someone who uses it.
- `GLOSSARY.md`: definitions of the project's stats and terms.
- `PATHWAYS.md`: files to add as the project grows.
- `docs/history.md`: finished milestones, and a dated log. Artifact.
- `docs/versions/`: one folder per release, with its record, specs, plans, and reviews. Its `README.md` explains the layout and the close-out. A release that needs a separate spec or plan puts it in `docs/versions/<version>/specs/` or `docs/versions/<version>/plans/`. The project doesn't use superpowers. Artifacts.
- `docs/context/`: background, such as the kickoff note, analysis write-ups, idea notes, and session logs. Artifacts.
- `docs/plans/`: specs and plans from January to June 2026 that predate release folders. An archive; don't add to it. Artifacts.
- `research/<study>/docs/`: a study's design, plans, pre-registration, and reports. New research documents go here, not in `docs/versions/`. Artifacts.
- `docs/commands.md`, `docs/data-limitations.md`, `docs/elite-classification-model.md`, `docs/team-deployment-analysis.md`, `docs/2024-season-support-status.md`: standing reference documents.
- `resources/`: reference material, including `Rules Coincidental Penalties.md` (NHL Rule 19 and Table 13), `NHL API Documentation.md`, and `SITUATIONCODE_REFERENCE.md`.
- `browser/`: the Dash app the Docker image ships, with `sync-runtime-data.sh`, which copies built data into `browser/runtime_data/` before a deploy and writes its manifest, and `verify_runtime_data.py`, which checks it.
  - `data_refresh.py`: in the image, downloads a newer published data set from the private Tigris bucket and switches the app to it (v3.5.0). Off unless `BUCKET_NAME` is set.
  - `play_data.py`: the public play bucket's address (`PLAY_DATA_URL`, also in the CSP) and the `/plays` page's game list (v3.6.0). `pages/plays.py` is the page; `assets/plays.js` reads the Parquet files in the visitor's browser with `assets/vendor/hyparquet-1.35.1.mjs`, a bundle of hyparquet and fzstd that Dash serves but doesn't put on every page (`assets_ignore`).
  - `data_manifest.py`: builds the manifest that names a data set and each file's size and SHA-256. `data_store.py`: the bucket behind one small interface, with a folder stand-in for tests.
- `pipeline/`: everything the daily run and a season rebuild run.
  - `nhlgame.py`: the raw-data fetcher. `flatten_boxscore.py`, `flatten_plays.py`, `gamecheck.py`, and `discover_test_games.py` sit beside it.
  - `timelines/`, `competition/`, `players/`, `edge/`: steps that turn raw data into derived data.
  - `competition/positions.py`: the position each skater played on each 5v5 shift, which `compute_competition.py` writes to `generated/positions/` and uses wherever it reads a position (v3.10.0).
  - `build_dbs/`: the `build_*_db.py` scripts that build the browser's databases.
  - `orchestrator/`: the daily pipeline runner. A systemd timer on mininet starts it at 05:00 Eastern; the units are in `orchestrator/systemd/`.
  - `play_files.py`: writes one season's public play files, as Parquet: plays, second-by-second timelines, and game rosters (v3.6.0).
  - `publish_data.py`: uploads the site's data set to the private Tigris bucket after each successful daily run, as the service's `ExecStartPost`. It runs the deploy checks first and refuses a set with fewer games than the published one. With `--plays`, it publishes the play files to the public bucket instead (v3.6.0), with `play_bucket_README.md` as that bucket's README; the service runs that as a second `ExecStartPost`.
  - `mirror-data.sh`: run on the laptop. It pulls every season folder from mininet and pushes `data/generated/` back.
  - `recheck.py`: fetches the last 7 days' games again and logs the ones the NHL changed, in `data/<season>/recheck/` (v3.8.0). It changes no raw or derived file. A second systemd timer on mininet starts it at 16:00 Eastern.
  - `paths.py`: the one place pipeline and research code find `data/`. `NHL_DATA_DIR` overrides it.
- `research/<study>/`: a study's code beside its `docs/`. `research/goalies/` holds the goalie models; `research/shooters/` holds the off-wing scripts; `research/inner_fenwick/` tests whether unblocked attempts from at or below the top of the circles predict goals better than Corsi (2026-12-28).
- `data/`: raw and generated data, one folder per season. Gitignored. mininet holds the copy the pipeline writes, at `~/nhl-data/`; the laptop's `data/` is a mirror of it.
- `Dockerfile`, `fly.toml`, `.github/`: deployment to Fly.io and the test workflow.

The code installs as one editable package (`pyproject.toml`), so code imports by package name: `from browser.db import query`, `from pipeline.paths import data_dir`, `from research.goalies.cut import load_shots`. After a fresh clone, or after a package moves, run `python -m pip install -e . --no-deps` in the pyenv 3.11.6 environment the 08:00 job uses, and `uv sync`. Update this map in the same change as any move.

## Commands

- **Tests:** `python -m pytest -v`. Run it before finishing any change. CI runs `python -m pytest -q -m "not requires_data"`, because `data/` is gitignored.
- **Daily pipeline:** it runs on mininet, an always-on Mac mini running Ubuntu, reached with `ssh mininet` over Tailscale. To start a run by hand there: `systemctl --user start nhl-pipeline.service`. To read its output: `journalctl --user -u nhl-pipeline.service`. The run log is `~/nhl-data/<season>/logs/<date>.md`.
- **Rebuild a season from raw files:** on mininet, in `~/nhl` with the settings from `~/.config/nhl/pipeline.env` exported: `uv run python pipeline/orchestrator/sync_season.py <season>`.
- **Corrections re-check:** `systemctl --user start --no-block nhl-recheck.service` on mininet, and `journalctl --user -u nhl-recheck.service` for its output. The log is `~/nhl-data/<season>/logs/recheck/<date>.md`.
- **Mirror:** `./pipeline/mirror-data.sh` on the laptop, before a deploy or before reading current data.
- **Publish data by hand:** on mininet, with the settings exported: `uv run --no-sync python pipeline/publish_data.py`. The daily run does this itself after each successful run, then publishes the play files with `--plays`; the live site picks up a new set within about 10 minutes of a request. `docs/commands.md` has the play forms.
- **Deploy:** `./pipeline/mirror-data.sh`, then `./browser/sync-runtime-data.sh`, then `fly deploy`. A deploy ships code and the baked fallback copy of the data; new data reaches the site without one. Claude deploys only after oiler approves that deploy. Deploy locally only, never from CI.
- `docs/commands.md` lists the rest.

## Technical stack

- `nhl-api-py`: NHL API wrapper.
- `pandas`: data processing.
- `requests` and `BeautifulSoup`: HTML scraping when the API returns nothing.
- Plotly Dash: the browser app. SQLite: its databases.
- `fastparquet`: writes the public play files as Parquet; it runs on mininet's CPU, where DuckDB, pyarrow, and Polars don't (D174). Pinned in `pyproject.toml`, and in CI's install line, which doesn't read it.
- `boto3`: the S3 client for Fly's object storage (Tigris), in the publish step and the app.
- Outputs are JSON for programs and CSV for analysis.

## Project rules

- In project documents, write items that carry details as list items with sublists. Use a table only when it fits better, such as rows that compare a few short attributes.
- **Discuss before implementing.** Talk through the solution and its edge cases, explain the reasoning and tradeoffs, and wait for an explicit instruction before writing code. Cite the specific NHL rule or official source a decision rests on.
- **Validate against official sources.** Outputs must match official NHL statistics exactly: ESPN box scores for game summaries, NHL.com for time on ice, and established scrapers (Hockey-Scraper patterns) as a cross-check.
- **Python, not R.** Use Python tools and libraries for everything.
- **Git.** Trunk-based development (D50, 2026-11-17). Work one change at a time on `master`. Claude commits each change once the tests pass, and pushes it to `hub`. Each commit leaves `master` working, because mininet pulls `master` before its 05:00 run: don't leave a change half-done on `master` across 05:00.
- **Data.** mininet is the only writer of every `data/<season>/` folder: the daily run, and any job that fetches from the NHL or rebuilds a season. It's also the only writer of the site's data bucket (D128). The laptop's copy is a read-only mirror. The laptop is the only writer of `data/generated/`, the cross-season research outputs. Laptop work that needs to write season data points `NHL_DATA_DIR` at a scratch copy (D76, 2026-11-23).
- **Deploys.** Pause for oiler's approval before every Fly deploy. A push doesn't deploy: `fly-deploy.yml` runs only by hand.
- **Releases.** A release's close-out uses the document steps in `docs/versions/README.md`. Claude tags each release with an annotated tag and publishes a GitHub Release whose notes are the version's `CHANGELOG.md` section (oiler, 2026-11-18).
- Never capitalize "oiler".

### Situation timelines

- The situation code format is `[Away Goalie][Away Skaters][Home Skaters][Home Goalie]`. `1551` is both goalies in at 5v5. `1441` is 4v4.
- 5v5 means `1551` only. `1441` is excluded from every 5v5 stat.
- Coincidental penalties (Rule 19.1): when exactly one minor penalty per team occurs at the same time with no other penalties in effect, the teams play 4v4. Penalties cancel by total count, not by type. `resources/Rules Coincidental Penalties.md` has the rule and the Table 13 examples.
- Other cases the timeline handles: several simultaneous penalties that need cancellation, and captain's choice in penalty assessment.

### On-ice shifts

- When shifts overlap at one timestamp, the departing player has priority. The incoming player starts at `startTime + 1`.
- Process one period at a time, 0 to 1200 seconds, so shifts don't overlap a period boundary.
- The raw API has no position data. Detect goaltenders from period starters and total ice time.
- The NHL shifts API often returns empty responses for 2024-25 and later. That's missing data, not an error. The fetcher scrapes the HTML Time-on-Ice reports instead. `resources/NHL API Documentation.md`, section "API Access Patterns," has the details.

### Testing

- Test computations, not callbacks. For each new feature, add a targeted test for the pandas or math logic it touches. Full Dash callback tests aren't needed.
- Use synthetic data. Build small DataFrames in tests instead of reading real data files. `test_player_metrics.py` and `test_deployment_metrics.py` show the pattern.
- Shared metric logic lives in `browser/metrics.py`. Both `build_league_db.py` and `filters.py` use the wPPI, wPPI+, and `avg_toi_share` calculation there. Change `metrics.py`; never duplicate metric logic.

## Keep the documents in sync

Several documents describe the same behavior. A change updates every document its row names, in the same commit.

| A change to | Also update |
|---|---|
| A file or folder added, moved, or removed | `AGENTS.md` "Files", and `README.md` if it describes it |
| How data is built, published, or reaches the site | `README.md` "How the Data Gets Built" and "Deployment", `AGENTS.md` "Commands", `docs/commands.md` |
| A command, script, or its arguments | `docs/commands.md`, and `AGENTS.md` "Commands" if it's listed there |
| A secret, key, or where one is kept | `README.md` "Deployment", and `SECURITY.md` once it exists |
| A dependency or its pin | the comment beside it in `pyproject.toml` or `browser/requirements.txt`, and `AGENTS.md` "Technical stack" for a new one |
| A stat's definition | `GLOSSARY.md`, and the browser's glossary in `browser/glossary.py` |
| A known gap in the data | `docs/data-limitations.md` |
| A decision answered | `DECISIONS.md` |

Before committing, search the documents outside `docs/versions/`, `docs/context/`, `docs/plans/`, `docs/history.md`, and `research/*/docs/` for every name the change added, renamed, or removed, and fix each match that disagrees with the code.

## External references

- NHL API reference: https://github.com/Zmalski/NHL-API-Reference
- nhl-api-py: https://github.com/coreyjs/nhl-api-py
- Hockey-Scraper (archived; the reference for the HTML fallback): https://github.com/HarryShomer/Hockey-Scraper
- TopDownHockey tutorials: https://github.com/TopDownHockey/TopDownHockey_Scraper
