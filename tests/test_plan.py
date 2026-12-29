from collections import Counter, defaultdict

import pytest
from sqlalchemy import text

from generator.counts import EVENT_KINDS
from generator.plan import PlanTargetsError, build_plan
from generator.targets import get_match_targets
from loaders.db import get_engine


def player(name, kicks, handballs, marks, goals, behinds, player_id=None):
    return {
        "name": name,
        "player_id": player_id,
        "kicks": kicks,
        "handballs": handballs,
        "marks": marks,
        "goals": goals,
        "behinds": behinds,
    }


def test_handmade_targets_build_expected_events_per_team_and_kind():
    targets = {
        "teams": {
            "Sydney": {"players": [
                player("Player One", 5, 2, 1, 1, 1, 101),
                player("Player Two", 1, 0, 2, 0, 0, 102),
            ]},
            "Melbourne": {"players": [
                player("Player Three", 4, 3, 0, 2, 1, 201),
            ]},
        }
    }

    plan = build_plan(targets)
    totals = {team: Counter() for team in targets["teams"]}
    for event in plan:
        totals[event.team][event.kind] += 1

    assert totals == {
        "Sydney": Counter({"kick": 4, "handball": 2, "mark": 3, "goal": 1, "behind": 1}),
        "Melbourne": Counter({"kick": 1, "handball": 3, "goal": 2, "behind": 1}),
    }


def test_real_match_plan_reconciles_each_team_to_target_stats():
    with get_engine().connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM matches WHERE source = 'afl' AND source_match_id = :id"),
            {"id": "CD_M20240140001"},
        ).scalar_one_or_none()
    if exists is None:
        pytest.skip("match CD_M20240140001 is not loaded")

    targets = get_match_targets("CD_M20240140001")
    plan = build_plan(targets)
    planned = defaultdict(Counter)
    for event in plan:
        planned[event.team][event.kind] += 1

    for team_name, team in targets["teams"].items():
        players = team["players"]
        target_sums = {
            "goal": sum(p["goals"] for p in players),
            "behind": sum(p["behinds"] for p in players),
            "handball": sum(p["handballs"] for p in players),
            "mark": sum(p["marks"] for p in players),
            "kick": sum(p["kicks"] - p["goals"] - p["behinds"] for p in players),
        }
        assert {kind: planned[team_name][kind] for kind in EVENT_KINDS} == target_sums

    melbourne = next(name for name in planned if "melbourne" in name.lower())
    sydney = next(name for name in planned if "sydney" in name.lower())
    assert planned[melbourne]["goal"] == 9
    assert planned[melbourne]["behind"] == 8
    assert planned[sydney]["goal"] == 12
    assert planned[sydney]["behind"] == 10


def test_every_planned_player_and_team_name_exists_in_targets():
    targets = {
        "teams": {
            "Sydney": {"players": [player("Player One", 3, 0, 0, 1, 1)]},
            "Melbourne": {"players": [player("Player Two", 0, 0, 0, 0, 0)]},
        }
    }

    plan = build_plan(targets)
    known_players = {
        (team_name, p["name"])
        for team_name, team in targets["teams"].items()
        for p in team["players"]
    }
    assert all((event.team, event.player) in known_players for event in plan)


def test_unsatisfiable_players_are_collected_without_hiding_valid_players():
    targets = {
        "teams": {
            "Sydney": {"players": [
                player("Valid Player", 2, 1, 0, 1, 0),
                player("Broken One", 1, 0, 0, 1, 1),
            ]},
            "Melbourne": {"players": [
                player("Broken Two", 0, 0, 0, 0, 1),
            ]},
        }
    }

    with pytest.raises(PlanTargetsError) as excinfo:
        build_plan(targets)

    message = str(excinfo.value)
    assert "Broken One" in message
    assert "Broken Two" in message
    assert "Valid Player" not in message


def test_each_planned_event_owns_its_flags():
    targets = {"teams": {"Sydney": {"players": [player("Player One", 2, 0, 0, 0, 0)]}}}
    plan = build_plan(targets)

    plan[0].flags["is_effective"] = True
    plan[0].flags["caller_added"] = True

    assert plan[1].flags["is_effective"] is False
    assert "caller_added" not in plan[1].flags
