from pathlib import Path

import pytest
from sqlalchemy import text

from loaders.db import get_engine
from loaders.load_afl import load

CSV = Path("data/raw/fitzroy/2024/afl_stats_2024.csv")
TABLES = ["clubs", "players", "player_aliases", "matches", "player_match_stats"]


def counts(conn):
    return {t: conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one() for t in TABLES}


# Raw data is gitignored, so on a fresh clone (or CI) the file won't exist.
@pytest.mark.skipif(not CSV.exists(), reason="raw data file not present")
def test_loading_twice_changes_nothing():
    load(CSV)
    with get_engine().connect() as conn:
        first = counts(conn)
    load(CSV)
    with get_engine().connect() as conn:
        second = counts(conn)
    assert first == second