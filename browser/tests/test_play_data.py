import sqlite3

import pytest

from browser import db, play_data


def _league(tmp_path, rows):
    path = tmp_path / "league.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE games (gameId INTEGER, gameDate TEXT, awayTeam_abbrev TEXT, "
                "homeTeam_abbrev TEXT, awayTeam_score INTEGER, homeTeam_score INTEGER)")
    con.executemany("INSERT INTO games VALUES (?, ?, ?, ?, ?, ?)", rows)
    con.commit()
    con.close()
    return path


def test_game_options_list_scored_games_newest_first(tmp_path, monkeypatch):
    path = _league(tmp_path, [
        (2026020001, "2026-10-07", "FLA", "CAR", 1, 0),
        (2026020427, "2026-12-12", "EDM", "SEA", 3, 2),
        (2026020500, "2026-12-30", "BOS", "MTL", None, None),
    ])
    monkeypatch.setattr(db, "league_db", lambda season: path)
    assert play_data.game_options("2026") == [
        {"label": "2026-12-12 · EDM at SEA, 3–2", "value": 2026020427},
        {"label": "2026-10-07 · FLA at CAR, 1–0", "value": 2026020001},
    ]


def test_game_options_are_empty_without_a_league_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "league_db", lambda season: tmp_path / "absent.db")
    assert play_data.game_options("2026") == []


@pytest.mark.parametrize("value, expected", [
    ("2026020427", 2026020427),
    ("2026020001", None),        # not in the options
    ("x", None),
    ("2026020427; drop", None),
    (None, None),
])
def test_selected_game_accepts_only_a_listed_game(value, expected):
    options = [{"label": "a", "value": 2026020427}]
    assert play_data.selected_game(value, options) == expected


def test_play_data_url_defaults_to_the_public_bucket(monkeypatch):
    monkeypatch.delenv("PLAY_DATA_URL", raising=False)
    assert play_data.play_data_url() == "https://nhl-play-data.t3.tigrisblob.io"


@pytest.mark.parametrize("value, expected", [
    ("https://example.org/", "https://example.org"),
    ("http://localhost:9000", "http://localhost:9000"),
])
def test_play_data_url_takes_an_override(monkeypatch, value, expected):
    monkeypatch.setenv("PLAY_DATA_URL", value)
    assert play_data.play_data_url() == expected


@pytest.mark.parametrize("value", [
    "http://example.org", "javascript:alert(1)", "https://a.org/x'y", "ftp://a.org"])
def test_play_data_url_refuses_anything_but_https_or_localhost(monkeypatch, value):
    monkeypatch.setenv("PLAY_DATA_URL", value)
    with pytest.raises(ValueError):
        play_data.play_data_url()


def test_the_csp_lets_the_browser_fetch_the_play_bucket():
    from browser.security import _CSP

    assert play_data.play_data_url() in _CSP["connect-src"]
    assert "'self'" in _CSP["connect-src"]


def test_the_vendored_reader_is_the_one_plays_js_imports_and_isnt_on_every_page():
    import re
    from pathlib import Path

    from browser.app import app

    assets = Path(__file__).resolve().parents[1] / "assets"
    reader = re.search(r'var READER = "/assets/(vendor/[^"]+)"', (assets / "plays.js").read_text())
    assert reader and (assets / reader.group(1)).is_file()
    assert re.search(app.config.assets_ignore, Path(reader.group(1)).name)
