# Inner Fenwick: pre-registration

**Created:** 2026-12-28 21:35

Written and committed before any result of the test below is computed. oiler named the stat and asked for the study on 2026-12-28.

## The question

Does a team's 5v5 **inner Fenwick share**, its share of the unblocked shot attempts taken at or below the top of the faceoff circles, predict its future 5v5 goal share better than its Corsi share or its Fenwick share?

## Definitions

All at situation `1551` only, as every 5v5 stat in the project. Regular season.

- **Attempt:** a `goal`, `shot-on-goal`, `missed-shot`, or `blocked-shot` event.
- **Unblocked attempt:** an attempt that isn't `blocked-shot`. Blocked shots record where the block happened and name the blocking team, not where the shot was taken, so inner Fenwick leaves them out.
- **Inner:** an unblocked attempt with zone code `O` and `|xCoord| >= 54`, at or below the top of the circles. The faceoff dots are 69 feet from center and the circles' radius is 15 feet. Attempts from behind the goal line count.
- **CF%, FF%, inner FF%, GF%:** for, over for plus against, per team, over the games in a sample: all attempts, unblocked attempts, inner attempts, and goals.

## Data

- Seasons 2021-22 through 2025-26, the five complete seasons, from the raw play files (`data/<season>/plays/`). 32 teams a season: 160 team-seasons. 2026-27 is held out until the season ends, for a confirmation run.
- One row per attempt, built by `research/inner_fenwick/build_attempts.py` into `data/generated/inner_fenwick/attempts.csv`.

## The test

- **Primary, odd and even games:** for each team-season, number its games in date order. Each metric is computed on the odd-numbered games and correlated (Pearson r) with GF% in the even-numbered games, and the reverse; the two r values are averaged. Pooled over the 160 team-seasons.
- **Secondary, first half to second half:** each metric on a team's first 41 games, GF% on its last 41.
- **Reliability:** each metric's own odd-to-even correlation, to show how much of its signal is repeatable.
- **Uncertainty:** 95% intervals from 5,000 bootstrap resamples of team-seasons, for each r and for each difference (inner FF% minus CF%, inner FF% minus FF%), resampling team-seasons with both halves together.

## The rule

- **Passes** if its odd-even r with future GF% is above both CF%'s and FF%'s, and the bootstrap interval of each difference is above 0.
- **Promising** if both point estimates are above but an interval includes 0: then the 2026-27 confirmation run and the arena adjustment below decide.
- **Fails** otherwise. A fail is reported as a result, not reworked.

## Sensitivity checks, reported but not deciding

- **Arena adjustment:** each arena's `|xCoord|` distribution for unblocked offensive-zone attempts is mapped onto the other arenas' pooled distribution (the quantile mapping of `research/goalies/rink_adjust.py`, applied to `|x|` instead of distance), fit on all five seasons, and inner is re-classified on the adjusted value.
- **The line:** inner at `|x| >= 49` and `|x| >= 59`, five feet either side.
- **Inner share:** each team's inner attempts as a share of its own unblocked attempts, for and against, as a measure of shot quality apart from volume.

## Known limits

- Recorded locations carry scorer bias by arena, which the sensitivity check addresses only for the inner line, and tips are recorded where the league plots them, not necessarily where the puck was redirected.
- No score adjustment: teams that lead shoot less. The three metrics share this, so it shouldn't favor one, but it lowers every r.
- 160 team-seasons is a small sample for telling apart correlations near each other; "promising" is the likely outcome if the differences are small.
