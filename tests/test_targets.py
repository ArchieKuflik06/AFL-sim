import pytest
from sqlalchemy import text

from generator.targets import STATS, get_match_targets
from loaders.db import get_engine


@pytest.fixture
def match_id():
    """Look up a real match ID from the database, so nothing is hard-coded."""
    with get_engine().connect() as conn:
        found = conn.execute(text(
            "SELECT source_match_id FROM matches WHERE source = 'afl' "
            "ORDER BY played_at LIMIT 1"
        )).scalar_one_or_none()
    if found is None:
        pytest.skip("no matches loaded")
    return found


def test_real_match_returns_exactly_two_teams(match_id):
    result = get_match_targets(match_id)
    assert len(result["teams"]) == 2
    # The team keys must be the same clubs the match header names.
    assert set(result["teams"]) == {result["match"]["home"], result["match"]["away"]}


def test_every_player_has_all_stats_and_none_are_missing(match_id):
    result = get_match_targets(match_id)
    for club, team in result["teams"].items():
        assert team["players"], f"{club} has no players"
        for player in team["players"]:
            for stat in STATS:
                assert player[stat] is not None, f"{player['name']} has no {stat}"


def test_unknown_match_id_raises_value_error():
    with pytest.raises(ValueError):
        get_match_targets("not-a-real-match-id")