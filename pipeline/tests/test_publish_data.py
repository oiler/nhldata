import json

import pytest

from browser.data_manifest import MANIFEST_NAME, sha256_file
from browser.data_store import FolderStore
from browser.tests.test_sync_runtime_data import REQ, _src
from pipeline import publish_data as pd_


class RecordingStore(FolderStore):
    """A folder store that logs every write, in order."""

    def __init__(self, root):
        super().__init__(root)
        self.writes = []

    def upload(self, path, key):
        self.writes.append(key)
        super().upload(path, key)

    def put_bytes(self, key, data):
        self.writes.append(key)
        super().put_bytes(key, data)


def _staged(tmp_path, set_id="20261201T100000Z", **kw):
    dst = tmp_path / "stage"
    manifest = pd_.stage(_src(tmp_path, **kw), dst, set_id=set_id)
    return dst, manifest


def _published(store, set_id, games):
    store.put_bytes(f"sets/{set_id}/goalies.db", b"x")
    store.put_bytes(MANIFEST_NAME, json.dumps(
        {"set_id": set_id, "files": [], "seasons": {REQ: {"games_through": "x", "games": games}}}
    ).encode())


def test_stage_refuses_when_a_required_check_fails(tmp_path):
    with pytest.raises(pd_.PublishError, match="required season"):
        _staged(tmp_path, birth_req=False)


def test_failed_stage_uploads_nothing(tmp_path, monkeypatch):
    store = RecordingStore(tmp_path / "bucket")
    monkeypatch.setattr(pd_, "_store_from_env", lambda: store)
    monkeypatch.setenv("NHL_DATA_DIR", str(_src(tmp_path, birth_req=False)))
    assert pd_.main([]) == 1
    assert store.writes == []


def test_stage_uses_the_given_set_id(tmp_path):
    dst, m = _staged(tmp_path)
    assert m["set_id"] == "20261201T100000Z"
    assert json.loads((dst / MANIFEST_NAME).read_text()) == m


def test_publish_refuses_when_the_game_count_drops(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _published(store, "20261130T100000Z", games=5)
    store.writes.clear()
    dst, m = _staged(tmp_path)  # 3 games
    with pytest.raises(pd_.PublishError, match="fewer games"):
        pd_.publish(store, dst, m)
    assert store.writes == []


def test_publish_refuses_a_set_id_that_is_not_newer(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _published(store, "20261201T100000Z", games=1)
    store.writes.clear()
    dst, m = _staged(tmp_path)
    with pytest.raises(pd_.PublishError, match="not newer"):
        pd_.publish(store, dst, m)
    assert store.writes == []


def test_publish_uploads_every_file_then_the_manifest_last(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    _published(store, "20261130T100000Z", games=3)  # same count is fine
    store.writes.clear()
    dst, m = _staged(tmp_path)
    pd_.publish(store, dst, m)
    expected = [f"sets/{m['set_id']}/{f['path']}" for f in m["files"]]
    assert store.writes == expected + [MANIFEST_NAME]
    assert json.loads(store.get_bytes(MANIFEST_NAME)) == m
    for f in m["files"]:
        assert sha256_file(store.root / f"sets/{m['set_id']}/{f['path']}") == f["sha256"]


def test_publish_stops_before_the_manifest_when_an_upload_is_short(tmp_path):
    class ShortStore(RecordingStore):
        def size(self, key):
            return 0

    store = ShortStore(tmp_path / "bucket")
    dst, m = _staged(tmp_path)
    with pytest.raises(pd_.PublishError, match="size"):
        pd_.publish(store, dst, m)
    assert MANIFEST_NAME not in store.writes


def test_publish_prunes_to_the_newest_three_sets(tmp_path):
    store = RecordingStore(tmp_path / "bucket")
    old = ["20261126T100000Z", "20261127T100000Z", "20261128T100000Z", "20261129T100000Z"]
    for s in old:
        _published(store, s, games=1)
    dst, m = _staged(tmp_path)
    pd_.publish(store, dst, m)
    sets = sorted({k.split("/")[1] for k in store.list_keys("sets/")})
    assert sets == ["20261128T100000Z", "20261129T100000Z", m["set_id"]]


def test_main_without_bucket_settings_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("BUCKET_NAME", raising=False)
    assert pd_.main([]) == 1


def test_service_publishes_after_a_successful_run():
    """ExecStartPost runs only when ExecStart exits 0; a failed publish fails the service."""
    from pipeline.paths import repo_root

    unit = (repo_root() / "pipeline/orchestrator/systemd/nhl-pipeline.service").read_text()
    lines = [l for l in unit.splitlines() if l.startswith("ExecStartPost=")]
    # The site's data first, then the play files (v3.6.0): systemd runs them in
    # order and stops at the first failure.
    assert lines == [
        "ExecStartPost=%h/.local/bin/uv run --no-sync python pipeline/publish_data.py",
        "ExecStartPost=%h/.local/bin/uv run --no-sync python pipeline/publish_data.py --plays",
    ]


def test_boto3_is_a_pipeline_dependency():
    import tomllib
    from pipeline.paths import repo_root

    deps = tomllib.loads((repo_root() / "pyproject.toml").read_text())["project"]["dependencies"]
    assert any(d.startswith("boto3") for d in deps)


def test_fastparquet_is_a_pipeline_dependency_pinned_for_mininet():
    """D174: the play publish needs it, and it's the writer that runs on mininet's CPU."""
    import tomllib
    from pipeline.paths import repo_root

    deps = tomllib.loads((repo_root() / "pyproject.toml").read_text())["project"]["dependencies"]
    assert "fastparquet==2026.11.0" in deps
