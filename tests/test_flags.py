import inspect

import pytest

from features.PlayerEvents import BehindEvent, GoalEvent, HandballEvent, KickEvent, Mark
from generator.counts import EVENT_KINDS
from generator.flags import default_flags


EVENT_CLASSES = {
    "kick": KickEvent,
    "handball": HandballEvent,
    "mark": Mark,
    "goal": GoalEvent,
    "behind": BehindEvent,
}


def test_every_event_kind_returns_flags_dict():
    for kind in EVENT_KINDS:
        assert isinstance(default_flags(kind), dict)


def test_flags_are_valid_constructor_parameters_for_every_kind():
    for kind in EVENT_KINDS:
        parameters = inspect.signature(EVENT_CLASSES[kind].__init__).parameters
        assert set(default_flags(kind)) <= set(parameters), kind


def test_unknown_event_kind_lists_bad_kind_and_valid_kinds():
    with pytest.raises(ValueError) as excinfo:
        default_flags("tackle")

    message = str(excinfo.value)
    assert "tackle" in message
    assert all(kind in message for kind in EVENT_KINDS)


def test_each_call_returns_independent_flags():
    first = default_flags("kick")
    first["is_effective"] = True
    first["caller_added"] = True

    second = default_flags("kick")

    assert second["is_effective"] is False
    assert "caller_added" not in second


def test_kick_event_accepts_default_flags(hawks):
    event = KickEvent(hawks.players[0], 1, 1, hawks, **default_flags("kick"))

    assert event.player is hawks.players[0]
    assert event.team is hawks
    assert event.is_effective is False
