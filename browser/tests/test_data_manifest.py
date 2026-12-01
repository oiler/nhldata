import hashlib
import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone

from browser import data_manifest as dm


def _games_db(path, dates, unscored=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE games (gameId INTEGER, gameDate TEXT, awayTeam_score INTEGER)")
    rows = [(i, d, 3) for i, d in enumerate(dates)]
    rows += [(1000 + i, "2099-01-01", None) for i in range(unscored)]
    con.executemany("INSERT INTO games VALUES (?, ?, ?)", rows)
    con.commit()
    con.close()


def _folder(tmp_path):
    root = tmp_path / "set"
    _games_db(root / "2026/league.db", ["2026-11-01", "2026-11-30"], unscored=2)
    _games_db(root / "2024/league.db", ["2025-04-17"])
    (root / "2026/player_bursts.csv").write_text("playerId\n1\n")
    (root / "goalies.db").write_bytes(b"goalies")
    return root


def test_manifest_lists_every_known_file_with_size_and_sha(tmp_path):
    root = _folder(tmp_path)
    m = dm.build_manifest(root, "20261201T104012Z")
    assert m["set_id"] == "20261201T104012Z"
    paths = [f["path"] for f in m["files"]]
    assert paths == ["2024/league.db", "2026/league.db", "2026/player_bursts.csv", "goalies.db"]
    for f in m["files"]:
        data = (root / f["path"]).read_bytes()
        assert f["size"] == len(data)
        assert f["sha256"] == hashlib.sha256(data).hexdigest()


def test_manifest_ignores_unknown_files(tmp_path):
    root = _folder(tmp_path)
    (root / ".gitkeep").write_bytes(b"")
    (root / "notes.txt").write_text("x")
    (root / "2026/extra.db").write_bytes(b"x")
    paths = [f["path"] for f in dm.build_manifest(root, "20261201T104012Z")["files"]]
    assert "notes.txt" not in paths and ".gitkeep" not in paths and "2026/extra.db" not in paths


def test_manifest_seasons_give_latest_scored_game_and_count(tmp_path):
    m = dm.build_manifest(_folder(tmp_path), "20261201T104012Z")
    assert m["seasons"]["2026"] == {"games_through": "2026-11-30", "games": 2}
    assert m["seasons"]["2024"] == {"games_through": "2025-04-17", "games": 1}
    assert "2025" not in m["seasons"]


def test_new_set_id_is_utc_publish_time():
    now = datetime(2026, 12, 1, 10, 40, 12, tzinfo=timezone.utc)
    assert dm.new_set_id(now) == "20261201T104012Z"
    assert dm.SET_ID_RE.fullmatch(dm.new_set_id())


def test_write_manifest_writes_json_into_the_folder(tmp_path):
    root = _folder(tmp_path)
    m = dm.write_manifest(root, "20261201T104012Z")
    assert json.loads((root / dm.MANIFEST_NAME).read_text()) == m
    # The manifest never lists itself.
    assert dm.MANIFEST_NAME not in [f["path"] for f in m["files"]]


def test_cli_writes_manifest_without_the_package_on_the_path(tmp_path):
    """sync-runtime-data.sh runs the module by path with python3 -I."""
    root = _folder(tmp_path)
    r = subprocess.run([sys.executable, "-I", dm.__file__, str(root)],
                       capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    m = json.loads((root / dm.MANIFEST_NAME).read_text())
    assert dm.SET_ID_RE.fullmatch(m["set_id"])
    assert len(m["files"]) == 4
