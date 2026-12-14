"""The public play files (v3.6.0): where they are, and the /plays page's game list.

The browser reads the Parquet files straight from the public bucket
(browser/assets/plays.js); the app only lists games and names the bucket.
"""

import os
import re

from browser.db import league_query

DEFAULT_PLAY_DATA_URL = "https://nhl-play-data.t3.tigrisblob.io"

# https anywhere, or http on this machine for local testing. Nothing that could
# break out of the CSP header or a JavaScript string.
_URL_RE = re.compile(r"(https://[A-Za-z0-9.-]+|http://(localhost|127\.0\.0\.1))(:\d+)?")

_GAMES_SQL = """
SELECT gameId, gameDate, awayTeam_abbrev, homeTeam_abbrev, awayTeam_score, homeTeam_score
FROM games
WHERE awayTeam_score IS NOT NULL
ORDER BY gameDate DESC, gameId DESC
"""


def play_data_url() -> str:
    """The bucket's public address: $PLAY_DATA_URL, or the production bucket."""
    url = os.environ.get("PLAY_DATA_URL", DEFAULT_PLAY_DATA_URL).rstrip("/")
    if not _URL_RE.fullmatch(url):
        raise ValueError(f"PLAY_DATA_URL must be an https origin or http://localhost: {url!r}")
    return url


def game_options(season: str) -> list[dict]:
    df = league_query(_GAMES_SQL, season=season)
    return [
        {"label": f"{r.gameDate} · {r.awayTeam_abbrev} at {r.homeTeam_abbrev}, "
                  f"{int(r.awayTeam_score)}–{int(r.homeTeam_score)}",
         "value": int(r.gameId)}
        for r in df.itertuples()
    ]


def selected_game(value, options: list[dict]) -> int | None:
    """A game id from the query string, only if it's one of the options."""
    if value is None or not str(value).isdigit():
        return None
    game = int(value)
    return game if any(o["value"] == game for o in options) else None
