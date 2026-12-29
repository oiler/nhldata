"""The pre-registered test: does inner FF% predict future 5v5 GF% better than CF% or FF%?

research/inner_fenwick/docs/2026-12-28-inner-fenwick-preregistration.md is the design.

Usage: python research/inner_fenwick/analyze.py
Reads data/generated/inner_fenwick/attempts.csv; writes results.json beside it.
"""

import json

import numpy as np
import pandas as pd

from pipeline.paths import data_dir
from research.inner_fenwick.build_attempts import INNER_LINE

BOOTSTRAPS = 5000
SEED = 20261228
QUANTILES = np.linspace(0.01, 0.99, 99)
METRICS = ("cf", "ff", "if")


def team_games(attempts: pd.DataFrame, inner: pd.Series) -> pd.DataFrame:
    """Per team-game for and against counts: c (all attempts), f (unblocked), i (inner), g (goals)."""
    a = attempts.assign(c=1, f=(~attempts["blocked"]).astype(int), i=inner.astype(int),
                        g=(attempts["type"] == "goal").astype(int))
    keys = ["season", "gameId", "gameDate"]
    made = a.groupby(keys + ["team"])[["c", "f", "i", "g"]].sum()
    allowed = a.groupby(keys + ["opponent"])[["c", "f", "i", "g"]].sum()
    allowed.index = allowed.index.set_names(keys + ["team"])
    out = made.add_suffix("_for").join(allowed.add_suffix("_against"), how="outer").fillna(0).reset_index()
    # number each team's games in date order within its season
    out = out.sort_values(["season", "team", "gameDate", "gameId"])
    out["n"] = out.groupby(["season", "team"]).cumcount() + 1
    return out


def shares(games: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    """Per team-season: cf, ff, if, gf shares over the games in `mask`."""
    s = games[mask].groupby(["season", "team"])[
        [f"{k}_{side}" for k in "cfig" for side in ("for", "against")]].sum()
    out = pd.DataFrame(index=s.index)
    for k, name in (("c", "cf"), ("f", "ff"), ("i", "if"), ("g", "gf")):
        out[name] = s[f"{k}_for"] / (s[f"{k}_for"] + s[f"{k}_against"])
    out["if_share_for"] = s["i_for"] / s["f_for"]
    out["if_share_against"] = s["i_against"] / s["f_against"]
    return out


def _r(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.corrcoef(x, y)[0, 1])


def predictive(first: pd.DataFrame, second: pd.DataFrame, metrics, symmetric: bool, rng) -> dict:
    """Pearson r of each metric in `first` with GF% in `second` (averaged with the reverse when
    `symmetric`), each metric's reliability (its own first-second r), and bootstrap 95% intervals
    for each r and for inner FF% minus CF% and minus FF%."""
    first, second = first.align(second, join="inner", axis=0)
    n = len(first)
    idx_all = np.arange(n)
    samples = [idx_all] + [rng.integers(0, n, n) for _ in range(BOOTSTRAPS)]
    est = {m: [] for m in metrics}
    rel = {m: [] for m in metrics}
    for idx in samples:
        f, s = first.iloc[idx], second.iloc[idx]
        for m in metrics:
            r = _r(f[m].to_numpy(), s["gf"].to_numpy())
            if symmetric:
                r = (r + _r(s[m].to_numpy(), f["gf"].to_numpy())) / 2
            est[m].append(r)
            rel[m].append(_r(f[m].to_numpy(), s[m].to_numpy()))

    def summary(values):
        v = np.array(values)
        lo, hi = np.percentile(v[1:], [2.5, 97.5])
        return {"r": round(float(v[0]), 3), "lo": round(float(lo), 3), "hi": round(float(hi), 3)}

    out = {"n": n, "predicts_gf": {m: summary(est[m]) for m in metrics},
           "reliability": {m: summary(rel[m]) for m in metrics}}
    if "if" in metrics:
        out["difference"] = {f"if_minus_{m}": summary(np.array(est["if"]) - np.array(est[m]))
                             for m in metrics if m != "if"}
    return out


def verdict(result: dict) -> str:
    p = result["predicts_gf"]
    d = result["difference"]
    above = p["if"]["r"] > p["cf"]["r"] and p["if"]["r"] > p["ff"]["r"]
    clear = d["if_minus_cf"]["lo"] > 0 and d["if_minus_ff"]["lo"] > 0
    return "passes" if above and clear else "promising" if above else "fails"


def arena_adjusted_abs_x(attempts: pd.DataFrame) -> pd.Series:
    """|x| of unblocked offensive-zone attempts, each arena's distribution mapped onto the other
    arenas' pooled one (leave-one-out quantile mapping, as research/goalies/rink_adjust.py does for
    distance). Other attempts keep their |x|."""
    ax = attempts["x"].abs().astype(float)
    out = ax.copy()
    eligible = (~attempts["blocked"]) & (attempts["zone"] == "O") & ax.notna()
    for arena in sorted(attempts.loc[eligible, "home"].unique()):
        here = eligible & (attempts["home"] == arena)
        elsewhere = eligible & (attempts["home"] != arena)
        a_q = np.quantile(ax[here], QUANTILES)
        r_q = np.quantile(ax[elsewhere], QUANTILES)
        out.loc[here] = np.interp(ax[here], a_q, r_q)
    return out


def run(attempts: pd.DataFrame, inner: pd.Series, rng) -> dict:
    games = team_games(attempts, inner)
    odd, even = shares(games, games["n"] % 2 == 1), shares(games, games["n"] % 2 == 0)
    first, second = shares(games, games["n"] <= 41), shares(games, games["n"] > 41)
    out = {"odd_even": predictive(odd, even, METRICS, True, rng),
           "first_second": predictive(first, second, METRICS, False, rng)}
    out["odd_even"]["verdict"] = verdict(out["odd_even"])
    out["first_second"]["verdict"] = verdict(out["first_second"])
    return out


def main() -> None:
    target = data_dir() / "generated" / "inner_fenwick"
    attempts = pd.read_csv(target / "attempts.csv")
    unblocked_o = (~attempts["blocked"]) & (attempts["zone"] == "O")
    ax = attempts["x"].abs()
    results = {"attempts": len(attempts), "games": int(attempts["gameId"].nunique()),
               "inner_share_of_unblocked": round(float((unblocked_o & (ax >= INNER_LINE)).sum()
                                                        / (~attempts["blocked"]).sum()), 4)}
    rng = np.random.default_rng(SEED)
    results["primary"] = run(attempts, unblocked_o & (ax >= INNER_LINE), rng)
    adj = arena_adjusted_abs_x(attempts)
    results["arena_adjusted"] = run(attempts, unblocked_o & (adj >= INNER_LINE), rng)
    for line in (49, 59):
        results[f"line_{line}"] = run(attempts, unblocked_o & (ax >= line), rng)
    # inner share of a team's own unblocked attempts, for and against, predicting future GF%
    games = team_games(attempts, unblocked_o & (ax >= INNER_LINE))
    odd, even = shares(games, games["n"] % 2 == 1), shares(games, games["n"] % 2 == 0)
    results["inner_share"] = predictive(odd, even, ("if_share_for", "if_share_against", "ff"), True, rng)
    (target / "results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
