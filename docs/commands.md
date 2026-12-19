# NHL Project Commands

## Data Download

### nhlgame.py - Download game data from NHL API
```bash
# Download boxscores, plays, meta for game range
uv run python pipeline/nhlgame.py 1 100

# Download shift data for game range
uv run python pipeline/nhlgame.py shifts 1 100

# Download a single game
uv run python pipeline/nhlgame.py 828 828

# Download today's games
uv run python pipeline/nhlgame.py today
```

## Tools

### gamecheck.py - Check for missing/empty data files
```bash
uv run python pipeline/gamecheck.py 2025
```

### flatten_plays.py - Flatten play-by-play data to CSV
```bash
# Single game
uv run python pipeline/flatten_plays.py 153 2025

# Range of games
uv run python pipeline/flatten_plays.py 1 100 2025
```

### discover_test_games.py - Find games with specific scenarios for testing
```bash
uv run python pipeline/discover_test_games.py
```

## Timeline Generation

### generate_timeline.py - Generate second-by-second situation timelines
```bash
# Single game
uv run python pipeline/timelines/generate_timeline.py 591 2025

# Batch mode
uv run python pipeline/timelines/generate_timeline.py 1 100 2025
```

## Competition Scores

### compute_competition.py - Per-skater competition difficulty scores (5v5)
Requires timeline and plays data for the game. Outputs `comp_fwd` and `comp_def`
(mean 5v5 TOI of opposing forwards/defensemen) for every skater.
```bash
# Single game
uv run python pipeline/competition/compute_competition.py 1 2025

# Range of games
uv run python pipeline/competition/compute_competition.py 1 900 2025
```
Output: `data/{season}/generated/competition/{gameId}.csv`

## Common Operations

### Regular DB update — the daily pipeline (fetch finished games, generate, rebuild DB)
It runs on mininet at 05:00 Eastern, from a systemd timer. To start a run by hand, on mininet:
```bash
systemctl --user start nhl-pipeline.service
journalctl --user -u nhl-pipeline.service   # its output
```

### Bring the laptop's data up to date with mininet
```bash
./pipeline/mirror-data.sh
```
mininet is the only writer of the season folders. The laptop's `data/` is a mirror, so
don't run the fetch or generation commands on this page against it; point `NHL_DATA_DIR`
at a scratch copy instead.

### Re-check recent games for corrections

```bash
# On mininet. A timer runs this at 16:00 every day (26 minutes for 53 games)
systemctl --user start --no-block nhl-recheck.service
journalctl --user -u nhl-recheck.service
# On the laptop, against a scratch copy of the data, a shorter window
NHL_DATA_DIR=<scratch copy> NHL_SEASON=2026 python pipeline/recheck.py --days 2
```
Fetches each game of the last 7 days again and logs what the NHL changed since the version seen last. Results are in `data/<season>/recheck/` and `data/<season>/logs/recheck/<date>.md`, and `mirror-data.sh` prints the latest summary. It changes no raw or derived file.

### Recalculate and reprocess all games — full season regeneration from raw data
On mininet, in `~/nhl`:
```bash
set -a; . ~/.config/nhl/pipeline.env; set +a
uv run python pipeline/orchestrator/sync_season.py 2025
```
Runs all generation steps in order: flatten boxscores → flatten plays → fetch players →
generate timelines → compute competition → backfill players → build league DB.
Raw data (boxscores, plays, meta, shifts) must already be downloaded.

### Start the browser app
```bash
uv run python browser/app.py
```

### Publish the site's data by hand
The daily run does this after each successful run. On mininet, in `~/nhl`:
```bash
set -a; . ~/.config/nhl/pipeline.env; set +a
uv run --no-sync python pipeline/publish_data.py
```
It refuses, and uploads nothing, when a deploy check fails or the 2026 `league.db` holds fewer games than the published set.

### Build one season's play files
Writes `plays.parquet`, `timelines.parquet`, and `rosters.parquet` for the public play bucket (v3.6.0) into a folder. It refuses, and writes nothing, when a scored game lacks flattened plays, a timeline, or a play log, or when an event repeats or a number doesn't parse. A full season takes about 30 seconds on the laptop and about 3 minutes on mininet. Point the output outside `data/`:
```bash
uv run --no-sync python pipeline/play_files.py 2026 /tmp/play-files/2026
```

### Publish the play files by hand
The daily run does this after the site's publish. On mininet, in `~/nhl`, with `PLAY_BUCKET_NAME` in `pipeline.env` and the settings exported as above:
```bash
uv run --no-sync python pipeline/publish_data.py --plays
uv run --no-sync python pipeline/publish_data.py --plays --seasons 2023 2024 2025 2026
```
The first rebuilds the default season and copies every other published season from the current set; the second rebuilds the seasons it names. It refuses, and uploads nothing, when a build fails or a season holds fewer games than the published set. It also uploads `pipeline/play_bucket_README.md` as the bucket's `README.md`.

### See what the bucket holds
On mininet, with the settings exported as above:
```bash
uv run --no-sync python -c "from browser.data_store import store_from_env; print(store_from_env().list_keys(''))"
```

### Fly
```bash
./pipeline/mirror-data.sh
./browser/sync-runtime-data.sh
fly deploy --remote-only
```
A deploy ships code and the baked fallback copy of the data. New data reaches the site without one.