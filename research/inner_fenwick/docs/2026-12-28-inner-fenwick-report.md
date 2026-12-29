# Inner Fenwick: report

**Created:** 2026-12-28 22:10

The test in `2026-12-28-inner-fenwick-preregistration.md`, run as written, on 609,735 5v5 shot attempts in 6,560 regular-season games, 2021-22 through 2025-26: 160 team-seasons. 65.9% of unblocked attempts are inner.

## Verdict: promising

Under the pre-registered rule, inner FF% is **promising**: in the deciding odd-even test it predicts future 5v5 goal share better than CF% and FF%, and its edge over CF% is clear, but its edge over FF% has an interval that includes 0. The rule hands the decision to the 2026-27 confirmation run, and the arena adjustment, the other tie-breaker, changes nothing.

## Results

Pearson r with 5v5 GF% in the other games, with 95% bootstrap intervals (5,000 resamples of team-seasons).

| Test | CF% | FF% | Inner FF% | Inner minus CF | Inner minus FF |
|---|---|---|---|---|---|
| Odd and even games (deciding) | 0.521 [0.425, 0.606] | 0.576 [0.491, 0.654] | 0.599 [0.511, 0.675] | +0.078 [0.028, 0.126] | +0.023 [−0.008, 0.050] |
| First 41 to last 41 games | 0.446 [0.333, 0.549] | 0.506 [0.398, 0.599] | 0.559 [0.448, 0.652] | +0.113 [0.044, 0.183] | +0.053 [0.012, 0.092] |

- **Reliability** (each metric's own odd-to-even r): CF% 0.787, FF% 0.880, inner FF% 0.865. Inner FF% is nearly as repeatable as FF% on two-thirds of its attempts.
- **First half to second half** passes the rule outright; it's reported but doesn't decide.

## Sensitivity checks

- **Arena adjustment** (each arena's `|x|` mapped onto the other arenas'): odd-even inner FF% 0.599, inner minus FF +0.024 [−0.007, 0.051]. Rink bias doesn't explain the result or hide one; it's about a point of inner share at most, and it largely cancels in a share of for and against.
- **The line, five feet either side:** at `|x| >= 49`, odd-even r 0.592, minus FF +0.016 [−0.011, 0.042]; at `|x| >= 59`, 0.604, minus FF +0.029 [−0.005, 0.060]. A tighter line does slightly better; none changes the verdict.
- **Inner share, quality apart from volume:** the share of a team's own unblocked attempts that are inner barely predicts its future GF% (r 0.065 [−0.064, 0.190]); the share it allows predicts a little, and in the expected direction (−0.151 [−0.279, −0.021]). So inner FF% works mostly as a volume stat that drops the low-value attempts, not as a separate measure of shot quality.

## What it means

- Dropping attempts from above the circles, and blocked shots, removes noise: inner FF% beats CF% by about 0.08 to 0.11 in r, about what FF% gains over CF% by dropping blocks alone. Most of that gain is FF%'s already; inner FF% adds about 0.02 to 0.05 more.
- The edge over FF% is consistent in direction across both splits, the arena adjustment, and both alternative lines, but it's small next to the sampling error of 160 team-seasons.

## Exploratory: inner narrowed by width (added 2026-12-28)

oiler asked, after seeing the result above, to leave out attempts wider than the faceoff circles. Because the variants were chosen after the primary result, they can't change its verdict and they can only suggest: the 2026-27 run has to confirm whichever definition goes forward. `research/inner_fenwick/explore_width.py`, same test, same seed.

- **Circles:** inner and `|y| <= 37`, inside the circles' outer edge (centers 22 feet from the middle of the ice, radius 15). 64.2% of unblocked attempts; it removes 2.6% of inner attempts and 58 of 24,077 inner goals.
- **Dots:** inner and `|y| <= 22`, between the faceoff dots. 51.3% of unblocked attempts; it removes 22% of inner attempts and keeps 94% of inner goals.

| Variant | Odd-even r | Minus CF | Minus FF | First half to second, minus FF | Reliability |
|---|---|---|---|---|---|
| Inner, pre-registered | 0.599 | +0.078 [0.028, 0.126] | +0.023 [−0.008, 0.050] | +0.053 [0.012, 0.092] | 0.865 |
| Circles | 0.615 | +0.094 [0.044, 0.143] | +0.039 [0.007, 0.066] | +0.069 [0.029, 0.109] | 0.866 |
| Dots | 0.656 | +0.135 [0.082, 0.191] | +0.080 [0.041, 0.120] | +0.106 [0.051, 0.163] | 0.842 |

- Both variants would pass the pre-registered rule in both splits, and the dots variant by a wide margin: dropping the wide attempts removes more noise than it removes signal, and its reliability barely falls on half the attempts.
- The circles variant's gain from a 2.6% cut is larger than such a small cut would usually make, which is a reason to trust it less than the dots variant, whose gain grows with how much it removes.
- Not tried: narrower still, or a curved slot. Each further variant tried on the same five seasons weakens what any one result means, so the next step is to fix one definition for the confirmation run, not to search more.

## Next

- **The confirmation run:** 2026-27, when the season ends in April 2027 (`build_attempts.py` with 2026 added to `SEASONS`, then `analyze.py` and `explore_width.py`). That's 32 more team-seasons, too few alone; the pre-registration's rule treats it as the tie-breaker the "promising" verdict asks for. The definition it confirms, the pre-registered one or a narrowed one, should be fixed in writing before that run.
- **Before any page shows it:** a skater-level version (on-ice inner FF% for and against, from the timelines, as `onice_5v5` is built) would need its own test, since a skater's sample is far smaller than a team's.
- The roadmap decision stays oiler's: wait for the confirmation run, or add inner FF% to the team pages now as a labeled experimental stat.

## Files

- `research/inner_fenwick/build_attempts.py`, `analyze.py`, and their tests in `research/inner_fenwick/tests/`.
- `data/generated/inner_fenwick/attempts.csv` and `results.json` (gitignored; rebuilt by the two scripts in about a minute).
