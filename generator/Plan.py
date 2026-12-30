"""Build an unordered event plan from match target statistics."""

from dataclasses import dataclass
from typing import Any

from generator.Counts import EVENT_KINDS, UnsatisfiableTargets, event_counts
from generator.Flags import default_flags


@dataclass(frozen=True)
class PlannedEvent:
    """One event and the entity names needed by the sequencing layer."""

    kind: str
    player: str
    team: str
    flags: dict[str, bool]
    player_id: Any = None


class PlanTargetsError(ValueError):
    """Raised after all players with unsatisfiable targets have been collected."""


def build_plan(targets: dict) -> list[PlannedEvent]:
    """Build an unordered list containing one planned event per target event."""
    events = []
    failures = []

    for team_name, team_data in targets["teams"].items():
        for player in team_data["players"]:
            try:
                counts = event_counts(player)
            except UnsatisfiableTargets as error:
                failures.append(f"team {team_name!r}: {error}")
                continue

            for kind in EVENT_KINDS:
                for _ in range(counts[kind]):
                    events.append(
                        PlannedEvent(
                            kind=kind,
                            player=player["name"],
                            team=team_name,
                            flags=default_flags(kind),
                            player_id=player.get("player_id"),
                        )
                    )

    if failures:
        # Deliberately report every unsatisfiable player in one pass, not just the first.
        raise PlanTargetsError("Cannot build event plan:\n" + "\n".join(failures))

    return events
