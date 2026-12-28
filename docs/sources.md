Rows with 0 percent TOG are players snamed but did not play, they are exlcuded from player_match_stats. Need to be mindful when going into older stats tho as these rules may need to differ
## Data assumptions (verified 2024-2026)
- kicks >= goals + behinds for every player-match row (0 violations), so plain kicks = kicks - goals - behinds.
- Full names are unique within each match (0 duplicates), so name-keyed rosters are safe.