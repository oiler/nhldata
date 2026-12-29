# Inner Fenwick: the confirmation run, fixed in advance

**Created:** 2026-12-28 21:46

Written before any 2026-27 result is computed, after the five-season test (`2026-12-28-inner-fenwick-report.md`) and its exploratory width variants. D207.

## What it tests

- **Primary definition, between the dots:** an unblocked 5v5 (`1551`) attempt with zone code `O`, `|xCoord| >= 54`, and `|yCoord| <= 22`.
- **Secondary, the pre-registered definition:** the same without the width limit.
- **Data:** the 2026-27 regular season only, all 32 teams, once it ends (April 2027). Nothing from the five earlier seasons is re-fit or re-chosen.
- **Method:** the pre-registration's, unchanged: odd and even games deciding, first half to second half reported, 5,000 bootstrap resamples of team-seasons, the same seed.

## What counts as confirming

- **Confirms** if the primary definition's odd-even r with future GF% is above FF%'s and CF%'s in 2026-27, and, pooled with the five earlier seasons (192 team-seasons), the interval of its edge over FF% is above 0.
- **Weakens** if it's above FF% in 2026-27 but the pooled interval includes 0: the stat stays labeled experimental.
- **Fails** if it's not above FF% in 2026-27: the stat leaves the site or is relabeled, and the report says so.
- 32 team-seasons alone can't tell correlations 0.08 apart, so the 2026-27 result decides direction and the pooled result decides the interval. Pooling reuses the seasons the definition was chosen on; the report states that.

## The run

`build_attempts.py` with `"2026"` added to `SEASONS`, then `analyze.py` and `explore_width.py` restricted to 2026 for the single-season result, and over all six seasons for the pooled one. The scripts change only to add the season filter, in a commit before the run.
