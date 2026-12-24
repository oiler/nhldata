"""The manifest that describes one set of the site's data files (v3.5.0).

A set is the seven files browser/sync-runtime-data.sh puts in runtime_data/.
The manifest names the set and lists each file's path, size, and SHA-256, so a
reader can check a copy file by file. Three places use it:

- browser/sync-runtime-data.sh writes one into runtime_data/, so the image
  knows the set id of its baked copy.
- pipeline/publish_data.py uploads a staged set and its manifest to storage.
- browser/data_refresh.py reads the published manifest and downloads a newer set.

Standard library only: the sync script runs this file by path with
`python3 -I`, outside the installed package.

CLI:  python3 -I browser/data_manifest.py <folder> [set id]
"""

import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

MANIFEST_NAME = "manifest.json"

# Every file a set may hold, at the paths the image uses. Keep in step with
# browser/sync-runtime-data.sh: a season rollover changes both.
KNOWN_PATHS = (
    "2023/league.db",
    "2023/player_bursts.csv",
    "2024/league.db",
    "2024/player_bursts.csv",
    "2025/edm.db",
    "2025/league.db",
    "2025/player_bursts.csv",
    "2026/league.db",
    "2026/player_bursts.csv",
    "goalies.db",
)

# The files the Dockerfile guard requires. A set without any of them is never served.
REQUIRED_PATHS = (
    "2025/edm.db",
    "2026/league.db",
    "2026/player_bursts.csv",
    "goalies.db",
)

# The publish time in UTC. Sorting set ids as strings sorts them by time.
SET_ID_RE = re.compile(r"\d{8}T\d{6}Z")


def new_set_id(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def season_summary(db_path) -> dict:
    """The latest scored game's date and the scored-game count in a league.db.

    The same query as browser/filters.py data_through, so the manifest agrees
    with the date the season bar shows.
    """
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        through, games = con.execute(
            "SELECT MAX(gameDate), COUNT(*) FROM games WHERE awayTeam_score IS NOT NULL"
        ).fetchone()
    finally:
        con.close()
    return {"games_through": through, "games": games}


def build_manifest(folder, set_id: str) -> dict:
    folder = Path(folder)
    files = []
    seasons = {}
    for rel in KNOWN_PATHS:
        path = folder / rel
        if not path.is_file():
            continue
        files.append({"path": rel, "size": path.stat().st_size, "sha256": sha256_file(path)})
        season, _, name = rel.partition("/")
        if name == "league.db":
            seasons[season] = season_summary(path)
    return {"set_id": set_id, "files": files, "seasons": seasons}


def write_manifest(folder, set_id: str | None = None) -> dict:
    """Build the folder's manifest and write it to <folder>/manifest.json."""
    folder = Path(folder)
    manifest = build_manifest(folder, set_id or new_set_id())
    tmp = folder / f".{MANIFEST_NAME}.tmp"
    tmp.write_text(json.dumps(manifest, indent=2) + "\n")
    os.replace(tmp, folder / MANIFEST_NAME)
    return manifest


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("usage: data_manifest.py <folder> [set id]")
    set_id = sys.argv[2] if len(sys.argv) == 3 else None
    if set_id is not None and not SET_ID_RE.fullmatch(set_id):
        sys.exit(f"bad set id {set_id!r}: expected YYYYMMDDTHHMMSSZ")
    m = write_manifest(sys.argv[1], set_id)
    print(f"manifest: set {m['set_id']}, {len(m['files'])} files")
