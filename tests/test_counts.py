import pytest

from generator.counts import EVENT_KINDS, UnsatisfiableTargets, event_counts


def make_player(**overrides):
    player = {
        "name": "Test Player",
        "kicks": 14,
        "handballs": 10,
        "marks": 5,
        "goals": 1,
        "behinds": 2,
    }
    player.update(overrides)
    return player


def test_event_counts_for_normal_player():
    assert event_counts(make_player()) == {
        "kick": 11,
        "handball": 10,
        "mark": 5,
        "goal": 1,
        "behind": 2,
    }


def test_zero_plain_kicks_is_valid():
    assert event_counts(make_player(kicks=3, goals=1, behinds=2)) == {
        "kick": 0,
        "handball": 10,
        "mark": 5,
        "goal": 1,
        "behind": 2,
    }


def test_all_zero_targets_return_all_event_kinds():
    assert event_counts(
        make_player(kicks=0, handballs=0, marks=0, goals=0, behinds=0)
    ) == {
        "kick": 0,
        "handball": 0,
        "mark": 0,
        "goal": 0,
        "behind": 0,
    }


def test_event_counts_have_exact_shared_event_kind_keys():
    assert tuple(event_counts(make_player())) == EVENT_KINDS


def test_more_scores_than_kicks_are_unsatisfiable():
    player = make_player(kicks=2, goals=1, behinds=2)

    with pytest.raises(UnsatisfiableTargets) as excinfo:
        event_counts(player)

    message = str(excinfo.value)
    assert player["name"] in message
    assert "kicks=2" in message
    assert "goals=1" in message
    assert "behinds=2" in message


def test_none_stat_raises_clear_value_error():
    with pytest.raises(ValueError, match="Test Player.*unknown.*handballs"):
        event_counts(make_player(handballs=None))


def test_event_counts_do_not_mutate_player_targets():
    player = make_player()
    original = player.copy()

    event_counts(player)

    assert player == original