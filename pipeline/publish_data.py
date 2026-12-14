"""Publish the site's data files to object storage after the daily run (v3.5.0).

Runs on mininet as the service's ExecStartPost, so only after a run that
exits 0. docs/versions/3.5.0/README.md, "Publish, on mininet," is the design.

1. Stage and check: run browser/sync-runtime-data.sh into a staging folder,
   so the published set passes exactly the checks a deploy passes.
2. Refuse to go backward: stop when the staged default season holds fewer
   scored games than the published one, or the set id isn't newer.
3. Upload the files to sets/<set id>/, check each object's size, then write
   manifest.json. The manifest goes last, so readers never see a partial set.
4. Prune: delete sets older than the newest three.

Settings come from the environment (~/.config/nhl/pipeline.env on mininet):
BUCKET_NAME, AWS_ENDPOINT_URL_S3, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY,
and NHL_DATA_DIR for the data folder.

With --plays it publishes the public play files instead (v3.6.0,
docs/versions/3.6.0/README.md, "Publish, on mininet") to $PLAY_BUCKET_NAME,
with the same write key: it rebuilds the listed seasons with
pipeline/play_files.py (the default season unless --seasons names others),
copies every other published season from the current set, and then uploads,
writes the manifest last, and prunes, as above.

Usage:  python pipeline/publish_data.py [--plays [--seasons 2023 2024 ...]]
Exit 0 when the set is published, 1 otherwise.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from browser.data_manifest import MANIFEST_NAME, SET_ID_RE, new_set_id
from browser.data_store import store_from_env
from browser.seasons import DEFAULT_SEASON
from browser.data_manifest import sha256_file
from pipeline.paths import data_dir, repo_root

SYNC_SCRIPT = repo_root() / "browser" / "sync-runtime-data.sh"
KEEP_SETS = 3

# The public play bucket: set files never change, so browsers may keep them;
# the manifest and README change with each publish.
PLAY_README = repo_root() / "pipeline" / "play_bucket_README.md"
PLAY_FILE_NAMES = ("plays.parquet", "timelines.parquet", "rosters.parquet")
IMMUTABLE = "public, max-age=31536000, immutable"
SHORT_LIVED = "public, max-age=300"
PARQUET_TYPE = "application/vnd.apache.parquet"


class PublishError(Exception):
    pass


def stage(src, dst, set_id: str | None = None) -> dict:
    """Run the deploy sync from `src` into `dst` and return the manifest it wrote."""
    set_id = set_id or new_set_id()
    env = {
        **os.environ,
        "SYNC_SRC": str(src),
        "SYNC_DST": str(dst),
        "SYNC_SET_ID": set_id,
        # The sync script calls python3 from PATH; make it this interpreter,
        # which has pandas for the checks.
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ.get('PATH', '')}",
    }
    r = subprocess.run(["bash", str(SYNC_SCRIPT)], env=env, capture_output=True, text=True)
    sys.stderr.write(r.stderr)
    if r.returncode != 0:
        raise PublishError(f"the sync checks failed: {r.stderr.strip().splitlines()[-1:] or r.returncode}")
    return json.loads((Path(dst) / MANIFEST_NAME).read_text())


def _games(manifest: dict, season: str):
    return (manifest.get("seasons", {}).get(season) or {}).get("games")


def publish(store, staged_dir, manifest: dict, keep: int = KEEP_SETS, log=print) -> None:
    set_id = manifest["set_id"]
    if not SET_ID_RE.fullmatch(set_id):
        raise PublishError(f"bad set id {set_id!r}")

    raw = store.get_bytes(MANIFEST_NAME)
    current = json.loads(raw) if raw else None
    staged_games = _games(manifest, DEFAULT_SEASON)
    if staged_games is None:
        raise PublishError(f"the staged set has no {DEFAULT_SEASON} league.db")
    if current:
        if current["set_id"] >= set_id:
            raise PublishError(f"set {set_id} is not newer than the published {current['set_id']}")
        published_games = _games(current, DEFAULT_SEASON)
        if published_games is not None and staged_games < published_games:
            raise PublishError(
                f"the staged {DEFAULT_SEASON} league.db has fewer games ({staged_games}) "
                f"than the published set {current['set_id']} ({published_games})")

    for f in manifest["files"]:
        key = f"sets/{set_id}/{f['path']}"
        store.upload(Path(staged_dir) / f["path"], key)
        got = store.size(key)
        if got != f["size"]:
            raise PublishError(f"{key}: uploaded size {got}, expected {f['size']}")
    store.put_bytes(MANIFEST_NAME, (json.dumps(manifest, indent=2) + "\n").encode())
    log(f"published set {set_id}: {len(manifest['files'])} files, "
        f"{DEFAULT_SEASON} games {staged_games}")

    _prune(store, set_id, keep, log)


def _prune(store, set_id: str, keep: int, log) -> None:
    sets = sorted({k.split("/")[1] for k in store.list_keys("sets/")
                   if len(k.split("/")) > 2 and SET_ID_RE.fullmatch(k.split("/")[1])})
    old = [s for s in sets[:-keep] if s != set_id]
    if old:
        store.delete([k for k in store.list_keys("sets/") if k.split("/")[1] in old])
        log(f"pruned sets: {', '.join(old)}")


def _build_plays(season_path, out_dir):
    # Imported here: mininet has no fastparquet until the play publish joins the
    # daily run (D172), and the site's publish must still load.
    from pipeline import play_files

    try:
        return play_files.build(season_path, out_dir)
    except play_files.PlayFilesError as e:
        raise PublishError(f"{Path(season_path).name} play files: {e}") from e


def publish_plays(store, seasons, data_root, set_id: str | None = None,
                  build=_build_plays, keep: int = KEEP_SETS, log=print) -> dict:
    """Rebuild `seasons`, carry the other published seasons, and publish a new set."""
    set_id = set_id or new_set_id()
    if not SET_ID_RE.fullmatch(set_id):
        raise PublishError(f"bad set id {set_id!r}")
    raw = store.get_bytes(MANIFEST_NAME)
    current = json.loads(raw) if raw else None
    if current and current["set_id"] >= set_id:
        raise PublishError(f"set {set_id} is not newer than the published {current['set_id']}")

    with tempfile.TemporaryDirectory(prefix="nhl-plays-") as tmp:
        files, built = [], {}
        for season in seasons:
            summary = build(Path(data_root) / season, Path(tmp) / season)
            built[season] = summary["plays.parquet"]["games"]
            for name in PLAY_FILE_NAMES:
                path = Path(tmp) / season / name
                files.append({"path": f"{season}/{name}", "size": path.stat().st_size,
                              "sha256": sha256_file(path), **summary[name]})
        carried = [f for f in (current or {}).get("files", [])
                   if f["path"].split("/")[0] not in built]
        games = {**{s: v["games"] for s, v in (current or {}).get("seasons", {}).items()},
                 **built}
        manifest = {"set_id": set_id, "files": sorted(files + carried, key=lambda f: f["path"]),
                    "seasons": {s: {"games": games[s]} for s in sorted(games)}}
        for season, n in built.items():
            before = _games(current or {}, season)
            if before is not None and n < before:
                raise PublishError(
                    f"{season} has fewer games ({n}) than the published set "
                    f"{current['set_id']} ({before})")

        for f in files:
            key = f"sets/{set_id}/{f['path']}"
            store.upload(Path(tmp) / f["path"], key, cache_control=IMMUTABLE,
                         content_type=PARQUET_TYPE)
            _check_size(store, key, f["size"])
    for f in carried:
        key = f"sets/{set_id}/{f['path']}"
        store.copy(f"sets/{current['set_id']}/{f['path']}", key)
        _check_size(store, key, f["size"])
    store.put_bytes("README.md", PLAY_README.read_bytes(), cache_control=SHORT_LIVED,
                    content_type="text/markdown; charset=utf-8")
    store.put_bytes(MANIFEST_NAME, (json.dumps(manifest, indent=2) + "\n").encode(),
                    cache_control=SHORT_LIVED)
    log(f"published play set {set_id}: rebuilt {', '.join(built)}; "
        f"carried {len(carried)} files; games {manifest['seasons']}")
    _prune(store, set_id, keep, log)
    return manifest


def _check_size(store, key: str, size: int) -> None:
    got = store.size(key)
    if got != size:
        raise PublishError(f"{key}: stored size {got}, expected {size}")


def _store_from_env():
    return store_from_env()


def _play_store_from_env():
    return store_from_env("PLAY_BUCKET_NAME")


def _main_plays(seasons) -> int:
    store = _play_store_from_env()
    if store is None:
        print("publish: PLAY_BUCKET_NAME is not set; nothing published", file=sys.stderr)
        return 1
    try:
        publish_plays(store, seasons or [DEFAULT_SEASON], data_dir())
    except PublishError as e:
        print(f"publish: refused: {e}", file=sys.stderr)
        return 1
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Publish data to object storage.")
    ap.add_argument("--plays", action="store_true",
                    help="publish the public play files instead of the site's data")
    ap.add_argument("--seasons", nargs="+", metavar="SEASON",
                    help="with --plays, the seasons to rebuild (default: the default season)")
    args = ap.parse_args(argv)
    if args.seasons and not args.plays:
        ap.error("--seasons needs --plays")
    if args.seasons and not all(s.isdigit() and len(s) == 4 for s in args.seasons):
        ap.error("a season is a 4-digit start year, such as 2026")
    if args.plays:
        return _main_plays(args.seasons)
    store = _store_from_env()
    if store is None:
        print("publish: BUCKET_NAME is not set; nothing published", file=sys.stderr)
        return 1
    try:
        with tempfile.TemporaryDirectory(prefix="nhl-publish-") as tmp:
            manifest = stage(data_dir(), Path(tmp) / "set")
            publish(store, Path(tmp) / "set", manifest)
    except PublishError as e:
        print(f"publish: refused: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
