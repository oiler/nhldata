import json
import subprocess
import sys

import pytest

from browser.data_manifest import MANIFEST_NAME, sha256_file
from browser.data_store import FolderStore
from pipeline import publish_data as pd_
from pipeline.paths import repo_root
from pipeline.tests.test_play_files import _season

NAMES = ("plays.parquet", "timelines.parquet", "rosters.parquet")


class RecordingStore(FolderStore):
    """A folder store that logs every write, in order, with its cache setting."""

    def __init__(self, root):
        super().__init__(root)
        self.writes = []

    def upload(self, path, key, **kw):
        self.writes.append(("upload", key, kw.get("cache_control")))
        super().upload(path, key, **kw)

    def put_bytes(self, key, data, **kw):
        self.writes.append(("put", key, kw.get("cache_control")))
        super().put_bytes(key, data, **kw)

    def copy(self, src, dst):
        self.writes.append(("copy", dst, None))
        super().copy(src, dst)


def fake_build(games: dict):
    """A stand-in for play_files.build: small files, a chosen game count per season."""
    def build(season_path, out_dir):
        out_dir.mkdir(parents=True)
        n = games[season_path.name]
        for name in NAMES:
            (out_dir / name).write_bytes(f"{season_path.name} {name} {n}".encode())
        return {name: {"rows": n * 10, "games": n} for name in NAMES}
    return build


def _publish(store, tmp_path, seasons, games, set_id="20261215T100000Z"):
    return pd_.publish_plays(store, seasons, tmp_path / "data", set_id=set_id,
                             build=fake_build(games))


def _keys(store, kind):
    return [k for w, k, _ in store.writes if w == kind]


def test_first_publish_uploads_every_season_then_the_manifest_last(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    m = _publish(store, tmp_path, ["2025", "2026"], {"2025": 1312, "2026": 400})
    uploads = _keys(store, "upload")
    assert sorted(uploads) == sorted(
        f"sets/20261215T100000Z/{s}/{n}" for s in ("2025", "2026") for n in NAMES)
    assert store.writes[-1][1] == MANIFEST_NAME
    assert m["seasons"] == {"2025": {"games": 1312}, "2026": {"games": 400}}
    assert json.loads(store.get_bytes(MANIFEST_NAME)) == m


def test_manifest_lists_each_file_with_size_checksum_rows_and_games(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    m = _publish(store, tmp_path, ["2026"], {"2026": 400})
    f = next(f for f in m["files"] if f["path"] == "2026/plays.parquet")
    obj = store.root / "sets/20261215T100000Z/2026/plays.parquet"
    assert f == {"path": "2026/plays.parquet", "size": obj.stat().st_size,
                 "sha256": sha256_file(obj), "rows": 4000, "games": 400}


def test_a_daily_publish_rebuilds_one_season_and_copies_the_rest(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _publish(store, tmp_path, ["2025", "2026"], {"2025": 1312, "2026": 400},
             set_id="20261214T100000Z")
    store.writes.clear()
    m = _publish(store, tmp_path, ["2026"], {"2026": 404})
    assert {k.split("/")[2] for k in _keys(store, "upload")} == {"2026"}
    assert {k.split("/")[2] for k in _keys(store, "copy")} == {"2025"}
    assert m["seasons"] == {"2025": {"games": 1312}, "2026": {"games": 404}}
    assert (store.root / "sets/20261215T100000Z/2025/plays.parquet").read_bytes() == b"2025 plays.parquet 1312"


def test_a_season_with_fewer_games_is_refused_before_any_write(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _publish(store, tmp_path, ["2026"], {"2026": 400}, set_id="20261214T100000Z")
    store.writes.clear()
    with pytest.raises(pd_.PublishError, match="fewer games"):
        _publish(store, tmp_path, ["2026"], {"2026": 399})
    assert store.writes == []


def test_a_set_id_that_is_not_newer_is_refused(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _publish(store, tmp_path, ["2026"], {"2026": 400})
    store.writes.clear()
    with pytest.raises(pd_.PublishError, match="not newer"):
        _publish(store, tmp_path, ["2026"], {"2026": 400})
    assert store.writes == []


def test_a_refused_build_publishes_nothing(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _season(tmp_path / "data", timelines=[2026020001])  # game 2 has no timeline
    with pytest.raises(pd_.PublishError, match="2026020002"):
        pd_.publish_plays(store, ["2026"], tmp_path / "data", set_id="20261215T100000Z")
    assert store.writes == []


def test_the_real_build_publishes(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _season(tmp_path / "data")
    m = pd_.publish_plays(store, ["2026"], tmp_path / "data", set_id="20261215T100000Z")
    assert m["seasons"] == {"2026": {"games": 2}}


def test_set_files_are_immutable_and_the_manifest_and_readme_are_short_lived(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _publish(store, tmp_path, ["2026"], {"2026": 400})
    cache = {k: c for _, k, c in store.writes}
    assert cache["sets/20261215T100000Z/2026/plays.parquet"] == pd_.IMMUTABLE
    assert cache[MANIFEST_NAME] == pd_.SHORT_LIVED
    assert cache["README.md"] == pd_.SHORT_LIVED


def test_the_bucket_readme_is_the_repository_copy(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _publish(store, tmp_path, ["2026"], {"2026": 400})
    assert store.get_bytes("README.md") == pd_.PLAY_README.read_bytes()


def test_a_short_copy_stops_before_the_manifest(tmp_path):
    class ShortCopy(RecordingStore):
        def copy(self, src, dst):
            super().copy(src, dst)
            (self.root / dst).write_bytes(b"x")

    store = ShortCopy(tmp_path / "bucket")
    _publish(store, tmp_path, ["2025", "2026"], {"2025": 1312, "2026": 400},
             set_id="20261214T100000Z")
    store.writes.clear()
    with pytest.raises(pd_.PublishError, match="size"):
        _publish(store, tmp_path, ["2026"], {"2026": 400})
    assert MANIFEST_NAME not in _keys(store, "put")


def test_plays_publish_prunes_to_the_newest_three_sets(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    ids = [f"2026121{d}T100000Z" for d in range(1, 6)]
    for i in ids:
        _publish(store, tmp_path, ["2026"], {"2026": 400}, set_id=i)
    assert sorted({k.split("/")[1] for k in store.list_keys("sets/")}) == ids[-3:]


def test_main_plays_needs_the_play_bucket(monkeypatch):
    monkeypatch.delenv("PLAY_BUCKET_NAME", raising=False)
    assert pd_.main(["--plays"]) == 1


def test_main_plays_rebuilds_the_default_season(tmp_path, monkeypatch):
    store = RecordingStore(tmp_path / "bucket")
    seen = {}

    def fake(s, seasons, root, **kw):
        seen["seasons"] = seasons
        return {"set_id": "x", "files": [], "seasons": {}}

    monkeypatch.setattr(pd_, "_play_store_from_env", lambda: store)
    monkeypatch.setattr(pd_, "publish_plays", fake)
    assert pd_.main(["--plays"]) == 0
    assert seen["seasons"] == [pd_.DEFAULT_SEASON]
    assert pd_.main(["--plays", "--seasons", "2023", "2024"]) == 0
    assert seen["seasons"] == ["2023", "2024"]


def test_the_site_publish_loads_without_fastparquet():
    """mininet's environment has no fastparquet until step 6 (D174); the 05:00 publish must still run."""
    code = "import sys; sys.modules['fastparquet'] = None; import pipeline.publish_data"
    r = subprocess.run([sys.executable, "-c", code], cwd=repo_root(), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
