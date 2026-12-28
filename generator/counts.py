"""Translate a player's target stats into event counts."""

from generator.targets import STATS

EVENT_KINDS = ("kick", "handball", "mark", "goal", "behind")


class UnsatisfiableTargets(ValueError):
    """Raised when target scores require more scoring kicks than total kicks."""


def event_counts(player: dict) -> dict[str, int]:
    """Return the number of each event needed to realize one player's targets."""
    name = player.get("name", "<unknown player>")
    targets = {}
    for stat in STATS:
        value = player.get(stat)
        if value is None:
            raise ValueError(f"Player {name!r} has an unknown {stat} target")
        if value < 0:
            raise ValueError(f"Player {name!r} has a negative {stat} target: {value}")
        targets[stat] = value

    kicks, goals, behinds = (
        targets["kicks"],
        targets["goals"],
        targets["behinds"],
    )
    plain_kicks = kicks - goals - behinds
    if plain_kicks < 0:
        raise UnsatisfiableTargets(
            f"Player {name!r} has unsatisfiable targets: kicks={kicks}, "
            f"goals={goals}, behinds={behinds} (plain kicks={plain_kicks})"
        )

    counts = (
        plain_kicks,
        targets["handballs"],
        targets["marks"],
        goals,
        behinds,
    )
    return dict(zip(EVENT_KINDS, counts))