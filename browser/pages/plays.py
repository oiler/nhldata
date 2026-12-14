# browser/pages/plays.py
"""Every event in a game, with who was on the ice (v3.6.0).

The app lists the season's games; the visitor's browser reads the play files
from the public bucket (browser/assets/plays.js) and fills the table.
"""
import dash
from dash import ClientsideFunction, Input, Output, State, callback, clientside_callback, dash_table, dcc, html

from browser.filters import season_not_ready
from browser.play_data import game_options, play_data_url, selected_game
from browser.seasons import normalize_season
from browser.table_style import table_styles

dash.register_page(__name__, path="/plays", name="Plays")

COLUMNS = [
    {"name": "Per", "id": "period", "type": "text"},
    {"name": "Time", "id": "clock", "type": "text"},
    {"name": "Skaters (away v home)", "id": "skaters", "type": "text"},
    {"name": "Event", "id": "event", "type": "text"},
    {"name": "Team", "id": "team", "type": "text"},
    {"name": "Players", "id": "players", "type": "text"},
    {"name": "Score (away–home)", "id": "score", "type": "text"},
    {"name": "Away on ice", "id": "away_on_ice", "type": "text"},
    {"name": "Home on ice", "id": "home_on_ice", "type": "text"},
]

STRENGTHS = [
    {"label": "All strengths", "value": "all"},
    {"label": "5v5 (1551)", "value": "5v5"},
    {"label": "Not 5v5", "value": "other"},
]

EVENTS = [
    {"label": "All events", "value": "all"},
    {"label": "Goals", "value": "goal"},
    {"label": "Shot attempts", "value": "shots"},
    {"label": "Penalties", "value": "penalty"},
    {"label": "Hits", "value": "hit"},
    {"label": "Faceoffs", "value": "faceoff"},
]


def layout(game=None, **_query):
    url = play_data_url()
    return html.Div([
        html.H2("Plays"),
        html.P(
            "Every event in a game, in order, with the skaters and goalie each team "
            "had on the ice at that second."
        ),
        # The query string's game, checked against the season's games below.
        dcc.Store(id="plays-query-game", data=game),
        dcc.Store(id="plays-source", data=url),
        html.Div([
            dcc.Dropdown(id="plays-game", placeholder="Pick a game", clearable=False,
                         style={"minWidth": "280px", "flex": "1 1 280px"}),
            dcc.Dropdown(id="plays-strength", options=STRENGTHS, value="all",
                         clearable=False, searchable=False, style={"minWidth": "160px"}),
            dcc.Dropdown(id="plays-event", options=EVENTS, value="all",
                         clearable=False, searchable=False, style={"minWidth": "160px"}),
        ], className="filter-bar", style={"flexWrap": "wrap", "gap": "0.75rem"}),
        html.P(id="plays-status", **{"aria-live": "polite"}),
        dash_table.DataTable(
            id="plays-table",
            columns=COLUMNS,
            data=[],
            page_size=100,
            style_data={"whiteSpace": "normal", "height": "auto"},
            **table_styles(),
        ),
        html.P([
            "Source: the NHL's public game data. This site isn't affiliated with the NHL. "
            "The files behind this page are public: ",
            html.A("what they hold and how to use them", href=f"{url}/README.md"),
            ".",
        ]),
    ])


@callback(
    Output("plays-game", "options"),
    Output("plays-game", "value"),
    Output("plays-status", "children", allow_duplicate=True),
    Input("store-season", "data"),
    State("plays-query-game", "data"),
    prevent_initial_call="initial_duplicate",
)
def list_games(season, query_game):
    season = normalize_season(season)
    not_ready = season_not_ready(season)
    if not_ready:
        return [], None, not_ready
    options = game_options(season)
    return options, selected_game(query_game, options), "Pick a game to see its plays."


clientside_callback(
    ClientsideFunction(namespace="plays", function_name="render"),
    Output("plays-table", "data"),
    Output("plays-status", "children"),
    Input("plays-game", "value"),
    Input("plays-strength", "value"),
    Input("plays-event", "value"),
    State("plays-source", "data"),
)
