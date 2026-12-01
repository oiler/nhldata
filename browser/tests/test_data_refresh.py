import hashlib
import json

import pandas as pd
import pytest

from browser import burst_data, data_refresh, runtime_paths
from browser.data_manifest import MANIFEST_NAME, REQUIRED_PATHS
from browser.data_store import FolderStore

BAKED_ID = "20261130T100000Z"
NEW_ID = "20261201T100000Z"


def _bursts_bytes(speed):
    return pd.DataFrame({"playerId": [1], "bursts_per_60": [1.0], "speed_max_mph": [speed],
                         "birth_date": ["2000-01-01"]}).to_csv(index=False).encode()


def _contents(tag):
    """One set's files. Only 2026/league.db changes between tags, like a normal morning."""
    files = {p: f"{p} same".encode() for p in REQUIRED_PATHS}
    files["2026/league.db"] = f"league {tag}".encode()
    files["2026/player_bursts.csv"] = _bursts_bytes(20.0 if tag == "baked" else 30.0)
    return files


def _manifest(set_id, files):
    return {"set_id": set_id, "seasons": {},
            "files": [{"path": p, "size": len(b), "sha256": hashlib.sha256(b).hexdigest()}
                      for p, b in sorted(files.items())]}


def _write_set(folder, set_id, files):
    for p, b in files.items():
        (folder / p).parent.mkdir(parents=True, exist_ok=True)
        (folder / p).write_bytes(b)
    m = _manifest(set_id, files)
    (folder / MANIFEST_NAME).write_text(json.dumps(m))
    return m


class CountingStore(FolderStore):
    def __init__(self, root):
        super().__init__(root)
        self.downloads = []

    def download(self, key, dest):
        self.downloads.append(key)
        super().download(key, dest)


def _publish(store, set_id, files, manifest=None):
    for p, b in files.items():
        store.put_bytes(f"sets/{set_id}/{p}", b)
    m = manifest or _manifest(set_id, files)
    store.put_bytes(MANIFEST_NAME, json.dumps(m).encode())
    return m


@pytest.fixture
def env(tmp_path, monkeypatch):
    baked = tmp_path / "baked"
    _write_set(baked, BAKED_ID, _contents("baked"))
    monkeypatch.setenv("DATA_DIR", str(baked))
    monkeypatch.setattr(runtime_paths, "_active_root", None)
    store = CountingStore(tmp_path / "bucket")
    cache = tmp_path / "cache"
    yield baked, store, cache
    runtime_paths.set_active_root(None)
    burst_data.bursts_for.cache_clear()


def _refresher(baked, store, cache, **kw):
    return data_refresh.Refresher(store, baked, cache, **kw)


def test_older_or_equal_set_id_is_ignored(env):
    baked, store, cache = env
    for set_id in ("20261129T100000Z", BAKED_ID):
        _publish(store, set_id, _contents(set_id))
        assert not _refresher(baked, store, cache).check()
    assert store.downloads == []
    assert runtime_paths.data_root() == baked


def test_unknown_path_rejects_the_manifest(env):
    baked, store, cache = env
    files = {**_contents("new"), "../../etc/evil": b"x"}
    _publish(store, NEW_ID, files)
    with pytest.raises(data_refresh.ManifestError, match="unknown path"):
        _refresher(baked, store, cache).check()
    assert store.downloads == []
    assert runtime_paths.data_root() == baked


def test_bad_set_id_rejects_the_manifest(env):
    baked, store, cache = env
    _publish(store, "../99999999T999999Z", _contents("new"))
    with pytest.raises(data_refresh.ManifestError, match="set id"):
        _refresher(baked, store, cache).check()


def test_oversized_file_rejects_the_manifest(env):
    baked, store, cache = env
    m = _manifest(NEW_ID, _contents("new"))
    m["files"][0]["size"] = data_refresh.MAX_FILE_BYTES + 1
    _publish(store, NEW_ID, _contents("new"), manifest=m)
    with pytest.raises(data_refresh.ManifestError, match="size"):
        _refresher(baked, store, cache).check()
    assert store.downloads == []


def test_missing_required_file_rejects_the_manifest(env):
    baked, store, cache = env
    files = _contents("new")
    del files["goalies.db"]
    _publish(store, NEW_ID, files)
    with pytest.raises(data_refresh.ManifestError, match="goalies.db"):
        _refresher(baked, store, cache).check()


def test_checksum_mismatch_discards_the_download(env):
    baked, store, cache = env
    m = _manifest(NEW_ID, _contents("new"))
    _publish(store, NEW_ID, {**_contents("new"), "2026/league.db": b"league tampered"}, manifest=m)
    with pytest.raises(data_refresh.ManifestError, match="2026/league.db"):
        _refresher(baked, store, cache).check()
    assert list(cache.iterdir()) == []
    assert runtime_paths.data_root() == baked


def test_unchanged_files_are_copied_not_downloaded(env):
    baked, store, cache = env
    _publish(store, NEW_ID, _contents("new"))
    assert _refresher(baked, store, cache).check()
    assert sorted(store.downloads) == [f"sets/{NEW_ID}/2026/league.db",
                                       f"sets/{NEW_ID}/2026/player_bursts.csv"]
    assert (cache / NEW_ID / "goalies.db").read_bytes() == b"goalies.db same"


def test_swap_changes_data_root_and_clears_the_burst_cache(env):
    baked, store, cache = env
    assert burst_data.bursts_for("2026").loc[1, "speed_max_mph"] == 20.0
    _publish(store, NEW_ID, _contents("new"))
    assert _refresher(baked, store, cache).check()
    assert runtime_paths.data_root() == cache / NEW_ID
    assert runtime_paths.league_db("2026").read_bytes() == b"league new"
    assert burst_data.bursts_for("2026").loc[1, "speed_max_mph"] == 30.0


def test_second_worker_uses_the_finished_folder(env):
    baked, store, cache = env
    _publish(store, NEW_ID, _contents("new"))
    assert _refresher(baked, store, cache).check()
    store.downloads.clear()
    second = _refresher(baked, store, cache)
    assert second.check()
    assert store.downloads == []
    assert second.active_id == NEW_ID


def test_old_sets_are_pruned_but_the_previous_one_stays(env):
    baked, store, cache = env
    r = _refresher(baked, store, cache)
    ids = ["20261201T100000Z", "20261202T100000Z", "20261203T100000Z"]
    for set_id in ids:
        _publish(store, set_id, _contents(set_id))
        assert r.check()
    assert sorted(p.name for p in cache.iterdir()) == ids[1:]


def test_data_root_falls_back_to_the_baked_copy_when_the_set_is_gone(env, tmp_path):
    baked, store, cache = env
    runtime_paths.set_active_root(tmp_path / "gone")
    assert runtime_paths.data_root() == baked


def test_a_failed_check_keeps_the_active_set_and_waits_ten_minutes(env):
    baked, store, cache = env

    class Broken(FolderStore):
        def get_bytes(self, key):
            raise OSError("storage unreachable")

    now = [1000.0]
    r = data_refresh.Refresher(Broken(cache), baked, cache, clock=lambda: now[0],
                               spawn=lambda fn: fn())
    r.maybe_check()
    assert r.active_id == BAKED_ID and runtime_paths.data_root() == baked
    calls = []
    r.check = lambda: calls.append(1)
    now[0] += 599
    r.maybe_check()
    assert calls == []
    now[0] += 2
    r.maybe_check()
    assert calls == [1]


def test_off_without_bucket_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("BUCKET_NAME", raising=False)
    assert data_refresh.configure_from_env() is None
    monkeypatch.setenv("BUCKET_NAME", "b")
    monkeypatch.delenv("DATA_DIR")
    assert data_refresh.configure_from_env() is None
