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

### Fly
```bash
fly deploy --remote-only

./browser/sync-runtime-data.sh 
```