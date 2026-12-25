# browser/pages/games.py
import dash
from dash import html, dash_table, callback, Input, Output

from browser.db import league_query
from browser.filters import make_filter_bar, register_season_callback, season_not_ready, register_season_caption, season_results
from browser.seasons import normalize_season
from browser.table_style import table_styles

dash.register_page(__name__, path="/games", name="Games")
register_season_callback("games")
register_season_caption("games")

_SQL = """
SELECT gameId, gameDate, awayTeam_abbrev, homeTeam_abbrev,
       awayTeam_score, homeTeam_score, periodDescriptor_number
FROM games
WHERE awayTeam_score IS NOT NULL
  AND gameDate BETWEEN ? AND ?
ORDER BY gameDate DESC
"""


def layout(**_query):
    return html.Div([
        html.H2("Games"),
        make_filter_bar("games", include_home_away=False),
        season_results("games"),
    ])


@callback(
    Output("games-content", "children"),
    Input("games-date-start", "date"),
    Input("games-date-end", "date"),
    Input("store-season", "data"),
)
def update_games(date_start, date_end, season):
    season = normalize_season(season)
    not_ready = season_not_ready(season)
    if not_ready:
        return not_ready
    if not date_start or not date_end:
        return html.P("Select a date range.")

    df = league_query(_SQL, params=(date_start, date_end), season=season)
    if df.empty:
        return html.P("No games found in this range.")

    df["game_link"] = df["gameId"].apply(lambda gid: f"[{gid}](/game/{gid})")
    df["score"] = (
        df["awayTeam_score"].fillna(0).astype(int).astype(str)
        + "\u2013"
        + df["homeTeam_score"].fillna(0).astype(int).astype(str)
    )

    def _result(periods):
        try:
            p = int(periods or 3)
        except (TypeError, ValueError):
            p = 3
        if p == 4:
            return "OT"
        if p >= 5:
            return "SO"
        return "REG"

    df["result"] = df["periodDescriptor_number"].apply(_result)

    columns = [
        {"name": "Game",   "id": "game_link",        "presentation": "markdown"},
        {"name": "Date",   "id": "gameDate",          "type": "text"},
        {"name": "Away",   "id": "awayTeam_abbrev",   "type": "text"},
        {"name": "Home",   "id": "homeTeam_abbrev",   "type": "text"},
        {"name": "Score",  "id": "score",             "type": "text"},
        {"name": "Result", "id": "result",            "type": "text"},
    ]
    display_cols = ["game_link", "gameDate", "awayTeam_abbrev", "homeTeam_abbrev", "score", "result"]

    return html.Div(
        dash_table.DataTable(
            columns=columns,
            data=df[display_cols].to_dict("records"),
            markdown_options={"link_target": "_self"},
            sort_action="native",
            filter_action="native",
            filter_options={"case": "insensitive"},
            page_action="native",
            page_size=50,
            **table_styles(columns),
        ),
        className="table-wrap",
    )
