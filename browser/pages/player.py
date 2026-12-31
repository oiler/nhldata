# browser/pages/player.py
import dash
import pandas as pd
from dash import html, dash_table, callback, Input, Output, dcc
from dash.dash_table import FormatTemplate
from dash.dash_table.Format import Format, Scheme

from browser.db import has_inner_fenwick, has_table, league_query, player_meta, with_positions
from browser.filters import make_filter_bar, register_home_away_callback, register_season_callback, compute_deployment_metrics, season_not_ready, season_results, with_season_caption
from browser.seasons import normalize_season
from browser.metrics import (carryover_per_player, deployed_starts_totals, events_per60, corsi_per60,
                             inner_fenwick_per60, points_per100_shots, position_note, position_split, rank_min_games,
                             season_positions)
from browser.runtime_paths import player_bursts_csv
from browser.table_style import table_styles
from browser.utils import seconds_to_mmss

dash.register_page(__name__, path_template="/player/<player_id>", name="Player")
register_home_away_callback("player")
register_season_callback("player")

_GAMES_SQL = """
SELECT c.gameId, g.gameDate, c.team,
       g.awayTeam_abbrev, g.homeTeam_abbrev,
       g.awayTeam_score, g.homeTeam_score,
       g.periodDescriptor_number,
       c.toi_seconds,
       c.total_toi_seconds,
       5.0 * c.toi_seconds / NULLIF(tt.team_total, 0) AS toi_share,
       c.toi_seconds * 1.0 / NULLIF(c.total_toi_seconds, 0) AS itoi_pct,
       c.line_number, c.deployment_score
FROM competition c
JOIN games g ON c.gameId = g.gameId
JOIN (
    SELECT gameId, team, SUM(toi_seconds) AS team_total
    FROM competition
    WHERE position IN ('F', 'D')
    GROUP BY gameId, team
) tt ON c.gameId = tt.gameId AND c.team = tt.team
WHERE c.playerId = ?
  AND g.gameDate BETWEEN ? AND ?
"""

_HA_HOME = " AND c.team = g.homeTeam_abbrev"
_HA_AWAY = " AND c.team = g.awayTeam_abbrev"

_ORDER = " ORDER BY g.gameDate ASC"

_COMP_SQL = """
SELECT c.playerId, c.team, c.gameId, c.toi_seconds, c.total_toi_seconds, c.position,
       c.pct_vs_top_fwd, c.pct_vs_top_def, c.comp_fwd, c.comp_def
FROM competition c
JOIN games g ON c.gameId = g.gameId
WHERE c.playerId = ?
  AND c.position IN ('F', 'D')
  AND g.gameDate BETWEEN ? AND ?
"""

_COMP_HA_HOME = " AND c.team = g.homeTeam_abbrev"
_COMP_HA_AWAY = " AND c.team = g.awayTeam_abbrev"

_PPI_SQL = "SELECT playerId, ppi, ppi_plus, wppi, wppi_plus FROM player_metrics"
_POINTS_SQL = "SELECT playerId, gameId, goals, assists, points FROM points_5v5"

_ALL_COMP_SQL = """
SELECT c.playerId, c.position, c.team, c.gameId, c.toi_seconds, c.total_toi_seconds,
       c.pct_vs_top_fwd, c.pct_vs_top_def, c.comp_fwd, c.comp_def, c.line_number,
       c.deployment_score,
       g.homeTeam_abbrev, g.awayTeam_abbrev
FROM competition c
JOIN games g ON c.gameId = g.gameId
WHERE c.position IN ('F', 'D')
  AND g.gameDate BETWEEN ? AND ?
"""

_ALL_COMP_HA_HOME = " AND c.team = g.homeTeam_abbrev"
_ALL_COMP_HA_AWAY = " AND c.team = g.awayTeam_abbrev"

_EVENTS_SQL = "SELECT gameId, playerId, hits, blocks, takeaways, giveaways, ishots FROM events_5v5"
_ONICE_SQL = "SELECT gameId, playerId, cf, ca FROM onice_5v5"
_ONICE_INNER_SQL = "SELECT gameId, playerId, cf, ca, inf, ina FROM onice_5v5"  # v3.11.0

ISA_RANK_MIN = 50  # min 5v5 individual shot attempts in window to qualify for the P/100iSA rank


def _load_bursts(season: str) -> pd.DataFrame:
    path = player_bursts_csv(season)
    if not path.exists():
        return pd.DataFrame(columns=["bursts_per_60", "speed_max_mph"]).set_index(
            pd.Index([], name="playerId")
        )
    df = pd.read_csv(path)[["playerId", "bursts_per_60", "speed_max_mph"]]
    return df.set_index("playerId")


def layout(player_id=None, **_query):
    if player_id is None:
        return html.Div("No player specified.")
    try:
        pid = int(player_id)
    except (TypeError, ValueError):
        return html.Div(f"Invalid player ID: {player_id}")

    m = player_meta(pid)
    if m is None:
        name = f"Player {pid}"
        subtitle = ""
        pos_code = "F"
    else:
        name = f"{m['firstName']} {m['lastName']}"
        subtitle = f"{m['currentTeamAbbrev']} · {m['position']}"
        pos_code = "D" if m["position"] == "D" else "F"

    return html.Div([
        html.H2(name),
        html.P(subtitle, style={"color": "#6c757d", "marginTop": "-0.5rem", "marginBottom": "1rem"}),
        dcc.Store(id="player-pid", data=pid),
        dcc.Store(id="player-position", data=pos_code),
        make_filter_bar("player", include_home_away=True),
        season_results("player"),
    ])


@callback(
    Output("player-content", "children"),
    Input("player-date-start", "date"),
    Input("player-date-end", "date"),
    Input("player-home-away", "data"),
    Input("player-pid", "data"),
    Input("player-position", "data"),
    Input("store-season", "data"),
)
@with_season_caption
def update_player(date_start, date_end, home_away, pid, position, season):
    season = normalize_season(season)
    not_ready = season_not_ready(season)
    if not_ready:
        return not_ready
    if not date_start or not date_end or pid is None:
        return html.P("Select a date range.")

    sql = _GAMES_SQL
    if home_away == "home":
        sql += _HA_HOME
    elif home_away == "away":
        sql += _HA_AWAY
    sql += _ORDER

    games_df = league_query(sql, params=(pid, date_start, date_end), season=season)
    if games_df.empty:
        return html.P("No game data for this range.")

    # --- Season Summary ---
    comp_sql = _COMP_SQL
    if home_away == "home":
        comp_sql += _COMP_HA_HOME
    elif home_away == "away":
        comp_sql += _COMP_HA_AWAY
    comp_df = league_query(with_positions(comp_sql, season), params=(pid, date_start, date_end), season=season)
    # The season position over the games selected, and the split (v3.10.0, D199).
    position_text = None
    if not comp_df.empty:
        position = season_positions(comp_df).get(pid, position)
        if "fwd_seconds" in comp_df.columns:
            position_text = position_split(position, int(comp_df["fwd_seconds"].sum()),
                                           int(comp_df["def_seconds"].sum()))
    # Deployed starts (v3.9.0); None for a league.db built before them.
    starts_df = (league_query("SELECT gameId, playerId, oz, nz, dz FROM starts_5v5 WHERE playerId = ?",
                              params=(pid,), season=season)
                 if has_table("starts_5v5", season) else None)

    summary_section = html.Div()
    if not comp_df.empty:
        gp = comp_df["gameId"].nunique()
        total_toi = comp_df["toi_seconds"].sum()
        toi_per_game = total_toi / gp if gp > 0 else 0
        # TOI share (avg of per-game share)
        game_toi_share = games_df["toi_share"].dropna()
        avg_toi_share = game_toi_share.mean() if not game_toi_share.empty else 0

        # iTOI% (avg of per-game 5v5/total ratio)
        game_itoi_pct = games_df["itoi_pct"].dropna()
        avg_itoi_pct = game_itoi_pct.mean() if not game_itoi_pct.empty else 0

        # Points
        pts_df = league_query(_POINTS_SQL, season=season)
        total_goals = total_assists = total_points = 0
        if not pts_df.empty:
            player_pts = pts_df[
                (pts_df["playerId"] == pid)
                & (pts_df["gameId"].isin(comp_df["gameId"].unique()))
            ]
            total_goals = int(player_pts["goals"].sum())
            total_assists = int(player_pts["assists"].sum())
            total_points = int(player_pts["points"].sum())
        p_per_60 = total_points * 3600 / total_toi if total_toi > 0 else 0

        # PPI / wPPI — need all F+D data for correct team-relative TOI share
        ppi_df = league_query(_PPI_SQL, season=season)
        all_comp_sql = _ALL_COMP_SQL
        if home_away == "home":
            all_comp_sql += _ALL_COMP_HA_HOME
        elif home_away == "away":
            all_comp_sql += _ALL_COMP_HA_AWAY
        all_comp_df = league_query(with_positions(all_comp_sql, season), params=(date_start, date_end), season=season)
        events_df = league_query(_EVENTS_SQL, season=season)
        onice_df = league_query(_ONICE_INNER_SQL if has_inner_fenwick(season) else _ONICE_SQL, season=season)

        ppi_val = ppi_plus_val = wppi_plus_val = None
        if not ppi_df.empty:
            player_ppi = ppi_df[ppi_df["playerId"] == pid]
            if not player_ppi.empty:
                ppi_val = round(float(player_ppi.iloc[0]["ppi"]), 2)
                ppi_plus_val = round(float(player_ppi.iloc[0]["ppi_plus"]), 1)
            # wPPI+ from full league data (not single-player comp_df)
            metrics = compute_deployment_metrics(all_comp_df, ppi_df)
            if not metrics.empty and pid in metrics.index:
                wppi_plus_val = round(float(metrics.loc[pid, "wppi_plus"]), 1)

        # Record (W-L-OTL)
        wins = losses = otl = 0
        for _, r in games_df.iterrows():
            is_home = r["team"] == r["homeTeam_abbrev"]
            own = int(r["homeTeam_score"] or 0) if is_home else int(r["awayTeam_score"] or 0)
            opp = int(r["awayTeam_score"] or 0) if is_home else int(r["homeTeam_score"] or 0)
            if own > opp:
                wins += 1
            elif int(r["periodDescriptor_number"] or 0) > 3:
                otl += 1
            else:
                losses += 1

        # --- League-wide ranks (filtered to same position) ---
        # Each player at his season position over the games selected (D199)
        league_positions = season_positions(all_comp_df) if not all_comp_df.empty else pd.Series(dtype=str)
        league_comp_df = all_comp_df[all_comp_df["playerId"].map(league_positions) == position]

        ranks = {}
        sb_a60 = max_mph = dpl_val = dps_val = None
        hits60 = blocks60 = tk60 = gv60 = cf60 = ca60 = cf_pct_val = isa60 = p100 = None
        inf60 = ina60 = inf_pct_val = None
        min_games = rank_min_games(all_comp_df)  # v3.11.1: a third of a team's games in the range
        if not league_comp_df.empty:
            lg = league_comp_df.groupby("playerId").agg(
                games_played=("gameId", "nunique"),
                total_toi=("toi_seconds", "sum"),
                total_all_toi=("total_toi_seconds", "sum"),
            )
            lg = lg[lg["games_played"] >= min_games]
            lg["toi_per_game"] = lg["total_toi"] / lg["games_played"]

            # TOI share per player
            game_teams = league_comp_df.groupby(["gameId", "team"]).agg(
                team_total=("toi_seconds", "sum")
            )
            merged = league_comp_df.merge(game_teams, on=["gameId", "team"])
            merged["game_share"] = 5.0 * merged["toi_seconds"] / merged["team_total"]
            lg["avg_toi_share"] = merged.groupby("playerId")["game_share"].mean()

            # iTOI% (5v5 fraction of total ice time)
            lg["avg_itoi_pct"] = lg["total_toi"] / lg["total_all_toi"].where(lg["total_all_toi"] > 0)

            # Points
            if not pts_df.empty:
                valid = league_comp_df[["playerId", "gameId"]].drop_duplicates()
                lpts = pts_df.merge(valid, on=["playerId", "gameId"], how="inner")
                lpts_agg = lpts.groupby("playerId").agg(
                    total_goals=("goals", "sum"),
                    total_assists=("assists", "sum"),
                    total_points=("points", "sum"),
                )
                lg = lg.join(lpts_agg)
            for c in ["total_goals", "total_assists", "total_points"]:
                lg[c] = lg[c].fillna(0).astype(int) if c in lg.columns else 0
            lg["p_per_60"] = lg["total_points"] * 3600 / lg["total_toi"]

            # PPI / wPPI+ from deployment metrics
            lg_metrics = compute_deployment_metrics(league_comp_df, ppi_df)
            if not lg_metrics.empty:
                lg = lg.join(lg_metrics[["ppi", "ppi_plus", "wppi_plus"]])

            # Carry-over stats: avg line number, bursts, speed; and DPS+
            bursts_df = _load_bursts(season)
            carry = carryover_per_player(league_comp_df, bursts_df)
            lg = lg.join(carry)

            pool_games = league_comp_df[["gameId", "playerId", "toi_seconds"]]  # per-(game,player) 5v5 TOI; per-60 denominator

            # Events per-60 (hits, blocks, takeaways, giveaways) — restrict to pool games
            if not events_df.empty:
                pool_events = events_df.merge(
                    league_comp_df[["gameId", "playerId"]].drop_duplicates(),
                    on=["gameId", "playerId"],
                    how="inner",
                )
                lg = lg.join(events_per60(pool_events, pool_games))

                pool_points = (
                    pts_df.merge(
                        league_comp_df[["gameId", "playerId"]].drop_duplicates(),
                        on=["gameId", "playerId"], how="inner",
                    )
                    if not pts_df.empty else pd.DataFrame(columns=["gameId", "playerId", "points"])
                )
                lg = lg.join(points_per100_shots(pool_points, pool_events, min_attempts=ISA_RANK_MIN))

            # Corsi per-60 (CF/60, CA/60, CF%) — restrict to pool games
            if not onice_df.empty:
                pool_onice = onice_df.merge(
                    league_comp_df[["gameId", "playerId"]].drop_duplicates(),
                    on=["gameId", "playerId"],
                    how="inner",
                )
                lg = lg.join(corsi_per60(pool_onice, pool_games))
                if "inf" in pool_onice.columns:  # inner Fenwick (v3.11.0)
                    lg = lg.join(inner_fenwick_per60(pool_onice, pool_games))

            if not lg_metrics.empty:
                rate_col = "fwd_deployment_rate" if position == "F" else "deployment_rate"
                if rate_col in lg_metrics.columns:
                    lg["dps_plus"] = lg_metrics[rate_col]

            pool = len(lg)

            # Rank helper: ascending=False means higher value = rank 1
            def _rank(col, ascending=False):
                if col not in lg.columns or pid not in lg.index:
                    return None
                series = lg[col].dropna()
                if pid not in series.index:
                    return None
                r = int(series.rank(ascending=ascending, method="min").loc[pid])
                return f"{r} / {pool}"

            ranks = {
                "GP":          _rank("games_played"),
                "G":           _rank("total_goals"),
                "A":           _rank("total_assists"),
                "P":           _rank("total_points"),
                "P/60":        _rank("p_per_60"),
                "5v5 TOI/GP":  _rank("toi_per_game"),
                "tTOI%":       _rank("avg_toi_share"),
                "iTOI%":       _rank("avg_itoi_pct"),
                "PPI":         _rank("ppi"),
                "PPI+":        _rank("ppi_plus"),
                "wPPI+":       _rank("wppi_plus"),
                "SB/a60":      _rank("bursts_per_60"),
                "Max MPH":     _rank("speed_max_mph"),
                "DPL":         _rank("avg_line", ascending=True),
                "DPS+":        _rank("dps_plus"),
                "Hits/60":     _rank("hits_per60"),
                "Blocks/60":   _rank("blocks_per60"),
                "TK/60":       _rank("tk_per60"),
                "GV/60":       _rank("gv_per60"),
                "iSA/60":      _rank("ishots_per60"),
                "P/100iSA":    _rank("p_per100_ranked"),
                "CF/60":       _rank("cf_per60"),
                "CA/60":       _rank("ca_per60", ascending=True),
                "CF%":         _rank("cf_pct"),
                "InF/60":      _rank("inf_per60"),
                "InA/60":      _rank("ina_per60", ascending=True),
                "InF%":        _rank("inf_pct"),
            }

            def _pool_val(col):
                if pid in lg.index and col in lg.columns:
                    v = lg.loc[pid, col]
                    return None if pd.isna(v) else float(v)
                return None

            sb_a60  = _pool_val("bursts_per_60")
            max_mph = _pool_val("speed_max_mph")
            dpl_val = _pool_val("avg_line")
            dps_val = _pool_val("dps_plus")
            hits60      = _pool_val("hits_per60")
            blocks60    = _pool_val("blocks_per60")
            tk60        = _pool_val("tk_per60")
            gv60        = _pool_val("gv_per60")
            cf60        = _pool_val("cf_per60")
            ca60        = _pool_val("ca_per60")
            cf_pct_val  = _pool_val("cf_pct")
            inf60       = _pool_val("inf_per60")
            ina60       = _pool_val("ina_per60")
            inf_pct_val = _pool_val("inf_pct")
            isa60       = _pool_val("ishots_per60")
            p100        = _pool_val("p_per100")

        def _fmt(val, decimals=2):
            return f"{val:.{decimals}f}" if val is not None else "\u2014"

        label_style = {"color": "#6c757d", "fontSize": "0.8rem", "marginBottom": "2px"}
        value_style = {"fontSize": "1.1rem", "fontWeight": "bold"}
        rank_style = {"color": "#6c757d", "fontSize": "0.75rem"}
        cell_style = {"textAlign": "center", "padding": "0.5rem 1rem"}

        starts_cells = []
        if starts_df is not None:
            totals = deployed_starts_totals(starts_df, comp_df[["gameId", "playerId"]])
            own = totals.loc[pid] if pid in totals.index else {"oz": 0, "nz": 0, "dz": 0}
            starts_cells = [("OZ", int(own["oz"])), ("NZ", int(own["nz"])), ("DZ", int(own["dz"]))]

        def stat_cell(label, value, rank=None):
            children = [
                html.Div(label, style=label_style),
                html.Div(str(value), style=value_style),
            ]
            if rank:
                children.append(html.Div(rank, style=rank_style))
            return html.Div(children, style=cell_style)

        summary_section = html.Div([
            html.H4("Season Summary", style={"marginBottom": "0.5rem"}),
            html.P(f"Ranks are among {'forwards' if position == 'F' else 'defensemen'} with at least {min_games} "
                   f"{'game' if min_games == 1 else 'games'} in this range.", className="season-caption"),
            html.P(f"Position: {position_text}", style={"marginBottom": "0.5rem"}) if position_text else None,
            html.Div([
                stat_cell("GP", gp, ranks.get("GP")),
                stat_cell("Record", f"{wins}-{losses}-{otl}"),
                stat_cell("G", total_goals, ranks.get("G")),
                stat_cell("A", total_assists, ranks.get("A")),
                stat_cell("P", total_points, ranks.get("P")),
                stat_cell("P/60", _fmt(p_per_60), ranks.get("P/60")),
                stat_cell("5v5 TOI/GP", seconds_to_mmss(toi_per_game), ranks.get("5v5 TOI/GP")),
                stat_cell("tTOI%", _fmt(avg_toi_share * 100, 1) + "%", ranks.get("tTOI%")),
                stat_cell("iTOI%", _fmt(avg_itoi_pct * 100, 1) + "%", ranks.get("iTOI%")),
                stat_cell("PPI", _fmt(ppi_val), ranks.get("PPI")),
                stat_cell("PPI+", _fmt(ppi_plus_val, 1), ranks.get("PPI+")),
                stat_cell("wPPI+", _fmt(wppi_plus_val, 1), ranks.get("wPPI+")),
                stat_cell("SB/a60", _fmt(sb_a60), ranks.get("SB/a60")),
                stat_cell("Max MPH", _fmt(max_mph), ranks.get("Max MPH")),
                stat_cell("DPL", _fmt(dpl_val), ranks.get("DPL")),
                stat_cell("DPS+", _fmt(dps_val, 1), ranks.get("DPS+")),
                stat_cell("Hits/60", _fmt(hits60), ranks.get("Hits/60")),
                stat_cell("Blocks/60", _fmt(blocks60), ranks.get("Blocks/60")),
                stat_cell("TK/60", _fmt(tk60), ranks.get("TK/60")),
                stat_cell("GV/60", _fmt(gv60), ranks.get("GV/60")),
                stat_cell("iSA/60", _fmt(isa60, 1), ranks.get("iSA/60")),
                stat_cell("P/100iSA", _fmt(p100), ranks.get("P/100iSA")),
                stat_cell("CF/60", _fmt(cf60, 1), ranks.get("CF/60")),
                stat_cell("CA/60", _fmt(ca60, 1), ranks.get("CA/60")),
                stat_cell("CF%", _fmt((cf_pct_val or 0) * 100, 1) + "%" if cf_pct_val is not None else "—", ranks.get("CF%")),
                *([stat_cell("InF/60", _fmt(inf60, 1), ranks.get("InF/60")),
                   stat_cell("InA/60", _fmt(ina60, 1), ranks.get("InA/60")),
                   stat_cell("InF%", _fmt(inf_pct_val * 100, 1) + "%" if inf_pct_val is not None else "—",
                             ranks.get("InF%"))]
                  if "inf" in onice_df.columns else []),
                *[stat_cell(label, value) for label, value in starts_cells],
            ], style={
                "display": "flex", "flexWrap": "wrap", "gap": "0.25rem",
                "padding": "0.75rem", "backgroundColor": "#f8f9fa",
                "borderRadius": "8px", "marginBottom": "1.5rem",
                "border": "1px solid #dee2e6",
            }),
        ])

    game_starts = ({} if starts_df is None else
                   {int(s.gameId): {"oz": int(s.oz), "nz": int(s.nz), "dz": int(s.dz)}
                    for s in starts_df.itertuples()})
    # Inner Fenwick per game (v3.11.0): raw counts and the game's share.
    game_inner = {}
    if has_inner_fenwick(season):
        mine = league_query("SELECT gameId, inf, ina FROM onice_5v5 WHERE playerId = ?", params=(pid,), season=season)
        for g in mine.itertuples():
            total = int(g.inf) + int(g.ina)
            game_inner[int(g.gameId)] = {"inf": int(g.inf), "ina": int(g.ina),
                                         "inf_pct": round(int(g.inf) / total, 4) if total else None}
    game_notes = ({} if "listed_position" not in comp_df.columns else
                  {int(c.gameId): position_note(c.position, c.listed_position, c.fwd_seconds, c.def_seconds)
                   for c in comp_df.itertuples()})
    rows = []
    for _, r in games_df.iterrows():
        is_home  = r["team"] == r["homeTeam_abbrev"]
        opponent = r["awayTeam_abbrev"] if is_home else r["homeTeam_abbrev"]
        own_score = int(r["homeTeam_score"] or 0) if is_home else int(r["awayTeam_score"] or 0)
        opp_score = int(r["awayTeam_score"] or 0) if is_home else int(r["homeTeam_score"] or 0)

        if own_score > opp_score:
            result = "W"
        elif int(r["periodDescriptor_number"] or 0) > 3:
            result = "OTL"
        else:
            result = "L"

        rows.append({
            "game_link":      f"[{r['gameId']}](/game/{r['gameId']})",
            "gameDate":       r["gameDate"],
            "team":           r["team"],
            "homeAway":       "Home" if is_home else "Away",
            "opponent":       opponent,
            "score":          f"{own_score}\u2013{opp_score}",
            "result":         result,
            "toi_display":    seconds_to_mmss(r["toi_seconds"]),
            "toi_share":      round(float(r["toi_share"]), 4) if r["toi_share"] is not None else None,
            "itoi_pct":        round(float(r["itoi_pct"]), 4) if r["itoi_pct"] is not None else None,
            "line_number":     int(r["line_number"]) if r["line_number"] is not None else None,
            "deployment_score": int(r["deployment_score"]) if r["deployment_score"] is not None else None,
            **game_starts.get(r["gameId"], {"oz": 0, "nz": 0, "dz": 0}),
            "played":         game_notes.get(int(r["gameId"]), ""),
            **game_inner.get(int(r["gameId"]), {"inf": None, "ina": None, "inf_pct": None}),
        })

    _ci = {"case": "insensitive"}
    columns = [
        {"name": "Game",         "id": "game_link",      "presentation": "markdown", "filter_options": _ci},
        {"name": "Date",         "id": "gameDate",        "type": "text",    "filter_options": _ci},
        {"name": "Team",         "id": "team",            "type": "text",    "filter_options": _ci},
        {"name": "H/A",          "id": "homeAway",        "type": "text",    "filter_options": _ci},
        {"name": "Opp",          "id": "opponent",        "type": "text",    "filter_options": _ci},
        {"name": "Score",        "id": "score",           "type": "text",    "filter_options": _ci},
        {"name": "Result",       "id": "result",          "type": "text",    "filter_options": _ci},
        {"name": "5v5 TOI",      "id": "toi_display",     "type": "text",    "filter_options": _ci},
        {"name": "tTOI%",      "id": "toi_share",        "type": "numeric", "format": FormatTemplate.percentage(1)},
        {"name": "iTOI%",      "id": "itoi_pct",         "type": "numeric", "format": FormatTemplate.percentage(1)},
        {"name": "Line",       "id": "line_number",      "type": "numeric"},
        {"name": "Dep Score",  "id": "deployment_score", "type": "numeric"},
    ]
    if starts_df is not None:
        columns += [{"name": z.upper(), "id": z, "type": "numeric"} for z in ("oz", "nz", "dz")]
    if game_inner:  # inner Fenwick (v3.11.0): each game's counts
        columns += [
            {"name": "InF", "id": "inf", "type": "numeric"},
            {"name": "InA", "id": "ina", "type": "numeric"},
            {"name": "InF%", "id": "inf_pct", "type": "numeric", "format": FormatTemplate.percentage(1).nully("—")},
        ]
    if any(r["played"] for r in rows):  # v3.10.0: games out of position
        columns.insert(8, {"name": "Played", "id": "played", "type": "text", "filter_options": _ci})

    _styles = table_styles(columns)
    _styles["style_data_conditional"] = _styles["style_data_conditional"] + [
        {"if": {"filter_query": '{result} = "W"', "column_id": "result"}, "color": "green"},
        {"if": {"filter_query": '{result} = "OTL"', "column_id": "result"}, "color": "darkorange"},
        {"if": {"filter_query": '{result} = "L"', "column_id": "result"}, "color": "crimson"},
    ]

    return html.Div([
        summary_section,
        html.H4("Game Log", style={"marginBottom": "0.5rem"}),
        html.Div(
            dash_table.DataTable(
                columns=columns,
                data=rows,
                markdown_options={"link_target": "_self"},
                sort_action="native",
                filter_action="native",
                page_action="native",
                page_size=50,
                **_styles,
            ),
            className="table-wrap",
        ),
    ])
