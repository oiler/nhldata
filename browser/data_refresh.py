"""Download a newer published data set and switch the app to it (v3.5.0).

docs/versions/3.5.0/README.md, "Refresh, in the app," is the design. In short:

- Off unless configured: it runs only in the image (DATA_DIR set) with a
  bucket configured (BUCKET_NAME). Otherwise the app reads its baked copy.
- A check runs in a background thread when a worker starts, and on a request
  when the last check was more than 10 minutes ago. Elapsed time is wall-clock
  time, which keeps counting while the Fly machine is suspended.
- A check reads manifest.json, validates it, and downloads a newer set into a
  temporary folder under /tmp/nhl-data. A file whose SHA-256 matches the active
  set's copy is copied from disk instead. Every file's size and SHA-256 must
  match before the folder is renamed to its set id and becomes the active set.
- Each gunicorn worker checks on its own. A renamed folder is complete, so the
  second worker verifies it and switches without downloading.
- The previous set stays on disk for requests already running against it;
  older sets are deleted. Any error is logged and the active set stays.
"""

import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path

from browser import runtime_paths
from browser.data_manifest import (KNOWN_PATHS, MANIFEST_NAME, REQUIRED_PATHS, SET_ID_RE,
                                   sha256_file)

logger = logging.getLogger(__name__)

CHECK_INTERVAL = 600  # seconds
CACHE_ROOT = Path("/tmp/nhl-data")
# The largest file today, 2025/edm.db, is about 35 MB.
MAX_FILE_BYTES = 200 * 1024 * 1024
STALE_TMP_SECONDS = 3600
_SHA_RE = re.compile(r"[0-9a-f]{64}")


class ManifestError(Exception):
    """A manifest, or the set it names, that must not be served."""


def validate_manifest(m) -> dict:
    """Raise ManifestError unless `m` names a known set id and only known paths
    with sane sizes and checksums, including every required file."""
    if not isinstance(m, dict) or not isinstance(m.get("set_id"), str) \
            or not SET_ID_RE.fullmatch(m["set_id"]):
        raise ManifestError(f"bad set id in manifest: {m.get('set_id') if isinstance(m, dict) else m!r}")
    files = m.get("files")
    if not isinstance(files, list):
        raise ManifestError("manifest has no file list")
    seen = set()
    for f in files:
        path = f.get("path") if isinstance(f, dict) else None
        if path not in KNOWN_PATHS or path in seen:
            raise ManifestError(f"unknown path in manifest: {path!r}")
        seen.add(path)
        size = f.get("size")
        if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_FILE_BYTES:
            raise ManifestError(f"bad size for {path}: {size!r}")
        if not isinstance(f.get("sha256"), str) or not _SHA_RE.fullmatch(f["sha256"]):
            raise ManifestError(f"bad sha256 for {path}")
    missing = [p for p in REQUIRED_PATHS if p not in seen]
    if missing:
        raise ManifestError(f"manifest lacks required files: {', '.join(missing)}")
    return m


def verify_folder(folder: Path, m: dict) -> None:
    for f in m["files"]:
        p = folder / f["path"]
        if not p.is_file() or p.stat().st_size != f["size"] or sha256_file(p) != f["sha256"]:
            raise ManifestError(f"{f['path']} doesn't match the manifest of set {m['set_id']}")


def _read_manifest(folder: Path):
    try:
        return validate_manifest(json.loads((folder / MANIFEST_NAME).read_text()))
    except (OSError, ValueError, ManifestError):
        return None


def _clear_caches():
    from browser.burst_data import bursts_for

    bursts_for.cache_clear()


def _thread(fn):
    threading.Thread(target=fn, name="data-refresh", daemon=True).start()


class Refresher:
    def __init__(self, store, baked_dir, cache_root=CACHE_ROOT, *, on_switch=_clear_caches,
                 clock=time.time, spawn=_thread):
        self.store = store
        self.baked = Path(baked_dir)
        self.cache_root = Path(cache_root)
        self.on_switch = on_switch
        self.clock = clock
        self.spawn = spawn
        self._lock = threading.Lock()
        self._running = False
        self._last_check = None
        baked_manifest = _read_manifest(self.baked)
        self.active_id = baked_manifest["set_id"] if baked_manifest else ""
        self.active_dir = self.baked
        self.active_manifest = baked_manifest
        self.previous_dir = None

    def maybe_check(self) -> None:
        """Start a background check unless one is running or ran in the last 10 minutes."""
        now = self.clock()
        with self._lock:
            if self._running or (self._last_check is not None
                                 and now - self._last_check < CHECK_INTERVAL):
                return
            self._running = True
            self._last_check = now
        self.spawn(self._run)

    def _run(self) -> None:
        try:
            self.check()
        except Exception:
            logger.exception("data refresh: check failed; still serving set %s",
                             self.active_id or "baked")
        finally:
            with self._lock:
                self._running = False

    def check(self) -> bool:
        """Switch to the published set when it's newer. True when it switched."""
        raw = self.store.get_bytes(MANIFEST_NAME)
        if raw is None:
            return False
        try:
            m = json.loads(raw)
        except ValueError as e:
            raise ManifestError(f"manifest isn't JSON: {e}") from None
        validate_manifest(m)
        set_id = m["set_id"]
        if set_id <= self.active_id:
            return False

        self.cache_root.mkdir(parents=True, exist_ok=True)
        target = self.cache_root / set_id
        if target.is_dir():
            verify_folder(target, m)
            logger.info("data refresh: set %s already on disk; verified", set_id)
        else:
            self._download(m, target)
        self._switch(set_id, target, m)
        return True

    def _download(self, m: dict, target: Path) -> None:
        set_id = m["set_id"]
        tmp = Path(tempfile.mkdtemp(prefix=".tmp-", dir=self.cache_root))
        try:
            active = {f["path"]: f["sha256"] for f in (self.active_manifest or {}).get("files", [])}
            downloaded = copied = 0
            for f in m["files"]:
                dest = tmp / f["path"]
                dest.parent.mkdir(parents=True, exist_ok=True)
                local = self.active_dir / f["path"]
                if active.get(f["path"]) == f["sha256"] and local.is_file():
                    shutil.copyfile(local, dest)
                    copied += 1
                else:
                    self.store.download(f"sets/{set_id}/{f['path']}", dest)
                    downloaded += 1
            verify_folder(tmp, m)
            (tmp / MANIFEST_NAME).write_text(json.dumps(m))
            try:
                os.rename(tmp, target)
            except OSError:
                # The other worker renamed its copy first. Use that one.
                if not target.is_dir():
                    raise
                verify_folder(target, m)
            logger.info("data refresh: set %s: downloaded %d files, copied %d unchanged",
                        set_id, downloaded, copied)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _switch(self, set_id: str, target: Path, m: dict) -> None:
        with self._lock:
            old_id, old_dir = self.active_id, self.active_dir
            self.previous_dir = old_dir if old_dir != self.baked else None
            self.active_id, self.active_dir, self.active_manifest = set_id, target, m
            runtime_paths.set_active_root(target)
        self.on_switch()
        logger.info("data refresh: switched from set %s to %s", old_id or "baked", set_id)
        self._prune()

    def _prune(self) -> None:
        keep = {self.active_dir, self.previous_dir}
        now = time.time()
        for d in self.cache_root.iterdir():
            if not d.is_dir() or d in keep:
                continue
            if SET_ID_RE.fullmatch(d.name) and d.name < self.active_id:
                shutil.rmtree(d, ignore_errors=True)
            elif d.name.startswith(".tmp-") and now - d.stat().st_mtime > STALE_TMP_SECONDS:
                shutil.rmtree(d, ignore_errors=True)


_refresher: Refresher | None = None


def configure_from_env() -> Refresher | None:
    """A Refresher when the app runs from the image with a bucket configured, else None."""
    if not runtime_paths.is_runtime_mode() or not os.environ.get("BUCKET_NAME"):
        return None
    from browser.data_store import store_from_env

    return Refresher(store_from_env(), Path(os.environ["DATA_DIR"]))


def maybe_check() -> None:
    if _refresher is not None:
        _refresher.maybe_check()


def install(server) -> None:
    """Check on every request (throttled to one per 10 minutes) and once now."""
    global _refresher
    _refresher = configure_from_env()
    if _refresher is None:
        return
    # gunicorn doesn't configure Python logging, so INFO lines would be
    # dropped. Send this module's lines to stderr, which Fly's logs collect.
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("[%(process)d] %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    server.before_request(maybe_check)
    _refresher.maybe_check()
