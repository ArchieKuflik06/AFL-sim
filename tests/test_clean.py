import numpy as np
import pandas as pd

from loaders.Cleaning import clean


def make_rows():
    return pd.DataFrame({
        "status": ["CONCLUDED", "CONCLUDED", "LIVE"],
        "timeOnGroundPercentage": [80, 0, 50],       # row 1: never played, row 2: unfinished
        "goals": [2, 0, 1],
        "contestedPossessions": [7, 0, 3],
        "extendedStats.effectiveDisposals": [np.nan, 0, 4],
    })


def test_drops_unfinished_matches_and_players_who_never_played():
    out = clean(make_rows())
    assert len(out) == 1
    assert out.iloc[0]["goals"] == 2


def test_renames_columns_to_table_names():
    out = clean(make_rows())
    assert "contested_possessions" in out.columns
    assert "contestedPossessions" not in out.columns


def test_missing_values_become_none_not_nan_or_zero():
    out = clean(make_rows())
    # `is None` (not == 0 or isnan): NULL must stay NULL so averages aren't corrupted.
    assert out.iloc[0]["effective_disposals"] is None