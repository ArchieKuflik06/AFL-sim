"""Default constructor flags for the supported generated event kinds."""

from generator.counts import EVENT_KINDS

_DISPOSAL_FLAGS = {
    "is_effective": False,
    "is_contested": False,
    "is_clearance": False,
    "is_i50": False,
    "is_rebound50": False,
    "is_turnover": False,
    "is_clanger": False,
    "is_score_involvement": False,
    "is_goal_assist": False,
}
_MARK_FLAGS = {
    "is_i50": False,
    "is_contested": False,
    "is_intercept": False,
}
_KIND_FLAGS = {
    "kick": _DISPOSAL_FLAGS,
    "handball": _DISPOSAL_FLAGS,
    "mark": _MARK_FLAGS,
    "goal": _DISPOSAL_FLAGS,
    "behind": _DISPOSAL_FLAGS,
}


def default_flags(kind: str) -> dict[str, bool]:
    """Return fresh, false-valued constructor flags for a supported event kind."""
    try:
        template = _KIND_FLAGS[kind]
    except KeyError:
        valid_kinds = ", ".join(EVENT_KINDS)
        raise ValueError(f"Unknown event kind {kind!r}; valid kinds: {valid_kinds}") from None
    return template.copy()
