# Glossary

> **Convention:** All metrics are computed at 5v5 unless otherwise noted. Any stat name ending in `/a60` (e.g., `SB/a60`) is computed across all-situation ice time (5v5, PP, PK, OT combined).

## wPPI+ (individual skater)

**wPPI** (weighted PPI) is a player's average per-game build contribution, scaled by how much ice time they receive:

```
wPPI = mean over games of (PPI+ × toi_seconds)
```

Each second a player is on ice, their PPI+ accumulates. A player at 100 PPI+ playing average minutes scores exactly the league mean.

**wPPI+** normalizes wPPI to the league average:

```
wPPI+ = wPPI / league_mean(wPPI) × 100
```

The league mean is computed from all eligible skaters (GP >= 5) using full-season data and is recalculated each time the database is rebuilt. It does not shift when the date filter is changed — a player's wPPI+ of 110 always means 10% above the full-season league average, regardless of the selected date range.

**Example — Connor McDavid (2025-26):**

McDavid has a PPI+ of 97.3 — slightly below average build. But he averages 1,057 seconds of 5v5 ice time per game (~17:37), well above league average.

```
wPPI  = 97.3 × 1,057 = 102,873
wPPI+ = 102,873 / 79,548 × 100 = 129.3
```

Despite being a lighter player, his heavy deployment pushes his wPPI+ to 129.3 — 29% above the league average. A big physical player playing fourth-line minutes would score well below 100.

---

## wPPI+ (team)

Team wPPI+ uses the same raw ingredient — `PPI+ × toi_seconds` — aggregated at the team level:

```
team wPPI = mean over games of sum(PPI+ × toi_seconds) for all skaters on the team
team wPPI+ = team wPPI / league_mean_team_wPPI × 100
```

`league_mean_team_wPPI` is the mean of all 32 teams' wPPI values, computed from the full season and stored in the database at build time. Like the individual version, this denominator is fixed — the date and home/away filters change which games are included in the numerator, but the baseline stays constant.

This avoids double-counting deployment: individual wPPI+ already accounts for how much a player is used, so the team formula goes back to the raw score rather than averaging player wPPI+ values weighted by TOI again.

**Example — Edmonton Oilers (2025-26):**

```
team wPPI  = mean over games of sum(PPI+ × toi_seconds) = 1,519,486
league mean = 1,493,937
team wPPI+ = 1,519,486 / 1,493,937 × 100 = 101.7
```

EDM sits just above league average at 101.7 — the metric captures the net effect of each skater's build and how heavily they're deployed.

---

## SB/a60 (Speed Bursts per all-situation 60)

**SB/a60** counts a player's NHL EDGE skating bursts above 20 mph, normalized per 60 minutes of all-situation ice time:

```
SB/a60 = bursts_over_20 × 3600 / total_toi_seconds
```

A "burst" is recorded by the NHL EDGE tracking system whenever a player crosses the 20 mph threshold during a shift. The denominator is **total TOI** (all strengths: 5v5, PP, PK, OT), not 5v5 only, because the NHL EDGE API publishes burst counts only as a season aggregate without strength splits. Pairing season-total bursts with full-season all-situation TOI gives the most defensible per-60 rate for a player's skating-explosiveness *attribute*.

**Example — Connor McDavid (2025-26):**

McDavid recorded 681 bursts over 113,088 seconds of all-situation ice time:

```
SB/a60 = 681 × 3600 / 113,088 = 21.68
```

Among 2025-26 skaters with at least 500 minutes, forwards had a median of 5.18 (middle half 3.2–7.6, top 10% above 10.7) and defensemen a median of 1.66 (middle half 1.1–2.6, top 10% above 3.5). Small-sample call-ups can post very high SB/a60 values from short stints — interpret with care for players below ~500 minutes of TOI.

**Why this metric is filter-stable:** unlike most columns on the skaters leaderboard, SB/a60 is computed from season totals. When the page is date-filtered, the rest of the row updates but this column continues to reflect the player's full-season skating attribute.

---

## Lines and pairs (Together, Stretches, CF, CA, CF%, CF/60, CA/60)

The game page lists every 5v5 forward trio and defense pair that played together in the game (v3.7.0). Only situation `1551` counts: both goalies in, five skaters a side.

- **Which units are listed:** a trio or pair that played at least one unbroken stretch of 20 seconds together. A stretch ends when the unit breaks up, play leaves `1551`, or the period ends. Most shorter units meet only during line changes. Because they aren't listed, the listed units' attempts and deployed starts can add up to less than the team's: in game 2026020578, TBL's listed pairs hold all 12 of its DZ starts and its listed trios 8.
- **Four forwards or three defensemen:** a second with four forwards on the ice counts for each of the four trios among them, and three defensemen for each of the three pairs, as the line numbers do.
- **Together:** the unit's 5v5 seconds together, as `MM:SS`. **Stretches:** how many separate stretches made up that time.
- **CF and CA:** 5v5 shot attempts (goals, shots on goal, missed shots, and blocked shots) for and against while every member was on the ice. An attempt is credited to the skaters the timeline has on the ice at its second, as each player's on-ice numbers are.

```
CF%   = CF / (CF + CA)
CF/60 = CF × 3600 / seconds together
CA/60 = CA × 3600 / seconds together
```

CF/60 and CA/60 are left blank under 2:00 together, and CF% when there were no attempts.

## Position played

The position a skater played, forward or defense, on each shift (v3.10.0). The roster lists one position per skater, but a coach can play a defenseman at forward or the reverse, for a game or for some shifts. At 5v5 a team puts out three forwards and two defensemen, so the lineups show who played where.

- **A shift:** a skater's unbroken stretch on the ice within a period.
- **The rule:** a shift counts at the other position when at least 75% of its 5v5 seconds have his side lined up as if he played it (three defensemen counting him, for a listed defenseman; one or none, for a listed forward), or when a listed defenseman took a faceoff in it. He counts as out of position in a game only with at least 2:00 of 5v5 time in such shifts. When two teammates both look out of position, the one who does so for more of his time goes first, and the other is checked again.
- **Game position:** the position with most of his 5v5 seconds in the game. His line or pair number and deployment score are at that position. Lines and pairs and the competition he faced follow the position on each shift.
- **Season position:** the position with most of his 5v5 seconds over the games selected.
- It reads 5v5 lineups, not what the team calls the position, and doesn't tell center from wing or left from right defense. It covers every season the site shows, from 2023-24.

## Inner Fenwick (InF, InA, InF%), experimental

Unblocked 5v5 shot attempts from between the faceoff dots, at or below the top of the circles, while a skater is on the ice (v3.11.0). Experimental until the 2026-27 season confirms it (`research/inner_fenwick/docs/`).

- **Which attempts:** goals, shots on goal, and missed shots at situation `1551`, from the shooting team's offensive zone, with `|x| >= 54` and `|y| <= 22` on the NHL's coordinates: the top of the circles is 54 feet from the center line, and the dots are 22 feet from the middle of the ice. Blocked shots are left out, because the play-by-play records where they were blocked.
- **InF and InA:** those attempts by his team and by the other team while he's on the ice, as each player's CF and CA are credited. The player's game log and the game page show each game's counts, for skaters and for lines and pairs (while every member is on the ice).
- **InF/60 and InA/60:** per 60 minutes of his 5v5 time, with the same denominator as CF/60. **InF%:** InF / (InF + InA).
- **Why it's there:** over 2021-22 through 2025-26, a team's share of these attempts predicted its 5v5 goal share in its other games better than its Corsi or Fenwick share did (r 0.656 against 0.576 for Fenwick, 160 team-seasons). The definition was chosen after a first test, so 2026-27 confirms it.
- **For a skater it's noisier:** a skater-season has about a third as many inner attempts as Corsi events, and his InF% repeats from odd to even games at r 0.43 against 0.65 for his CF% (2025-26, skaters with 200 minutes or more).
- **Locations** are recorded by each arena's scorers, who differ slightly; at team level an arena adjustment changed nothing.

## Deployed starts (OZ, NZ, DZ)

The 5v5 faceoffs a skater was on the ice for, counted by zone from his team's side: offensive (OZ), neutral (NZ), and defensive (DZ) (v3.9.0). Only situation `1551` counts, in both the play-by-play and the timeline at the faceoff's second.

- **After an icing:** the faceoff doesn't count for the team that iced, the one in its own zone. NHL Rule 81.1 keeps that team from changing players before the faceoff, so the coach didn't choose who's on the ice. The other team can change, and counts it as an OZ start.
- **Counted:** every other 5v5 faceoff, including those at a period's start and after a goal, which are NZ starts.
- **Why the name:** other sites' zone starts count every faceoff, icings included, so their numbers differ. Deployed starts count only the faceoffs where a coach chose the players.
- **Not modeled:** the rule's exceptions. The team that iced may still replace an injured player or a goalie pulled for an extra attacker, and a penalty makes the faceoff something other than 5v5.
- **Where:** each game page's skater tables and lines and pairs, the player page's summary and game log, and the skaters leaderboard, all for the games the page's filters keep.

