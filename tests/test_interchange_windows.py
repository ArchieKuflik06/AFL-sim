import random

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from generator.InterchangeWindows import (
    GAME_MINUTES,
    ON_FIELD,
    _quarter_quotas,
    _rescale_rests,
    build_windows,
)
from loaders.Db import get_engine


MINUTES_TOLERANCE = 0.5
REAL_DATA_TOLERANCE = 1.5


def make_players(percentages):
    return [
        {"name": f"Player {index:02d}", "time_on_ground_pct": percentage}
        for index, percentage in enumerate(percentages)
    ]


def balanced_roster():
    # 18 players rest for 16 minutes and 4 rest for 8: 320 rest-minutes total.
    return make_players([80] * 18 + [90] * 4)


def assert_valid_windows(team_players, windows):
    assert set(windows) == {player["name"] for player in team_players}
    boundaries = {0.0, float(GAME_MINUTES)}

    for player_name, intervals in windows.items():
        previous_off = 0.0
        for on, off in intervals:
            assert 0 <= on < off <= GAME_MINUTES
            assert on >= previous_off
            previous_off = off
            boundaries.update((on, off))

    sorted_boundaries = sorted(boundaries)
    for left, right in zip(sorted_boundaries, sorted_boundaries[1:]):
        midpoint = (left + right) / 2
        on_field = sum(
            any(on <= midpoint < off for on, off in intervals)
            for intervals in windows.values()
        )
        assert on_field == ON_FIELD, f"{on_field} players on at {midpoint}"


def total_minutes(intervals):
    return sum(off - on for on, off in intervals)


def test_rescaled_rest_totals_hit_target_with_small_adjustments():
    players = make_players([82] * 21 + [79])

    rests, adjustments = _rescale_rests(players, seats=4)

    assert sum(rests) == pytest.approx(4 * GAME_MINUTES)
    assert max(abs(adjustment) for adjustment in adjustments) < 0.1


def test_quarter_quotas_preserve_player_rest_and_seat_totals():
    players = balanced_roster()
    rests, _ = _rescale_rests(players, seats=4)
    quotas_by_quarter = _quarter_quotas(rests, seats=4, rng=random.Random(31))

    for quotas in quotas_by_quarter:
        assert sum(quotas) == pytest.approx(4 * 20)
        assert all(0 <= quota <= 20 for quota in quotas)
    for player_index, rest in enumerate(rests):
        assert sum(quarter[player_index] for quarter in quotas_by_quarter) == pytest.approx(rest)


def test_exactly_18_players_are_on_field_at_every_interior_sample():
    players = balanced_roster()
    windows = build_windows(players, random.Random(17))

    assert_valid_windows(players, windows)


def test_each_player_minutes_match_requested_percentage():
    players = balanced_roster()
    windows = build_windows(players, random.Random(21))

    for player in players:
        expected = player["time_on_ground_pct"] / 100 * GAME_MINUTES
        assert abs(total_minutes(windows[player["name"]]) - expected) <= MINUTES_TOLERANCE


def test_windows_are_sorted_non_overlapping_and_inside_game():
    players = balanced_roster()
    windows = build_windows(players, random.Random(23))

    assert_valid_windows(players, windows)


def test_same_seed_repeats_and_different_seed_changes_schedule():
    players = balanced_roster()

    first = build_windows(players, random.Random(42))
    repeated = build_windows(players, random.Random(42))
    different = build_windows(players, random.Random(43))

    assert first == repeated
    assert first != different


def test_exactly_18_players_get_full_game_windows():
    players = make_players([100] * ON_FIELD)

    windows = build_windows(players, random.Random(1))

    assert windows == {
        player["name"]: [(0.0, float(GAME_MINUTES))] for player in players
    }
    assert all(
        isinstance(boundary, float)
        for intervals in windows.values()
        for interval in intervals
        for boundary in interval
    )


def test_100_percent_player_never_rests():
    players = balanced_roster()
    players[0]["time_on_ground_pct"] = 100
    windows = build_windows(players, random.Random(2))

    assert windows[players[0]["name"]] == [(0, GAME_MINUTES)]
    assert_valid_windows(players, windows)


def test_fewer_than_18_players_raise_clear_error():
    with pytest.raises(ValueError, match="at least 18"):
        build_windows(make_players([80] * (ON_FIELD - 1)), random.Random(3))


def test_real_match_teams_work_for_multiple_seeds():
    try:
        with get_engine().connect() as conn:
            rows = conn.execute(text("""
                SELECT m.source_match_id, c.name AS club, p.full_name AS name,
                       s.time_on_ground_pct
                FROM player_match_stats s
                JOIN matches m ON m.id = s.match_id
                JOIN players p ON p.id = s.player_id
                JOIN clubs c ON c.id = s.club_id
                WHERE m.source = 'afl'
                ORDER BY m.played_at, c.name, p.full_name
            """)).mappings().all()
    except (KeyError, SQLAlchemyError) as exc:
        pytest.skip(f"database is unavailable: {exc}")

    matches = {}
    for row in rows:
        teams = matches.setdefault(row["source_match_id"], {})
        teams.setdefault(row["club"], []).append({
            "name": row["name"],
            "time_on_ground_pct": row["time_on_ground_pct"],
        })

    if not matches:
        pytest.skip("no real AFL matches are loaded")

    for match_id, teams in matches.items():
        assert len(teams) == 2, f"{match_id} does not have exactly two teams"
        for team_name, players in teams.items():
            assert len(players) >= ON_FIELD, f"{match_id}: {team_name} has fewer than 18 players"
            _, adjustments = _rescale_rests(players, seats=len(players) - ON_FIELD)
            largest_adjustment = max(abs(adjustment) for adjustment in adjustments)
            assert largest_adjustment < 1.0, (
                f"{match_id} {team_name}: largest rest rescale adjustment was "
                f"{largest_adjustment:.3f} minutes"
            )
            for seed in (0, 11, 2026):
                windows = build_windows(players, random.Random(seed))
                assert_valid_windows(players, windows)
                for player in players:
                    expected = player["time_on_ground_pct"] / 100 * GAME_MINUTES
                    actual = total_minutes(windows[player["name"]])
                    assert abs(actual - expected) <= REAL_DATA_TOLERANCE, (
                        f"{match_id} {team_name} {player['name']}: "
                        f"expected {expected:.3f}, got {actual:.3f}"
                    )
