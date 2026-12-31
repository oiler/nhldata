# browser/metrics.py
"""Shared metric calculations used by both build_league_db and filters."""

import pandas as pd


def compute_wppi_and_toi_share(eligible: pd.DataFrame, comp_df: pd.DataFrame) -> pd.DataFrame:
    """Compute wPPI, wPPI+, avg_toi_share for eligible players.

    wPPI (raw) = avg(ppi_plus × toi_seconds) per game.
    Every second a player is on ice they contribute their PPI+ to the raw score.
    A player at 100 PPI+ playing average minutes scores exactly the league mean.

    wPPI+ = wPPI / league_mean(wPPI) × 100  (ratio-normalized, same as PPI+)
    - Heavy player (PPI+ > 100) playing few minutes: wPPI+ < PPI+
    - Heavy player playing heavy minutes: wPPI+ > PPI+
    - Light player (PPI+ < 100) playing heavy minutes: wPPI+ > PPI+ (more below 100 in absolute terms)
    - Light player playing few minutes: wPPI+ closer to 100 than PPI+

    avg_toi_share: per-game mean of (5 × player_toi / team_toi), retained for display.

    Args:
        eligible: DataFrame indexed by playerId with columns: ppi, ppi_plus.
                  Rows should already be filtered to eligible players (GP >= 5).
        comp_df:  Full competition data with columns:
                  playerId, team, gameId, toi_seconds.

    Returns:
        Copy of eligible with added columns: wppi, wppi_plus, avg_toi_share.
        Players with no valid games are dropped.
        Returns empty DataFrame if no valid values can be computed.
    """
    eligible = eligible.copy()

    # avg_toi_share: mean of per-game (5 × player_toi / team_toi) across player's games.
    # team_toi uses full comp (all skaters, not just eligible), matching real game deployment totals.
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

    # wPPI: avg per-game raw score = ppi_plus × toi_seconds.
    # Each second on ice contributes the player's PPI+ to the running total.
    player_games = cs[cs["playerId"].isin(eligible.index)].merge(
        eligible[["ppi_plus"]].reset_index(), on="playerId"
    )
    player_games["raw_score"] = player_games["ppi_plus"] * player_games["toi_seconds"]
    wppi = (
        player_games.groupby("playerId")["raw_score"]
        .mean()
        .rename("wppi")
    )
    eligible = eligible.join(wppi)
    eligible = eligible[eligible["wppi"].notna()]

    if eligible.empty:
        return pd.DataFrame()

    # wPPI+: ratio-normalized to league mean = 100, same pattern as PPI+.
    league_mean = eligible["wppi"].mean()
    if league_mean and league_mean > 0:
        eligible["wppi_plus"] = eligible["wppi"] / league_mean * 100.0
    else:
        eligible["wppi_plus"] = 100.0

    return eligible


def carryover_per_player(comp_df: pd.DataFrame, bursts_df: pd.DataFrame) -> pd.DataFrame:
    """Per-player carry-over stats: mean line number joined with skating bursts.

    Args:
        comp_df:   competition rows with columns playerId, line_number.
        bursts_df: indexed by playerId with bursts_per_60, speed_max_mph.

    Returns:
        DataFrame indexed by playerId with avg_line, bursts_per_60, speed_max_mph.
        bursts columns are NaN for players absent from bursts_df.
    """
    out = (
        comp_df.groupby("playerId")["line_number"]
        .mean()
        .rename("avg_line")
        .to_frame()
    )
    return out.join(bursts_df[["bursts_per_60", "speed_max_mph"]])


def events_per60(events_df: pd.DataFrame, toi_df: pd.DataFrame) -> pd.DataFrame:
    """Per-60 individual-event rates over all of a player's 5v5 TOI.

    Args:
        events_df: per-(gameId, playerId) with hits, blocks, takeaways, giveaways, ishots.
        toi_df:    per-(gameId, playerId) with toi_seconds (denominator = all filtered games).

    Returns:
        Indexed by playerId: hits_per60, blocks_per60, tk_per60, gv_per60, ishots_per60.
    """
    toi = toi_df.groupby("playerId")["toi_seconds"].sum()
    sums = events_df.groupby("playerId")[["hits", "blocks", "takeaways", "giveaways", "ishots"]].sum()
    out = sums.reindex(toi.index).fillna(0).join(toi.rename("toi"))
    denom = out["toi"].where(out["toi"] > 0)
    return pd.DataFrame({
        "hits_per60":    out["hits"]       * 3600 / denom,
        "blocks_per60":  out["blocks"]     * 3600 / denom,
        "tk_per60":      out["takeaways"]  * 3600 / denom,
        "gv_per60":      out["giveaways"]  * 3600 / denom,
        "ishots_per60":  out["ishots"]     * 3600 / denom,
    })


def gsax_per60(gsax: pd.Series, toi_s: pd.Series) -> pd.Series:
    """GSAx per 60 minutes of goaltending, valid in either situation cut.

    Pairs with GSAx/100 (per 100 shots): the /100 rate asks how well a goalie
    stopped the pucks he saw, the /60 rate asks how many goals he saved per unit
    of ice time. A goalie behind a leaky team faces more shots per 60, so the two
    can disagree — that gap is the point of showing both.

    The caller passes the TOI for its own cut; goalie_seasons.toi_s has been
    cut-aware since 2026-07-30. NaN TOI (no timeline) and zero TOI (played, saw
    no 5v5) both yield NaN.
    """
    return gsax * 3600 / toi_s.where(toi_s > 0)


def xga_per60(xga: pd.Series, toi_s: pd.Series) -> pd.Series:
    """Expected goals against per 60 minutes — the workload term.

    Reads as how much danger the team in front served up, which is what makes
    GSAx/100 and GSAx/60 disagree: two goalies with the same GSAx/100 diverge on
    GSAx/60 exactly in proportion to this.
    """
    return xga * 3600 / toi_s.where(toi_s > 0)


def corsi_per60(onice_df: pd.DataFrame, toi_df: pd.DataFrame) -> pd.DataFrame:
    """Per-60 on-ice Corsi, with the TOI denominator restricted to games that have
    on-ice rows (so missing-timeline games do not dilute the rate).

    Args:
        onice_df: per-(gameId, playerId) with cf, ca.
        toi_df:   per-(gameId, playerId) with toi_seconds.

    Returns:
        Indexed by playerId: cf_per60, ca_per60, cf_pct.
    """
    if onice_df.empty:
        return pd.DataFrame(columns=["cf_per60", "ca_per60", "cf_pct"])
    covered = onice_df[["gameId", "playerId"]].drop_duplicates()
    toi_cov = toi_df.merge(covered, on=["gameId", "playerId"], how="inner")
    toi = toi_cov.groupby("playerId")["toi_seconds"].sum()
    sums = onice_df.groupby("playerId")[["cf", "ca"]].sum()
    out = sums.join(toi.rename("toi"))
    denom = out["toi"].where(out["toi"] > 0)
    total = (out["cf"] + out["ca"]).where((out["cf"] + out["ca"]) > 0)
    return pd.DataFrame({
        "cf_per60": out["cf"] * 3600 / denom,
        "ca_per60": out["ca"] * 3600 / denom,
        "cf_pct":   out["cf"] / total,
    })


def points_per100_shots(points_df: pd.DataFrame, ishots_df: pd.DataFrame, min_attempts: int = 50) -> pd.DataFrame:
    """5v5 points per 100 individual shot attempts, with a min-attempts rank floor.

    Args:
        points_df: per-(gameId, playerId) with a points column (from points_5v5).
        ishots_df: per-(gameId, playerId) with an ishots column (from events_5v5).
        min_attempts: total-attempt floor below which p_per100_ranked is NaN.

    Returns:
        Indexed by playerId:
          total_ishots    — summed individual shot attempts.
          p_per100        — points * 100 / total_ishots (NaN when total_ishots == 0). Display value.
          p_per100_ranked — p_per100 where total_ishots >= min_attempts, else NaN. Rank column.
    """
    pts = (points_df.groupby("playerId")["points"].sum()
           if not points_df.empty else pd.Series(dtype=float))
    ish = (ishots_df.groupby("playerId")["ishots"].sum()
           if not ishots_df.empty else pd.Series(dtype=float))
    out = pd.DataFrame({"total_ishots": ish, "points": pts})
    out["total_ishots"] = out["total_ishots"].fillna(0)
    out["points"] = out["points"].fillna(0)
    denom = out["total_ishots"].where(out["total_ishots"] > 0)
    out["p_per100"] = out["points"] * 100 / denom
    out["p_per100_ranked"] = out["p_per100"].where(out["total_ishots"] >= min_attempts)
    return out[["total_ishots", "p_per100", "p_per100_ranked"]]


STARTS_COLUMNS = ["oz", "nz", "dz"]


def deployed_starts_totals(starts_df, games_df) -> pd.DataFrame:
    """Deployed starts (v3.9.0) summed per player over the games in `games_df`.

    Args:
        starts_df: per-(gameId, playerId) oz, nz, dz from starts_5v5, or None when
            league.db predates the table.
        games_df:  the (gameId, playerId) pairs the page's filters keep.

    Returns:
        Indexed by playerId: oz, nz, dz.
    """
    if starts_df is None or starts_df.empty:
        return pd.DataFrame(columns=STARTS_COLUMNS)
    kept = starts_df.merge(games_df[["gameId", "playerId"]].drop_duplicates(),
                           on=["gameId", "playerId"], how="inner")
    return kept.groupby("playerId")[STARTS_COLUMNS].sum()


# The position played (v3.10.0, D199). A league.db built before v3.10.0 has no
# fwd_seconds or def_seconds; its position is the listed one.
POSITION_COLUMNS = ("listed_position", "fwd_seconds", "def_seconds")


def season_positions(comp_df: pd.DataFrame) -> pd.Series:
    """Each player's season position over the rows given: the one with most of
    his 5v5 seconds. Without the seconds, or on a tie, the position of most of
    his games. Indexed by playerId."""
    by_games = comp_df.groupby("playerId")["position"].agg(lambda s: s.value_counts().idxmax())
    if not {"fwd_seconds", "def_seconds"} <= set(comp_df.columns):
        return by_games
    secs = comp_df.groupby("playerId")[["fwd_seconds", "def_seconds"]].sum()
    out = by_games.copy()
    out[secs["fwd_seconds"] > secs["def_seconds"]] = "F"
    out[secs["def_seconds"] > secs["fwd_seconds"]] = "D"
    return out


def position_note(position, listed, fwd_seconds, def_seconds) -> str:
    """For one game, "F 8:30 · D 3:54 (listed D)" when a skater played away from his
    listed position, else ""."""
    if listed is None or pd.isna(listed) or pd.isna(fwd_seconds) or pd.isna(def_seconds):
        return ""
    other = int(def_seconds) if listed == "F" else int(fwd_seconds)
    if position == listed and other == 0:
        return ""
    def mmss(s):
        return f"{int(s) // 60}:{int(s) % 60:02d}"
    parts = [f"F {mmss(fwd_seconds)}" if fwd_seconds else "", f"D {mmss(def_seconds)}" if def_seconds else ""]
    return " \u00b7 ".join(p for p in parts if p) + f" (listed {listed})"


def position_split(position, fwd_seconds, def_seconds) -> str:
    """A season's position with the share at the other, such as "D, 17% of 5v5 at F";
    just the position when he played no 5v5 second at the other."""
    total = (fwd_seconds or 0) + (def_seconds or 0)
    other, at_other = ("D", def_seconds) if position == "F" else ("F", fwd_seconds)
    if not total or not at_other:
        return position
    return f"{position}, {round(100 * at_other / total)}% of 5v5 at {other}"


DUAL_POSITION_SHARE = 0.10  # D204


def position_labels(comp_df: pd.DataFrame, positions: pd.Series) -> pd.Series:
    """The leaderboard's "Pos": the season position, or "D/F" or "F/D" (majority
    first) for a player with at least DUAL_POSITION_SHARE of his 5v5 seconds at
    the other position over the rows given (v3.10.0, D204). Indexed by playerId."""
    if not {"fwd_seconds", "def_seconds"} <= set(comp_df.columns):
        return positions
    secs = comp_df.groupby("playerId")[["fwd_seconds", "def_seconds"]].sum().reindex(positions.index)
    total = secs["fwd_seconds"] + secs["def_seconds"]
    at_other = secs["def_seconds"].where(positions == "F", secs["fwd_seconds"])
    dual = (total > 0) & (at_other >= DUAL_POSITION_SHARE * total)
    labels = positions.copy()
    labels[dual] = positions[dual].map({"F": "F/D", "D": "D/F"})
    return labels


def inner_fenwick_per60(onice_df: pd.DataFrame, toi_df: pd.DataFrame) -> pd.DataFrame:
    """On-ice inner Fenwick (v3.11.0, D207, D208): InF/60, InA/60, and InF%, with the
    same TOI denominator as corsi_per60, over the games that have on-ice rows.

    Args:
        onice_df: per-(gameId, playerId) with inf, ina.
        toi_df:   per-(gameId, playerId) with toi_seconds.

    Returns:
        Indexed by playerId: inf_per60, ina_per60, inf_pct (blank when no inner attempt).
    """
    if onice_df.empty or "inf" not in onice_df.columns:
        return pd.DataFrame(columns=["inf_per60", "ina_per60", "inf_pct"])
    covered = onice_df[["gameId", "playerId"]].drop_duplicates()
    toi = toi_df.merge(covered, on=["gameId", "playerId"], how="inner").groupby("playerId")["toi_seconds"].sum()
    sums = onice_df.groupby("playerId")[["inf", "ina"]].sum().join(toi.rename("toi"))
    denom = sums["toi"].where(sums["toi"] > 0)
    total = (sums["inf"] + sums["ina"]).where((sums["inf"] + sums["ina"]) > 0)
    return pd.DataFrame({
        "inf_per60": sums["inf"] * 3600 / denom,
        "ina_per60": sums["ina"] * 3600 / denom,
        "inf_pct":   sums["inf"] / total,
    })


def rank_min_games(comp_df: pd.DataFrame) -> int:
    """The games a player needs in the selected range to be ranked on the player page
    (v3.11.1): a third of the games a team played in it, rounded up, using the median
    team so one team's schedule doesn't set it. At least 1.

    Args:
        comp_df: competition rows for the range and filters, every team, with gameId and team.
    """
    if comp_df.empty:
        return 1
    team_games = comp_df.groupby("team")["gameId"].nunique()
    return max(1, int(-(-float(team_games.median()) // 3)))
