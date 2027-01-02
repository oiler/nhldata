# browser/pages/game.py
import math

import dash
import pandas as pd
from dash import dcc, html, dash_table
from dash.dash_table import FormatTemplate
from dash.dash_table.Format import Format, Scheme

from browser.db import has_inner_fenwick, has_table, league_query, with_positions
from browser.metrics import position_note
from browser.table_style import table_styles
from browser.utils import seconds_to_mmss

dash.register_page(__name__, path_template="/game/<game_id>", name="Game")


def _league_mean_wppi(season):
    """Season mean wPPI, or None while player_metrics is empty (a season's opening weeks)."""
    df = league_query("SELECT AVG(wppi) AS mean_wppi FROM player_metrics", season=season)
    v = df.iloc[0]["mean_wppi"] if not df.empty else None
    return float(v) if v is not None and pd.notna(v) else None

_META_SQL = """
SELECT gameId, gameDate, awayTeam_abbrev, homeTeam_abbrev,
       awayTeam_score, homeTeam_score
FROM games WHERE gameId = ?
"""

_HEAVINESS_SQL = """
SELECT c.team,
       MAX(c.weighted_forward_heaviness)                                        AS fwd_ppi,
       MAX(c.weighted_defense_heaviness)                                        AS def_ppi,
       MAX(c.weighted_team_heaviness)                                           AS team_ppi,
       SUM(CASE WHEN c.position = 'F' THEN pm.ppi_plus * c.toi_seconds ELSE 0 END)
           / NULLIF(SUM(CASE WHEN c.position = 'F' THEN c.toi_seconds ELSE 0 END), 0) AS fwd_wppi,
       SUM(CASE WHEN c.position = 'D' THEN pm.ppi_plus * c.toi_seconds ELSE 0 END)
           / NULLIF(SUM(CASE WHEN c.position = 'D' THEN c.toi_seconds ELSE 0 END), 0) AS def_wppi,
       SUM(pm.ppi_plus * c.toi_seconds)
           / NULLIF(SUM(c.toi_seconds), 0)                                     AS team_wppi
FROM competition c
LEFT JOIN player_metrics pm ON c.playerId = pm.playerId
WHERE c.gameId = ? AND c.position IN ('F', 'D')
GROUP BY c.team
"""

_PLAYERS_SQL = """
SELECT
    c.playerId,
    COALESCE(p.firstName || ' ' || p.lastName, 'Player ' || c.playerId) AS playerName,
    c.team,
    c.position,
    c.toi_seconds,
    5.0 * c.toi_seconds / NULLIF(tt.team_total, 0)                      AS toi_share,
    c.total_toi_seconds,
    c.toi_seconds * 1.0 / NULLIF(c.total_toi_seconds, 0) AS itoi_pct,
    c.comp_fwd,
    c.comp_def,
    c.line_number,
    c.deployment_score,
    pm.ppi_plus
FROM competition c
LEFT JOIN players p ON c.playerId = p.playerId
LEFT JOIN player_metrics pm ON c.playerId = pm.playerId
JOIN (
    SELECT gameId, team, SUM(toi_seconds) AS team_total
    FROM competition
    WHERE position IN ('F', 'D')
    GROUP BY gameId, team
) tt ON c.gameId = tt.gameId AND c.team = tt.team
WHERE c.gameId = ? AND c.position IN ('F', 'D')
ORDER BY c.toi_seconds DESC
"""


def _make_position_table(df, pos="F"):
    """Build a single sortable DataTable for one position group."""
    df = df.copy().sort_values("toi_seconds", ascending=False)
    df["toi_display"]      = df["toi_seconds"].apply(seconds_to_mmss)
    df["comp_fwd_display"] = df["comp_fwd"].apply(seconds_to_mmss)
    df["comp_def_display"] = df["comp_def"].apply(seconds_to_mmss)

    columns = [
        {"name": "Player",         "id": "playerName"},
        {"name": "5v5 TOI",        "id": "toi_display"},
        {"name": "tTOI%",          "id": "toi_share", "type": "numeric", "format": FormatTemplate.percentage(1)},
        {"name": "iTOI%",          "id": "itoi_pct",  "type": "numeric", "format": FormatTemplate.percentage(1)},
    ]
    display_cols = [
        "playerName", "toi_display", "toi_share", "itoi_pct",
    ]
    # The position played (v3.10.0): only in a table where someone played out of position.
    if "played" in df.columns and df["played"].astype(bool).any():
        columns.insert(1, {"name": "Played", "id": "played"})
        display_cols.insert(1, "played")
    if "oz" in df.columns:
        columns.extend(_STARTS_COLUMNS)
        display_cols.extend(c["id"] for c in _STARTS_COLUMNS)
    if "inf" in df.columns:  # inner Fenwick (v3.11.2): the game's counts
        columns.extend(_INNER_COLUMNS)
        display_cols.extend(c["id"] for c in _INNER_COLUMNS)
    col_label = "Line" if pos == "F" else "Pair"
    columns.append({"name": col_label,      "id": "line_number",      "type": "numeric"})
    columns.append({"name": "Dep Score",    "id": "deployment_score", "type": "numeric"})
    columns.append({"name": "PPI+",         "id": "ppi_plus",         "type": "numeric", "format": Format(precision=1, scheme=Scheme.fixed).nully("—")})
    columns.append({"name": "Game wPPI+",   "id": "game_wppi_plus",   "type": "numeric", "format": Format(precision=1, scheme=Scheme.fixed).nully("—")})
    display_cols.extend(["line_number", "deployment_score", "ppi_plus", "game_wppi_plus"])

    return html.Div(
        dash_table.DataTable(
            columns=columns,
            data=df[display_cols].to_dict("records"),
            sort_action="native",
            **table_styles(columns),
        ),
        className="table-wrap",
    )


# Deployed starts (v3.9.0): shown only when league.db has them.
_STARTS_COLUMNS = [
    {"name": "OZ", "id": "oz", "type": "numeric"},
    {"name": "NZ", "id": "nz", "type": "numeric"},
    {"name": "DZ", "id": "dz", "type": "numeric"},
]


def load_starts(gid, season):
    """Each skater's deployed starts in the game, or None when league.db has no starts_5v5."""
    if not has_table("starts_5v5", season):
        return None
    return league_query("SELECT playerId, oz, nz, dz FROM starts_5v5 WHERE gameId = ?",
                        params=(gid,), season=season)


def add_starts(players, starts):
    """The players with their deployed starts, 0 for a skater on for no counted faceoff."""
    if starts is None or players.empty:
        return players
    out = players.merge(starts, on="playerId", how="left")
    out[["oz", "nz", "dz"]] = out[["oz", "nz", "dz"]].fillna(0).astype(int)
    return out


# Inner Fenwick (v3.11.2): each skater's on-ice counts in the game, shown only when
# league.db has them.
_INNER_COLUMNS = [
    {"name": "InF", "id": "inf", "type": "numeric"},
    {"name": "InA", "id": "ina", "type": "numeric"},
    {"name": "InF%", "id": "inf_pct", "type": "numeric", "format": FormatTemplate.percentage(1).nully("—")},
]


def load_inner(gid, season):
    """Each skater's on-ice inner Fenwick in the game, or None when league.db has none."""
    if not has_inner_fenwick(season):
        return None
    return league_query("SELECT playerId, inf, ina FROM onice_5v5 WHERE gameId = ?", params=(gid,), season=season)


def add_inner(players, inner):
    """The players with their InF, InA, and InF%: 0 and 0 for a skater on for none, and a
    blank share when both are 0."""
    if inner is None or players.empty:
        return players
    out = players.merge(inner, on="playerId", how="left")
    out[["inf", "ina"]] = out[["inf", "ina"]].fillna(0).astype(int)
    total = out["inf"] + out["ina"]
    out["inf_pct"] = (out["inf"] / total.where(total > 0)).round(4)
    return out


_UNITS_SQL = """
SELECT u.*,
       p1.lastName AS name1, p2.lastName AS name2, p3.lastName AS name3
FROM units_5v5 u
LEFT JOIN players p1 ON p1.playerId = u.player1
LEFT JOIN players p2 ON p2.playerId = u.player2
LEFT JOIN players p3 ON p3.playerId = u.player3
WHERE u.gameId = ?
ORDER BY u.seconds DESC
"""

# Per-60 rates swing too far on less time together than this (D177).
MIN_PER60_SECONDS = 120

_UNIT_COLUMNS = [
    {"name": "Players",   "id": "players",   "presentation": "markdown"},
    {"name": "Together",  "id": "together"},
    {"name": "Stretches", "id": "stints",    "type": "numeric"},
    {"name": "CF",        "id": "cf",        "type": "numeric"},
    {"name": "CA",        "id": "ca",        "type": "numeric"},
    {"name": "CF%",       "id": "cf_pct",    "type": "numeric", "format": FormatTemplate.percentage(1).nully("\u2014")},
    {"name": "CF/60",     "id": "cf60",      "type": "numeric", "format": Format(precision=1, scheme=Scheme.fixed).nully("\u2014")},
    {"name": "CA/60",     "id": "ca60",      "type": "numeric", "format": Format(precision=1, scheme=Scheme.fixed).nully("\u2014")},
]


def load_units(gid, season):
    """The game's 5v5 trios and pairs, or None when league.db has no units_5v5 (built before v3.7.0)."""
    has = league_query("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'units_5v5'",
                       season=season)
    if has.empty:
        return None
    return league_query(_UNITS_SQL, params=(gid,), season=season)


def _md_escape(text):
    return "".join("\\" + ch if ch in "[]()*_`\\" else ch for ch in str(text))


def _player_link(pid, name):
    return f"[{_md_escape(name if isinstance(name, str) and name else pid)}](/player/{int(pid)})"


def unit_rows(units, team, kind):
    """Table rows for one team's trios (kind "F") or pairs ("D"), longest together first."""
    df = units[(units["team"] == team) & (units["kind"] == kind)].sort_values("seconds", ascending=False)
    rows = []
    for r in df.itertuples():
        ids = [(r.player1, r.name1), (r.player2, r.name2), (r.player3, r.name3)]
        links = [_player_link(pid, name) for pid, name in ids if pd.notna(pid)]
        attempts = r.cf + r.ca
        enough = r.seconds >= MIN_PER60_SECONDS
        rows.append({
            "players": " \u00b7 ".join(links),
            "seconds": int(r.seconds),
            "together": seconds_to_mmss(r.seconds),
            "stints": int(r.stints),
            "cf": int(r.cf),
            "ca": int(r.ca),
            "cf_pct": r.cf / attempts if attempts else None,
            "cf60": r.cf * 3600 / r.seconds if enough else None,
            "ca60": r.ca * 3600 / r.seconds if enough else None,
        })
        if "oz" in df.columns:
            rows[-1].update(oz=int(r.oz), nz=int(r.nz), dz=int(r.dz))
        if "inf" in df.columns:  # inner Fenwick (v3.11.3): the unit's counts together
            inner = int(r.inf) + int(r.ina)
            rows[-1].update(inf=int(r.inf), ina=int(r.ina), inf_pct=round(int(r.inf) / inner, 4) if inner else None)
    return rows


def units_section(units, team):
    """A team's "5v5 lines and pairs": a trio table and a pair table. None without units_5v5."""
    if units is None:
        return None
    parts = [html.H5("5v5 lines and pairs", style={"marginTop": "1.5rem", "marginBottom": "0.25rem"})]
    columns = (_UNIT_COLUMNS + (_STARTS_COLUMNS if "oz" in units.columns else [])
               + (_INNER_COLUMNS if "inf" in units.columns else []))
    for kind, label in (("F", "Forward trios"), ("D", "Defense pairs")):
        rows = unit_rows(units, team, kind)
        parts.append(html.H6(label, style={"marginTop": "0.75rem", "marginBottom": "0.25rem"}))
        if not rows:
            parts.append(html.P("None played 20 seconds together in one stretch."))
            continue
        parts.append(html.Div(
            dash_table.DataTable(
                columns=columns,
                data=rows,
                sort_action="native",
                **table_styles(columns),
            ),
            className="table-wrap",
        ))
    return html.Div(parts)


def _make_player_tables(df):
    """Return an html.Div with separate sortable Forwards and Defensemen tables."""
    sections = []
    for pos, label in [("F", "Forwards"), ("D", "Defensemen")]:
        pos_df = df[df["position"] == pos]
        if pos_df.empty:
            continue
        sections.append(html.H5(label, style={"marginTop": "1rem", "marginBottom": "0.25rem"}))
        sections.append(_make_position_table(pos_df, pos=pos))
    return html.Div(sections) if sections else html.Div("No player data.")


def layout(game_id=None, **_query):
    if game_id is None:
        return html.Div("No game specified.")

    try:
        gid = int(game_id)
    except (TypeError, ValueError):
        return html.Div(f"Invalid game ID: {game_id}")

    season = str(gid)[:4]
    meta_df    = league_query(_META_SQL, params=(gid,), season=season)
    heavy_df   = league_query(_HEAVINESS_SQL, params=(gid,), season=season)
    players_df = league_query(with_positions(_PLAYERS_SQL, season), params=(gid,), season=season)
    if "listed_position" in players_df.columns:
        players_df["played"] = [position_note(*v) for v in players_df[
            ["position", "listed_position", "fwd_seconds", "def_seconds"]].itertuples(index=False)]
    units      = load_units(gid, season)
    players_df = add_starts(players_df, load_starts(gid, season))
    players_df = add_inner(players_df, load_inner(gid, season))

    if meta_df.empty:
        return html.Div(f"Game {gid} not found.")

    meta       = meta_df.iloc[0]
    away       = meta["awayTeam_abbrev"]
    home       = meta["homeTeam_abbrev"]
    away_score = int(meta["awayTeam_score"] or 0)
    home_score = int(meta["homeTeam_score"] or 0)

    # Score display: winner first
    if home_score > away_score:
        score_str = f"{home} {home_score}\u2013{away_score} {away}"
    else:
        score_str = f"{away} {away_score}\u2013{home_score} {home}"

    # Heaviness summary table
    heavy = {}
    for _, row in heavy_df.iterrows():
        heavy[row["team"]] = row

    def _h(team, col):
        series = heavy.get(team)
        if series is None:
            return "\u2014"
        val = series[col] if col in series.index else None
        if val is None or (isinstance(val, float) and math.isnan(val)):
            return "\u2014"
        return round(float(val), 4)

    th_style = {
        "textAlign": "left", "padding": "6px 10px",
        "borderBottom": "2px solid #dee2e6", "fontSize": "13px", "fontWeight": "bold",
    }
    td_style = {"padding": "6px 10px", "borderBottom": "1px solid #dee2e6", "fontSize": "14px"}

    heaviness_table = html.Table([
        html.Thead(html.Tr([
            html.Th("Team",      style=th_style),
            html.Th("FWD PPI",   style=th_style),
            html.Th("DEF PPI",   style=th_style),
            html.Th("Team PPI",  style=th_style),
            html.Th("FWD wPPI",  style=th_style),
            html.Th("DEF wPPI",  style=th_style),
            html.Th("Team wPPI", style=th_style),
        ])),
        html.Tbody([
            html.Tr([
                html.Td(away, style=td_style),
                html.Td(_h(away, "fwd_ppi"),   style=td_style),
                html.Td(_h(away, "def_ppi"),   style=td_style),
                html.Td(_h(away, "team_ppi"),  style=td_style),
                html.Td(_h(away, "fwd_wppi"),  style=td_style),
                html.Td(_h(away, "def_wppi"),  style=td_style),
                html.Td(_h(away, "team_wppi"), style=td_style),
            ]),
            html.Tr([
                html.Td(home, style=td_style),
                html.Td(_h(home, "fwd_ppi"),   style=td_style),
                html.Td(_h(home, "def_ppi"),   style=td_style),
                html.Td(_h(home, "team_ppi"),  style=td_style),
                html.Td(_h(home, "fwd_wppi"),  style=td_style),
                html.Td(_h(home, "def_wppi"),  style=td_style),
                html.Td(_h(home, "team_wppi"), style=td_style),
            ]),
        ]),
    ])

    # Compute game wPPI+: (ppi_plus × toi_seconds) / league_mean_wppi × 100
    # Uses same league mean as the seasonal metric — only the toi_seconds differs (this game vs season avg).
    if not players_df.empty:
        league_mean_wppi = _league_mean_wppi(season)
        if league_mean_wppi and league_mean_wppi > 0:
            players_df["game_wppi_plus"] = (
                (players_df["ppi_plus"] * players_df["toi_seconds"]) / league_mean_wppi * 100
            ).round(1)
        else:
            players_df["game_wppi_plus"] = None
        players_df["ppi_plus"] = pd.to_numeric(players_df["ppi_plus"], errors="coerce").round(1)

    # Player tables by team
    if players_df.empty:
        away_table = html.Div("No player data.")
        home_table = html.Div("No player data.")
    else:
        away_df = players_df[players_df["team"] == away]
        home_df = players_df[players_df["team"] == home]
        away_table = _make_player_tables(away_df) if not away_df.empty else html.Div("No player data.")
        home_table = _make_player_tables(home_df) if not home_df.empty else html.Div("No player data.")

    return html.Div([
        html.H2(f"Game {gid}"),
        html.P(
            f"{meta['gameDate']}  |  {score_str}",
            style={"fontSize": "1.1rem", "marginBottom": "1rem"},
        ),
        # Every event in this game, with who was on the ice (v3.6.0).
        html.P(dcc.Link("Plays", href=f"/plays?game={gid}")),
        html.Div(heaviness_table, className="table-scroll"),
        html.Div([
            html.Div([html.H4(f"{away} (Away)"), away_table, units_section(units, away)]),
            html.Div([html.H4(f"{home} (Home)"), home_table, units_section(units, home)]),
        ], className="game-teams"),
    ])
