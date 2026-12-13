# Decisions

The project's rulings, one entry each. Controlling: `AGENTS.md` names this file.

**This file is append-only.** Add a new entry at the end; never rewrite an old one. To reverse or narrow a decision, add an entry that names the one it replaces. The only change allowed to an old entry is one appended line that points forward, such as `- **Replaced:** by D129, in part`.

- **Numbers.** Entries keep the number the decision has in oiler's Decision Queue (D1, D2, ...), so a release record that cites "D128" finds it here. The scaffold's `DEC` prefix isn't used, because the queue's numbers came first.
- **Where decisions are made.** oiler answers in the Decision Queue or in chat. When an nhl decision is answered, the session that raised it appends the ruling here in the same change as the work it governs.
- **What's here.** Started 2026-12-13 with the 22 decisions the project's documents cite. Earlier queue entries that nothing cites weren't copied.

## Entries

### D36 (2026-11-17): The morning job's connection failures

- **Ruling:** Deferred. The job moves to an always-on Linux machine after the code restructure, instead of retrying inside the run.
- **Why:** The failures came from the laptop sleeping at 08:00; a machine that's always on removes the cause.
- **Replaced:** by D75 to D81, the move to mininet.

### D37 (2026-11-17): Order of the docs migration, season toggle, and code restructure

- **Ruling:** The docs migration first, then the season toggle as v3.1.0 on the current code layout, then the code restructure as its own release with no behavior change.
- **Why:** The season-toggle plan was reviewed against the current paths, and the deployed site couldn't show 2026-27 until the toggle shipped.

### D40 (2026-11-17): What goes in ROADMAP.md and what goes in BACKLOG.md

- **Ruling:** Sequenced, committed work goes in `ROADMAP.md`. `docs/opportunities.md` and `docs/ideas/` fold into `BACKLOG.md`, the one not-promised list. The code restructure goes on the roadmap after the season toggle.
- **Why:** The scaffold treats `ROADMAP.md` as controlling and `BACKLOG.md` as not promised.

### D50 (2026-11-17): Trunk-based development

- **Ruling:** Work one change at a time on `master`. Claude commits and pushes each change once its tests pass, and pauses for oiler's approval before every Fly deploy.
- **Why:** oiler's answer, replacing the recommended per-task commits on a feature branch: keep things clean, one thing at a time.

### D57 (2026-11-19): The browser keeps its own data-path lookup

- **Ruling:** `browser/runtime_paths.py` keeps its own root lookup, gated behind local mode, instead of importing `pipeline.paths`. A test checks that the root it finds holds `pyproject.toml`.
- **Why:** Dependencies then run one way, pipeline to browser, and the image can't fail on a missing pipeline import.
- **Replaces:** D55.

### D75 (2026-11-22): The always-on machine

- **Ruling:** mininet, a Mac mini at home running Ubuntu, reached over Tailscale, runs the daily pipeline.
- **Why:** A home address avoids nhl.com refusing data-centre requests, at no monthly cost.

### D76 (2026-11-23): Who writes which data

- **Ruling:** mininet is the only writer of every `data/<season>/` folder, for all seasons. The laptop keeps a read-only mirror, pulled with `pipeline/mirror-data.sh`, and is the only writer of `data/generated/`, which it pushes back. Laptop work that needs to write season data points `NHL_DATA_DIR` at a scratch copy.
- **Why:** One rule that never changes at a season rollover, and two copies of every file.

### D77 (2026-11-23): How the daily run is scheduled, and how code reaches mininet

- **Ruling:** A systemd timer with catch-up. Each run pulls `master`, runs `uv sync`, then the runner. Settings come from one environment file outside the repository, `~/.config/nhl/pipeline.env`.
- **Why:** A timer runs a missed job after a restart, keeps output in the journal, and can trigger a failure hook. Pulling before each run keeps the rule that whatever is on `master` runs next.
- **Replaced:** in part by D81, the run time.

### D78 (2026-11-23): How oiler hears about each run

- **Ruling:** Backlogged. The run's log on mininet is enough for now; a notification sent by the runner itself is in `BACKLOG.md`.
- **Why:** oiler's answer: as long as the information is on mininet, notifications can wait.

### D79 (2026-11-23): Code deploys stay on the laptop

- **Ruling:** The move to mininet moves only the pipeline. Fly deploys stay on the laptop, by hand, with oiler's approval.
- **Why:** One change at a time; an unattended deploy took the site down in July 2026.

### D80 (2026-11-23): numpy stays below 2.4

- **Ruling:** Use mininet and pin numpy to the 2.3 series in `pyproject.toml`.
- **Why:** mininet's Core 2 Duo lacks SSE4.2 and POPCNT, and numpy 2.4 refuses to import there.

### D81 (2026-11-23): The daily run starts at 05:00 Eastern

- **Ruling:** 05:00 Eastern.
- **Why:** After the latest games end (about 01:30) and mininet's 04:00 restart window, before its 06:00 to 07:00 update window.
- **Replaces:** D77's 08:00, in part.

### D82 (2026-11-23): A second run that re-checks recent games

- **Ruling:** Its own roadmap milestone, after the move to mininet. The first version stores a checksum of each game's play-by-play, fetches recent games again on a second timer, and logs which ones changed before anything is rebuilt.
- **Why:** The move stays a pure move, and nobody has measured how often the NHL corrects a finished game.

### D83 (2026-11-24): Python 3.12 on mininet

- **Ruling:** Accept one stored value in 13,571 moving by 0.0001, and run the pipeline on Python 3.12.
- **Why:** The 3.12 value is the more accurate one, and the image and CI already run 3.12.

### D108 (2026-11-27): Play-by-play CSVs in the deploy image

- **Ruling:** Withdrawn before it was built.
- **Replaced:** by D109.

### D109 (2026-11-28): Play data in object storage

- **Ruling:** Play-by-play goes to a public Tigris bucket as one Parquet file per season, read in the visitor's browser by a separate viewer and by the game page. Planned as a roadmap milestone after the mininet cutover; the first step is building the Parquet files locally and browsing them with DuckDB.
- **Why:** About 1,700 CSVs become a few MB, the image doesn't grow, and the viewer needs no server.
- **Replaces:** D108.
- **Replaced:** in part by D129, which moves the upload from the laptop to mininet.

### D110 (2026-11-28): Testing on a phone before a deploy

- **Ruling:** Run the local app over Tailscale or the home Wi-Fi and open it on the phone, never with `debug=True` while it listens on the network. Revisit a Fly staging app if a deploy-only problem recurs.
- **Why:** Free and immediate; Chrome at phone width can't reproduce WebKit.

### D128 (2026-12-01): How the live site stays current

- **Ruling:** mininet publishes the site's data files to Fly's object storage (Tigris) after each successful run, with a manifest, and the app downloads a newer set when it sees one. Code deploys stay manual, with oiler's approval.
- **Why:** A daily `fly deploy` from mininet would ship every push to `master` unapproved, because mininet pulls `master` before each run.

### D129 (2026-12-01): Play data and site data in one milestone

- **Ruling:** One milestone, with mininet uploading both, in three parts that ship on their own: the site's data files, the per-season play files and their viewer, and the play table on the game page.
- **Why:** One bucket setup, one write key, one publish step with one set of checks.

### D130 (2026-12-01): Two buckets

- **Ruling:** A public bucket for the play files and a private one for the site's databases, read by the app with its own key.
- **Why:** A public bucket would let anyone download the whole database in one request.

### D138 (2026-12-13): When boto3 joins the daily run's packages

- **Ruling:** boto3 goes into `pyproject.toml` and `uv.lock` in v3.5.0 step 6's commit, with the publish step, not in step 2.
- **Why:** Locking boto3 moves `python-dateutil` from 4.0.0 to 2.9.0.post0, and nothing was to change the daily run before step 6.

### D139 (2026-12-13): boto3 stays in the app

- **Ruling:** Keep boto3 in the app image and watch Fly's memory after the deploy.
- **Why:** It adds about 80 MB across two workers, and the machine still had about 200 MB available.
