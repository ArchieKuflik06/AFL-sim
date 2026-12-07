import pytest

from loaders.checks import bad_disposal_rows, csv_paths, db_counts, expected_counts
from loaders.load_afl import load_many

needs_data = pytest.mark.skipif(not csv_paths(), reason="no raw data files present")


@needs_data
def test_database_matches_cleaned_csvs():
    assert load_many([str(p) for p in csv_paths()]) == []
    assert db_counts() == expected_counts()


@needs_data
def test_kicks_plus_handballs_equals_disposals():
    # Catches swapped or misaligned columns, which row counts can't see.
    assert bad_disposal_rows() == 0