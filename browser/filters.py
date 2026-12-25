# browser/filters.py
"""Shared filter bar components for browser pages."""

import functools
import inspect
from datetime import date

import pandas as pd
from dash import html, dcc, callback, Input, Output, ctx
from browser.db import league_query
from browser.runtime_paths import season_ready
from browser.seasons import DEFAULT_SEASON, normalize_season, season_label


def season_date_range(season: str = DEFAULT_SEASON) -> tuple[str, str]:
    """Return (min_date, max_date) from the games table.

    Falls back to Sept 1 of the start year through June 30 of the next when the
    season has no scored games yet. Sept 1 covers a late-September opener.
    """
    season = normalize_season(season)
    df = league_query(
        "SELECT MIN(gameDate) AS min_d, MAX(gameDate) AS max_d FROM games WHERE awayTeam_score IS NOT NULL",
        season=season,
    )
    if df.empty or pd.isna(df.iloc[0]["min_d"]):
        yr = int(season)
        return (f"{yr}-09-01", f"{yr + 1}-06-30")
    return (df.iloc[0]["min_d"], df.iloc[0]["max_d"])


def data_through(season: str) -> str:
    """'Games through Nov 22, 2026' for the season's latest scored game, or ''.

    It follows whichever data set the app reads, baked or downloaded, so it tells
    readers how current the site is.
    """
    df = league_query(
        "SELECT MAX(gameDate) AS max_d FROM games WHERE awayTeam_score IS NOT NULL",
        season=normalize_season(season),
    )
    if df.empty or pd.isna(df.iloc[0]["max_d"]):
        return ""
    d = date.fromisoformat(df.iloc[0]["max_d"])
    return f"Games through {d:%b} {d.day}, {d.year}"


def season_not_ready(season: str):
    """The not-available message when `season` has no data to show, else None."""
    if season_ready(season):
        return None
    return html.P(f"{season_label(season)} data isn't available yet.")


_HA_BUTTON = {
    "padding": "6px 16px", "border": "1px solid #dee2e6",
    "backgroundColor": "#fff", "cursor": "pointer",
    "fontSize": "0.85rem",
}
_HA_ACTIVE = {"backgroundColor": "#00205B", "color": "#fff", "borderColor": "#00205B"}


def home_away_styles(page_id: str, active_id: str) -> dict:
    """Inline styles for the All/Home/Away buttons, keyed by button id, with `active_id` selected."""
    styles = {
        f"{page_id}-ha-all": {**_HA_BUTTON, "borderRadius": "4px 0 0 4px"},
        f"{page_id}-ha-home": {**_HA_BUTTON, "borderLeft": "none"},
        f"{page_id}-ha-away": {**_HA_BUTTON, "borderLeft": "none", "borderRadius": "0 4px 4px 0"},
    }
    if active_id in styles:
        styles[active_id] = {**styles[active_id], **_HA_ACTIVE}
    return styles


def make_filter_bar(page_id: str, include_home_away: bool = True) -> html.Div:
    """Build a filter bar with date pickers and optional home/away toggle.

    Component IDs are namespaced by page_id to avoid collisions:
      - f"{page_id}-date-start"
      - f"{page_id}-date-end"
      - f"{page_id}-home-away"  (only if include_home_away=True)
    """
    min_date, max_date = season_date_range()

    date_start = dcc.DatePickerSingle(
        id=f"{page_id}-date-start",
        date=min_date,
        min_date_allowed=min_date,
        max_date_allowed=max_date,
        display_format="MMM D, YYYY",
        style={"marginRight": "1rem"},
    )
    date_end = dcc.DatePickerSingle(
        id=f"{page_id}-date-end",
        date=max_date,
        min_date_allowed=min_date,
        max_date_allowed=max_date,
        display_format="MMM D, YYYY",
        style={"marginRight": "1rem"},
    )

    label_style = {"marginRight": "0.5rem", "fontWeight": "bold", "fontSize": "0.9rem"}
    # Each label and its picker wrap as one unit, so a narrow screen never leaves "To" behind.
    pair_style = {"display": "inline-flex", "alignItems": "center"}
    children = [
        html.Div([html.Label("From", style=label_style), date_start], style=pair_style),
        html.Div([html.Label("To", style=label_style), date_end], style=pair_style),
    ]

    if include_home_away:
        styles = home_away_styles(page_id, f"{page_id}-ha-all")
        children.append(
            html.Div([
                html.Button("All", id=f"{page_id}-ha-all", n_clicks=0, style=styles[f"{page_id}-ha-all"]),
                html.Button("Home", id=f"{page_id}-ha-home", n_clicks=0, style=styles[f"{page_id}-ha-home"]),
                html.Button("Away", id=f"{page_id}-ha-away", n_clicks=0, style=styles[f"{page_id}-ha-away"]),
                dcc.Store(id=f"{page_id}-home-away", data="all"),
            ], style={"display": "inline-flex", "marginLeft": "1rem"})
        )

    return html.Div(
        children,
        style={
            "display": "flex", "alignItems": "center", "padding": "0.75rem 0",
            "marginBottom": "1rem", "flexWrap": "wrap", "gap": "0.5rem",
        },
    )


def register_season_callback(page_id: str):
    """Register a callback that resets date pickers when the season changes."""

    @callback(
        Output(f"{page_id}-date-start", "date"),
        Output(f"{page_id}-date-start", "min_date_allowed"),
        Output(f"{page_id}-date-start", "max_date_allowed"),
        Output(f"{page_id}-date-end", "date"),
        Output(f"{page_id}-date-end", "min_date_allowed"),
        Output(f"{page_id}-date-end", "max_date_allowed"),
        Input("store-season", "data"),
    )
    def update_dates(season):
        min_d, max_d = season_date_range(season)
        return min_d, min_d, max_d, max_d, min_d, max_d


def register_home_away_callback(page_id: str):
    """Register a callback that syncs the H/A toggle buttons with the store."""

    @callback(
        Output(f"{page_id}-home-away", "data"),
        Output(f"{page_id}-ha-all", "style"),
        Output(f"{page_id}-ha-home", "style"),
        Output(f"{page_id}-ha-away", "style"),
        Input(f"{page_id}-ha-all", "n_clicks"),
        Input(f"{page_id}-ha-home", "n_clicks"),
        Input(f"{page_id}-ha-away", "n_clicks"),
    )
    def toggle_home_away(n_all, n_home, n_away):
        triggered = ctx.triggered_id or f"{page_id}-ha-all"
        styles = home_away_styles(page_id, triggered)
        value_map = {
            f"{page_id}-ha-all": "all",
            f"{page_id}-ha-home": "home",
            f"{page_id}-ha-away": "away",
        }
        value = value_map.get(triggered, "all")
        return value, styles[f"{page_id}-ha-all"], styles[f"{page_id}-ha-home"], styles[f"{page_id}-ha-away"]


def compute_deployment_metrics(comp_df: pd.DataFrame, ppi_df: pd.DataFrame) -> pd.DataFrame:
    """Return per-player deployment metrics using stored wPPI/wPPI+ from the database.

    wPPI and wPPI+ are the full-season values stored in player_metrics — the filtered
    window determines which players are shown (GP >= 5 in window) and their avg_toi_share,
    but does not shift the wPPI+ baseline. This mirrors how wRC+ uses year-to-date league
    constants as a stable denominator rather than recomputing per filtered view.

    Args:
        comp_df: Filtered competition rows with columns:
                 playerId, team, gameId, toi_seconds, position
                 (deployment_score column optional — if absent, deployment_rate = NaN)
        ppi_df:  Player metrics with columns: playerId, ppi, ppi_plus, wppi, wppi_plus
                 (full-season, not filtered)

    Returns:
        DataFrame indexed by playerId with columns:
        ppi, ppi_plus, wppi, wppi_plus, avg_toi_share, deployment_rate, fwd_deployment_rate
    """
    if comp_df.empty or ppi_df.empty:
        return pd.DataFrame()

    ppi = ppi_df.set_index("playerId")[["ppi", "ppi_plus", "wppi", "wppi_plus"]]

    # Games played per player in filtered window
    gp = comp_df.groupby("playerId")["gameId"].nunique().rename("games_played")
    eligible = ppi.join(gp, how="inner")
    eligible = eligible[eligible["games_played"] >= 5].copy()
    if eligible.empty:
        return pd.DataFrame()

    # avg_toi_share: computed from filtered window.
    # Denominator uses full comp (all skaters), matching real per-game deployment totals.
    game_team_toi = comp_df.groupby(["team", "gameId"])["toi_seconds"].transform("sum")
    cs = comp_df.copy()
    cs["toi_share"] = 5.0 * cs["toi_seconds"] / game_team_toi.where(game_team_toi > 0)
    avg_toi_share = (
        cs[cs["playerId"].isin(eligible.index)]
        .groupby("playerId")["toi_share"]
        .mean()
        .rename("avg_toi_share")
    )
    eligible = eligible.join(avg_toi_share)
    eligible = eligible[eligible["avg_toi_share"].notna()]
    if eligible.empty:
        return pd.DataFrame()

    # Deployment rate — D only, requires deployment_score column in comp_df
    if "deployment_score" in comp_df.columns:
        d_comp = comp_df[comp_df["position"] == "D"].copy()
        if not d_comp.empty:
            d_comp["deployment_score"] = pd.to_numeric(d_comp["deployment_score"], errors="coerce")
            d_agg = d_comp.groupby("playerId").agg(
                total_score=("deployment_score", "sum"),
                d_gp=("gameId", "nunique"),
            )
            d_agg["avg_score"] = d_agg["total_score"] / d_agg["d_gp"]
            league_avg = d_agg["avg_score"].mean()
            if league_avg and league_avg > 0:
                d_agg["deployment_rate"] = d_agg["avg_score"] / league_avg * 100
            else:
                d_agg["deployment_rate"] = None
            eligible = eligible.join(d_agg[["deployment_rate"]])
        else:
            eligible["deployment_rate"] = None
    else:
        eligible["deployment_rate"] = None

    # Forward deployment rate — F only, requires deployment_score column in comp_df
    if "deployment_score" in comp_df.columns:
        f_comp = comp_df[comp_df["position"] == "F"].copy()
        if not f_comp.empty:
            f_comp["deployment_score"] = pd.to_numeric(f_comp["deployment_score"], errors="coerce")
            f_agg = f_comp.groupby("playerId").agg(
                total_score=("deployment_score", "sum"),
                f_gp=("gameId", "nunique"),
            )
            f_agg["avg_score"] = f_agg["total_score"] / f_agg["f_gp"]
            fwd_league_avg = f_agg["avg_score"].mean()
            if fwd_league_avg and fwd_league_avg > 0:
                f_agg["fwd_deployment_rate"] = f_agg["avg_score"] / fwd_league_avg * 100
            else:
                f_agg["fwd_deployment_rate"] = None
            eligible = eligible.join(f_agg[["fwd_deployment_rate"]])
        else:
            eligible["fwd_deployment_rate"] = None
    else:
        eligible["fwd_deployment_rate"] = None

    return eligible[["ppi", "ppi_plus", "wppi", "wppi_plus", "avg_toi_share", "deployment_rate", "fwd_deployment_rate"]]


def _short_date(value) -> str:
    d = date.fromisoformat(str(value)[:10])
    return f"{d:%b} {d.day}, {d.year}"


def season_caption_text(season, date_start=None, date_end=None) -> str:
    """'2024-25 · Oct 4, 2024 to Apr 17, 2025': the season and the date range a
    page's results cover (v3.10.3). Just the season when a date is missing."""
    label = season_label(normalize_season(season))
    if not date_start or not date_end:
        return label
    return f"{label} \u00b7 {_short_date(date_start)} to {_short_date(date_end)}"


def season_results(page_id: str) -> dcc.Loading:
    """A page's results area inside a dcc.Loading, so a season switch hides the
    old season's tables until the new ones arrive (v3.10.3)."""
    return dcc.Loading(
        html.Div(id=f"{page_id}-content", **{"aria-live": "polite"}),
        delay_show=250,
        color="#00205B",
        parent_className="season-results",
    )


def with_season_caption(update):
    """Put the season caption first in a results callback's output (v3.10.3).

    The caption is rendered by the same callback as the tables, from the same
    `season`, `date_start`, and `date_end`, so it can't name another season than
    the data under it. A separate caption callback finished first and named the
    new season above the old tables for a moment.
    """
    signature = inspect.signature(update)

    @functools.wraps(update)
    def wrapped(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        children = update(*args, **kwargs)
        caption = season_caption_text(bound.arguments.get("season"), bound.arguments.get("date_start"),
                                      bound.arguments.get("date_end"))
        return [html.P(caption, className="season-caption"), children]

    return wrapped
