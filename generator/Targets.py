from sqlalchemy import text

from loaders.Db import get_engine

STATS = ["kicks", "handballs", "marks", "goals", "behinds"]

PLAYERS_SQL = text("""SELECT p.full_name, p.id AS player_id, c.name AS club, s.kicks, s.handballs, s.marks, s.goals, s.behinds, s.time_on_ground_pct, s.jumper_number, s.position
FROM player_match_stats s
JOIN matches m ON m.id = s.match_id
JOIN players p ON p.id = s.player_id
JOIN clubs   c ON c.id = s.club_id
WHERE m.source = 'afl' AND m.source_match_id = :id
ORDER BY c.name, p.full_name""")

MATCH_SQL = text("""SELECT m.source_match_id, m.round, m.venue,
       hc.name AS home, ac.name AS away
FROM matches m
JOIN clubs hc ON hc.id = m.home_club_id
JOIN clubs ac ON ac.id = m.away_club_id

WHERE m.source = 'afl' AND m.source_match_id = :id""")


def get_match_targets(source_match_id: str) -> dict:
    '''get a match and its players from the database for a given source_match_id
    and transform it into a dictionary suitable for generating a target file to compare to after running the simulation'''
    with get_engine().connect() as conn:
        match = conn.execute(MATCH_SQL, {"id": source_match_id}).mappings().first()
        if match is None:
            raise ValueError(f"no match {source_match_id!r} in the database")
        rows = conn.execute(PLAYERS_SQL, {"id": source_match_id}).mappings().all()

    teams = {}
    for r in rows:
        if r["club"] not in teams:
            teams[r["club"]] = {"players": []}
        player = {
            "name": r["full_name"],
            "player_id": r["player_id"],
            "time_on_ground_pct": r["time_on_ground_pct"],
            **{stat: r[stat] for stat in STATS},
        }
        teams[r["club"]]["players"].append(player)

    return {"match": dict(match), "teams": teams}


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(get_match_targets(sys.argv[1]), indent=2, default=str))