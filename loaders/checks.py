from pathlib import Path

import pandas as pd
from sqlalchemy import text

from loaders.Cleaning import clean
from loaders.db import get_engine
from loaders.load_afl import RAW_DIR

TABLES = ["clubs", "players", "player_aliases", "matches", "player_match_stats"]


def csv_paths():
    return sorted(RAW_DIR.glob("*/*.csv"))


def expected_counts(paths=None):
    """Row counts the database should hold, computed from the cleaned CSVs.

    The CSVs are the source of truth, so this keeps working as seasons are added.
    """
    paths = paths if paths is not None else csv_paths()
    df = pd.concat([clean(pd.read_csv(p)) for p in paths], ignore_index=True)
    players = df["player.playerId"].nunique()
    return {
        "clubs": df["team.name"].nunique(),
        "players": players,
        "player_aliases": players,          # one alias per player for a single source
        "matches": df["providerId"].nunique(),
        "player_match_stats": len(df),
    }


def db_counts():
    with get_engine().connect() as conn:
        return {t: conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one()
                for t in TABLES}


def bad_disposal_rows():
    """Rows where kicks + handballs != disposals (should be none)."""
    with get_engine().connect() as conn:
        return conn.execute(text(
            "SELECT COUNT(*) FROM player_match_stats WHERE kicks + handballs <> disposals"
        )).scalar_one()