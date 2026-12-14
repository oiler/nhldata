# NHL play files

Play-by-play, second-by-second on-ice timelines, and game rosters for NHL regular-season games, one set of Parquet files per season. They're built each morning by the pipeline behind [app.nhldata.org](https://app.nhldata.org), whose `/plays` page reads them.

The source is the NHL's public game data. This project isn't affiliated with or endorsed by the NHL. The files are a derived, simplified form of that data, and they can lag or differ from NHL.com when the NHL corrects a game after it's played.

There's no stability promise: columns, paths, and seasons can change.

## Finding the files

`manifest.json` names the current set. Every file is at `sets/<set_id>/<season>/<file>`, where `<season>` is the season's start year, such as `2026` for 2026-27. A set's files never change once published; a new set replaces the manifest each morning, and the three newest sets are kept.

For example, with DuckDB:

```sql
SELECT * FROM read_parquet('https://nhl-play-data.t3.tigrisblob.io/sets/<set_id>/2026/plays.parquet')
WHERE game_id = 2026020427;
```

## The files

Every file is sorted by `game_id`. Player IDs are the NHL's.

### plays.parquet

One row per event, in the order the NHL lists them (`sort_order`).

- `game_id`, `event_id`, `sort_order`, `period`, `period_type` (`REG`, `OT`, `SO`).
- `seconds_into_period`, and `time_in_period` as the NHL writes it ("MM:SS").
- `situation_code`: four digits, `[away goalie][away skaters][home skaters][home goalie]`. `1551` is five on five with both goalies in.
- `event_type`: the NHL's event name, such as `goal`, `shot-on-goal`, `faceoff`, `hit`, `penalty`.
- `team_id`, `team_abbrev`: the team the event belongs to.
- `x`, `y`, `zone`, `shot_type`, `reason`, `secondary_reason`.
- `penalty_type`, `penalty_severity` (`MIN`, `MAJ`, ...), `penalty_minutes`.
- `away_score`, `home_score`, `away_sog`, `home_sog`, `home_defending_side`: as the NHL records them on the event, where it does.
- The players: `shooting_player_id`, `scoring_player_id`, `assist1_player_id`, `assist2_player_id`, `goalie_in_net_id`, `hitting_player_id`, `hittee_player_id`, `blocking_player_id`, `winning_player_id`, `losing_player_id`, `committed_by_player_id`, `drawn_by_player_id`, `served_by_player_id`, `player_id`.

### timelines.parquet

One row per second of play.

- `game_id`, `period`, `seconds_into_period`, `seconds_elapsed_game`.
- `situation_code` and `strength` (such as `5v5`) for that second.
- `away_goalie_id`, `home_goalie_id`: empty when a team's net is empty.
- `away_skater_ids`, `home_skater_ids`: the skaters on the ice, as player IDs joined by `|`, such as `8477493|8477495|8477933`; `away_skater_count`, `home_skater_count`. In DuckDB, `string_split(away_skater_ids, '|')` makes a list.

When players change at a given second, the departing player counts for that second and the arriving player from the next.

To see who was on the ice for an event, join on `game_id`, `period`, and `seconds_into_period`.

### rosters.parquet

One row per player per game: `game_id`, `team_id`, `team_abbrev`, `player_id`, `first_name`, `last_name`, `sweater_number`, `position`.

## More

The project's definitions of its stats and terms: [GLOSSARY.md](https://github.com/oiler/nhldata/blob/master/GLOSSARY.md).
