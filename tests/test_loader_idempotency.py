from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import text

from loaders.db import get_engine
from loaders.load_afl import load, load_many, RAW_DIR

CSVS = sorted(RAW_DIR.glob("*/*.csv"))
TABLES = ["clubs", "players", "player_aliases", "matches", "player_match_stats"]

# Raw data is gitignored, so a fresh clone has no files; skip instead of failing.
needs_data = pytest.mark.skipif(not CSVS, reason="no raw data files present")


def counts():
    with get_engine().connect() as conn:
        return {t: conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one()
                for t in TABLES}


@needs_data
def test_loading_all_seasons_twice_changes_nothing():
    assert load_many([str(p) for p in CSVS]) == []   # no failures
    first = counts()
    assert load_many([str(p) for p in CSVS]) == []
    assert counts() == first


@needs_data
def test_reload_overwrites_changed_values(tmp_path):
    src = CSVS[0]
    df = pd.read_csv(src)
    # Pick a row that survives clean(): a player who actually played.
    row = df[df["timeOnGroundPercentage"] > 0].iloc[0]
    match_id, player_id = row["providerId"], row["player.playerId"]

    # Keep the season folder name so any year guard still passes.
    season_dir = tmp_path / src.parent.name
    season_dir.mkdir()
    changed = season_dir / src.name
    df.loc[(df["providerId"] == match_id) & (df["player.playerId"] == player_id),
           "kicks"] = 999
    df.to_csv(changed, index=False)

    load(str(changed))

    with get_engine().connect() as conn:
        kicks = conn.execute(text("""
            SELECT s.kicks FROM player_match_stats s
            JOIN matches m ON m.id = s.match_id
            JOIN player_aliases a ON a.player_id = s.player_id
            WHERE m.source_match_id = :m AND a.source_player_id = :p
        """), {"m": match_id, "p": player_id}).scalar_one()
    assert kicks == 999

    load(str(src))   # restore the real value so the dev database isn't left corrupted