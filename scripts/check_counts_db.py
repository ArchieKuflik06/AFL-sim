# sanity check that the counts of rows in the database match the counts in the CSV file.
import pandas as pd
from sqlalchemy import text
from loaders.db import get_engine
from loaders.Cleaning import clean

df = clean(pd.read_csv("data/raw/fitzroy/2024/afl_stats_2024.csv"))
expected = {
    "clubs": df["team.name"].nunique(),
    "matches": df["providerId"].nunique(),
    "players": df["player.playerId"].nunique(),
    "player_match_stats": len(df),
}
with get_engine().connect() as conn:
    for table, want in expected.items():
        got = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
        print(f"{table}: db={got} csv={want} {'OK' if got == want else 'MISMATCH'}")