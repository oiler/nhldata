# v3.5.0: The live site updates itself

**Created:** 2026-12-01 09:21

Part 1 of the `ROADMAP.md` milestone "Keep the live site current, and publish the play data." After each daily run, mininet publishes the site's data files to Fly's object storage (Tigris), and the app downloads a newer set when it sees one. Today the data is baked into the Docker image, so `app.nhldata.org` shows new games only after oiler deploys from the laptop.

Rulings: Decision Queue D128 (publish to object storage; the app pulls; code deploys stay manual), D129 (one milestone with the play data, mininet uploads), D130 (the site's data in a private bucket), D79 (code deploys stay on the laptop), and D76 (mininet is the only writer of season data).

**Status:** shipped 2026-12-14. Built 2026-12-01 to 12-13 from the design oiler accepted on 2026-12-01; every human test passed. Parts 2 and 3, the play files with their viewer and the game page's play table, are later releases and aren't designed here.

## What the release changes

Filled in as the work lands.

- **Step 1, the manifest.** `browser/data_manifest.py` builds and writes the manifest; standard library only, so `browser/sync-runtime-data.sh` runs it by path with `python3 -I` as its last step. Each season entry carries the scored-game count beside `games_through`, so the publish's game-count check reads the published manifest instead of downloading the published `league.db`. The module also names the five required paths, the same five the Dockerfile guard checks. `browser/runtime_data/manifest.json` is gitignored.
- **Step 2, the publish.** `pipeline/publish_data.py`, not wired into the service. Storage sits behind `browser/data_store.py`: `S3Store` (boto3, imported only when a bucket is configured) and `FolderStore` for the tests. The sync script takes `SYNC_SET_ID`, so the staged manifest carries the publish's set id. Besides the game-count check, the publish also refuses a set id that isn't newer than the published one. `S3Store`'s not-found handling was checked against botocore's stubber; the real bucket is exercised in the human test.
  - **boto3 is not in `pyproject.toml` yet.** `uv lock` with boto3 downgrades `python-dateutil` from 4.0.0 to 2.9.0.post0, because botocore requires `python-dateutil<3`. mininet's `uv sync --frozen` before the 05:00 run would apply that to the daily run's environment, which this step must not change. The change is held for oiler's ruling; until then a hand publish runs with `uv run --no-sync --with boto3`.
- **Step 3, the refresh.** `browser/data_refresh.py`, installed in `browser/app.py`; off unless `DATA_DIR` and `BUCKET_NAME` are set. `runtime_paths.data_root()` returns the active set's folder, and falls back to the baked copy if that folder is gone, which can happen when the other worker is two sets ahead and prunes it. The check interval uses wall-clock time, which keeps counting while the Fly machine is suspended. A manifest must also list the five required files. The module logs its own INFO lines to stderr, because gunicorn doesn't configure Python logging. `boto3==1.44.16` is in `browser/requirements.txt` for the image.
  - When both workers start at the same moment, both download before one wins the rename; the loser verifies the winner's folder and uses it. On a normal morning the checks are minutes apart and the second worker finds the finished folder.
- **Step 6, publish after each run.** `nhl-pipeline.service` runs `pipeline/publish_data.py` as `ExecStartPost`. The same commit adds `boto3` to `pyproject.toml` and refreshes `uv.lock` (D138): boto3 1.44.23 and its dependencies, `python-dateutil` 4.0.0 to 2.9.0.post0; numpy stays 2.3.5. D139 kept boto3 in the app. On mininet, `uv sync` also removed `tzdata`, which only `python-dateutil` 4.0.0 required; pandas needs it only on Windows, the code uses no `zoneinfo` or `tz_*` calls, and Ubuntu supplies the system time zone files. oiler ran `daemon-reload` on 2026-12-13 and the unit shows the `ExecStartPost` line.

## Design

### What exists today

- **The published set.** `browser/sync-runtime-data.sh` copies seven files from `data/` into `browser/runtime_data/`, after checking them: `2026/league.db` and `2026/player_bursts.csv` (required), `2025/league.db` and `2025/player_bursts.csv` (optional, left out when a check fails), `2024/league.db`, `2025/edm.db`, and `goalies.db`. Together they're about 55 MB. Only `2026/league.db`, about 2.6 MB, changes each day.
- **The checks.** `browser/verify_runtime_data.py` checks each `league.db` for its required tables and for `birthDate` coverage, and each burst file for coverage of the season's skaters (80% or more). The sync script also checks that `goalies.db` holds both situation cuts. The Dockerfile's `RUN` guard then fails the build when a required file is missing or empty.
- **How the app finds data.** In the image, `DATA_DIR` is `/app/browser/runtime_data`, and `browser/runtime_paths.py` builds every path from it. `browser/db.py` opens a new SQLite connection for each query, so a replaced file is read by the next query.
- **One cache.** `browser/burst_data.py` loads each season's burst file once and keeps it for the life of the process (`bursts_for`, an `lru_cache`). `browser/pages/skaters.py` loads every ready season at import, so a bad burst file stops the app from starting.
- **The machine.** One Fly machine with 512 MB of memory, running gunicorn with 2 workers. It suspends when idle and resumes on the next request, so a timer inside the app doesn't run while it's suspended.
- **The data date.** The season bar shows "Games through <date>" from `league.db` (`browser/filters.py`, `data_through`), so it follows whichever file the app is reading.

### Storage

- One private Tigris bucket for the site's data (D130). oiler creates it with `fly storage create`, which also sets `BUCKET_NAME`, `AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, and `AWS_SECRET_ACCESS_KEY` as secrets on the app.
- Two access keys, each limited to this bucket:
  - A `ReadOnly` key for the app. It replaces the key `fly storage create` sets, so the running site can't write or delete.
  - A `ReadWrite` key for mininet, kept in `~/.config/nhl/pipeline.env`.
- Layout in the bucket:
  - `sets/<set id>/<file path>`: one folder per published set, holding the seven files at the same paths the image uses. The set id is the publish time in UTC, such as `20261201T104012Z`.
  - `manifest.json`: names the current set. It's written last, so a reader never sees a manifest for a set that isn't fully uploaded.
- The publish step deletes sets older than the newest three.

### The manifest

One generator writes it, in a new module both sides use, `browser/data_manifest.py`:

- `set_id`: the publish time, which also orders sets.
- `files`: for each file, its path, size in bytes, and SHA-256.
- `seasons`: for each season in the set, the date of its latest scored game, so a person reading the manifest can see how current it is.

`browser/sync-runtime-data.sh` also writes this manifest into `browser/runtime_data/`. The image then knows the set id of its own baked copy, and the app can tell whether storage holds something newer.

### Publish, on mininet

A new script, `pipeline/publish_data.py`, run after the daily run succeeds.

1. **Stage and check.** It runs `browser/sync-runtime-data.sh` with `SYNC_SRC` set to the data folder and `SYNC_DST` set to a staging folder, so the published set passes exactly the checks a deploy passes. A failed required check ends the publish with nothing uploaded.
2. **Refuse to go backward.** It reads the current manifest from the bucket. If the staged 2026 `league.db` holds fewer games than the published one, it stops. A rebuild that lost games must not replace a good set.
3. **Upload.** It uploads the files to `sets/<set id>/`, checks each object's size, then writes `manifest.json`.
4. **Prune.** It deletes sets older than the newest three.

It's wired into the service as `ExecStartPost`, so it runs only when the runner exits 0, and a failed publish marks the service failed. `pipeline/mirror-data.sh` already warns when the last run failed, which is how a stalled site shows until notifications are built.

The script needs an S3 client. `boto3` is added to `pyproject.toml`; it's pure Python and doesn't touch the numpy pin (D80).

### Refresh, in the app

A new module, `browser/data_refresh.py`.

- **Off unless configured.** With no bucket settings in the environment, the app behaves exactly as it does today and reads the baked copy. Local dev, CI, and an image deployed before the secrets exist are unaffected.
- **Where a downloaded set lives.** `/tmp/nhl-data/<set id>/`, outside the image's own files. `runtime_paths.data_root()` returns the active set's folder in production, and the baked folder when no set has been downloaded.
- **When it checks.** On a request, when the last check was more than 10 minutes ago, and once when a worker starts. The check runs in a background thread, so no request waits on storage. A request-driven check is what works on a machine that suspends.
- **What a check does:**
  1. Read `manifest.json`. Stop if its set id isn't newer than the active set's.
  2. Validate it. Every path must be one of the seven known paths, and every size must be under a fixed limit. A manifest that names anything else is rejected whole, so a bad manifest can't write outside the set folder or fill the disk.
  3. Download into a temporary folder. A file whose SHA-256 matches the active set's copy is copied from disk, not downloaded, so a normal morning transfers one 2.6 MB file.
  4. Check every file's size and SHA-256. Any mismatch discards the download and leaves the active set alone.
  5. Rename the temporary folder to its set id, make it the active set, and clear the burst cache.
- **Two workers.** Each worker checks on its own. The first to finish downloads the set; the second finds the finished folder, verifies it, and switches. A set folder is complete only once it's renamed, so a half-downloaded one is never used.
- **Old sets.** The previous set stays on disk so requests already running finish against it. Sets older than that are deleted.
- **Failure.** Any error is logged and the active set stays in place. The next check is 10 minutes later.

### What keeps a bad set from being served

- mininet publishes only a set that passed the deploy checks, and never one with fewer games than the last.
- The manifest is written after the files, so a partial upload is invisible.
- The app accepts only known paths, and switches only after every checksum matches.
- The image still carries a checked, baked copy, and the Dockerfile guard is unchanged, so the app starts and serves data when storage can't be reached.
- Bucket credentials are Fly secrets and a mode-600 file on mininet. Neither is in the repository.

### What this release doesn't do

- No play files, viewer, or play table. Those are parts 2 and 3.
- No change to code deploys: oiler still approves each one, from the laptop.
- No Edge refresh. The published burst file is whatever mininet holds, and the publish refuses a required season whose burst file covers under 80% of its skaters. When that happens the site stops updating until the Edge fetch is rerun on mininet. The `ROADMAP.md` milestone "Scheduled and on-demand Edge refresh" removes that manual step.
- No notification. A failed publish shows as a failed service in the mirror's output.

### Things to measure during the build

- **Memory.** `boto3` adds to each worker's footprint on a 512 MB machine. Measure the app's memory with and without it. If it's tight, import it only inside the refresh, or use a smaller S3 client.
- **Swap under load.** Confirm a page that's mid-request when the set changes finishes without an error.

### Order of work

Each step is one commit on `master` with the full test suite passing. mininet pulls `master` before every 05:00 run, so no commit may change what the daily run does until step 6.

1. The manifest module, and `sync-runtime-data.sh` writes a manifest into `runtime_data/`. No behavior changes.
2. `pipeline/publish_data.py` and its tests, with `boto3` in `pyproject.toml`. Not wired into the service.
3. `browser/data_refresh.py`, the `runtime_paths` change, and their tests. Off without bucket settings.
4. oiler creates the bucket and the two keys, as the section "oiler's steps" lists.
5. Publish once by hand from mininet. oiler approves a deploy of the new app code. Confirm the app downloads the set.
6. Add `ExecStartPost` to the service. The next morning, confirm the site's data date moved with no deploy.

To roll back: remove the bucket secrets from the app, and it reads the baked copy again. Remove `ExecStartPost`, and mininet stops publishing.

### Tests

- The manifest: built from a folder, it lists every file with the right size and SHA-256.
- The publish: refuses when a required check fails, refuses when the game count drops, writes the manifest last, and prunes to three sets.
- The refresh, one test per rule: an older or equal set id is ignored, an unknown path rejects the manifest, an oversized file rejects it, a checksum mismatch discards the download, an unchanged file is copied and not downloaded, and a successful swap changes what `runtime_paths` returns and clears the burst cache.
- Storage sits behind one small interface, so these tests use a folder on disk in place of a bucket. The real bucket is exercised in the human test.

### oiler's steps

These need the Fly account, so oiler runs them at step 4. Check the exact flags first with `fly storage create --help`.

1. Create the private bucket, attached to the app: `fly storage create -a nhl-browser`, and name it when asked, for example `nhl-site-data`. Don't pass `--public`. This sets the four secrets on the app, which restarts the machine; the running code ignores them until the new app code is deployed.
2. Open the Tigris console with `fly storage dashboard`, and under Access Keys create two keys, each with a role on this bucket only:
   - `nhl-site-read`, role `ReadOnly`.
   - `nhl-mini-write`, role `ReadWrite`.
3. Give the app the read key, replacing the one from step 1: `fly secrets set AWS_ACCESS_KEY_ID=<id> AWS_SECRET_ACCESS_KEY=<secret> -a nhl-browser`.
4. On mininet, add the write key and the bucket to `~/.config/nhl/pipeline.env`. The build's step 2 names the variables.

## Human test

Claude runs steps 1 to 4. oiler runs steps 5 and 6.

1. From mininet, publish once by hand. The bucket holds `manifest.json` and one set folder with seven files, and each file's SHA-256 matches mininet's copy.
2. Run the new image locally with the bucket settings and a baked copy older than the published set. Within a minute of the first request, the season bar's data date matches the published set, and the logs show one download.
3. Break it on purpose, locally: point the app at a manifest that names an unknown path, then at one with a wrong checksum. Each time the app logs the rejection and keeps serving its current set.
4. With the app running locally and a page loading in a loop, publish a new set. No request fails across the swap.
5. oiler approves the deploy. The live site's data date matches the published set.
6. The next morning, with no deploy, the live site's data date has moved to the previous night's games.

Record each result under "Results."

## Results

### Step 4, the bucket and keys

- 2026-12-13: oiler created `nhl-site-data`, private and attached to `nhl-browser`, with the keys `nhl-site-read` (`ReadOnly`, set as the app's secrets) and `nhl-mini-write` (`ReadWrite`, in mininet's `pipeline.env`, mode 600). The first write key's secret was lost before it was used; it was deleted and replaced. From mininet, listing the bucket with the write key returned `[]`.

### Measured during the build (2026-12-01, local Docker image, moto as the S3 stand-in)

- **Memory.** Importing boto3 adds 27 MB to a worker and creating the S3 client 13 MB more, about 40 MB per worker and 80 MB across two. After warming the same pages, worker RSS was 99 MB each without a bucket configured and 139 to 147 MB with one; all three gunicorn processes together, about 225 MB versus 314 MB of the machine's 512 MB. Decision Queue D139 asks whether to keep boto3 in the app.
- **Swap under load.** Four loops requested `/skaters`, `/goalies`, `/teams`, and the season bar's data-date callback for 13 minutes against an image whose baked copy was one game day behind. The workers switched at start (one file downloaded, six copied, data date Nov 29 to Nov 30), and again 10 minutes after a second publish (all seven copied). 190,980 requests, every one 200; the gunicorn access log shows no other status.
- **Publish against an S3 API.** `pipeline/publish_data.py` against moto uploaded seven files and `manifest.json` and reported 435 games for 2026, matching the laptop's mirror.

### Step 5, the first publish

- 2026-12-13: the first hand publish from mininet refused: the 2026 `league.db` lacked `player_metrics` and `constants`. The daily run's 300-second limit on `build_league_db.py` (`pipeline/orchestrator/tools/build.py`) had killed the build every morning since 2026-12-11; the build took 271 seconds at the v3.3.0 cutover and grows with the season's games. The service still exited 0. The limit is now 1800 seconds, committed on its own with oiler's approval; the atomic build and a failing exit status are in `BACKLOG.md`. The live site was unaffected, since it serves the baked copy.
- 2026-12-13: rebuilt by hand on mininet, `build_league_db.py 2026` took 6 min 21 s (381 s) at 526 games. The publish then succeeded: set `20261213T142213Z`, 7 files, 526 games for 2026.

### Human test

- **1. First publish (passed, 2026-12-13).** The bucket holds `manifest.json` and set `20261213T142213Z` with seven objects; every file's SHA-256 in the manifest matches mininet's copy. The set covers 2026 games through Dec 12, 526 games.
- **3. Bad manifests (passed, 2026-12-13, local image against moto).** A manifest naming `../../app/browser/app.py` and then one with a wrong checksum for `2026/league.db`: each time both workers logged the `ManifestError` (`unknown path in manifest`, then `2026/league.db doesn't match the manifest`) and kept serving the baked set, data date Nov 29.
- **4. Swap under load (passed, 2026-12-01, local image against moto).** See "Measured during the build."

- **5. Deploy (2026-12-13).** oiler approved; Fly release v43, built with `--no-cache` from the laptop's Dec 1 mirror (baked set `20261213T143057Z`, games through Nov 30). The site answered 200 and the season bar read "Games through Nov 30, 2026". The app read the bucket with no error logged, and switched to nothing, because the baked set id is newer than the published one. After loading four pages the machine reported 209 MB available of 472 MB (`/proc/meminfo`).

- **2 and 5. The live app downloads a published set (passed, 2026-12-13).** Run on the live app instead of locally, because the read key exists only as a Fly secret. oiler published set `20261213T143452Z` from mininet. At 14:43:15 UTC, ten minutes after the workers' start-up check, worker 605 logged `downloaded 1 files, copied 6 unchanged` and switched; worker 604 found the folder on disk three seconds later, verified it, and switched without downloading. The live data date polled every 30 seconds went from "Games through Nov 30, 2026" to "Dec 12, 2026" at 14:43:48 and stayed there.

- **6. The next morning, with no deploy (passed, 2026-12-14).** The 05:00 run finished at 05:40 with `Result=success`; `ExecStartPost` published set `20261214T104036Z` with 530 games for 2026. `build_league_db.py` finished inside the new 1800-second limit; `fetch_players` timed out as it does every day. At 14:12 UTC the live season bar read "Games through Dec 13, 2026", and the latest Fly release was still v43.

## Close-out

- [x] Every file in this folder listed under "This folder" (the folder holds only this README), and the human test recorded under "Results"
- [x] The version added to `CHANGELOG.md`
- [x] The milestone's row and log entry added to `docs/history.md`
- [x] Part 1 marked done in the `ROADMAP.md` milestone, which stays open for parts 2 and 3
- [x] The release commit tagged, with a GitHub Release: the commit that adds the version to `CHANGELOG.md`
