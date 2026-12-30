"""Regression tests for the core player-stat effects of match events."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from features.PlayerEvents import (
    BehindEvent,
    GoalEvent,
    HandballEvent,
    KickEvent,
    Mark,
    RushedBehindEvent,
)
from features.Player import Player
from features.Team import Team


class TestEngineStatEffects(unittest.TestCase):
    def setUp(self):
        self.player = Player("Test Player", 1, "Midfield", None)
        self.team = Team("Test Team", [self.player], [], 0)
        self.player.team = self.team

    def assert_player_stats(self, expected):
        stats = self.player.current_game_stats
        self.assertEqual(
            (
                stats.disposals,
                stats.kicks,
                stats.handballs,
                stats.marks,
                stats.goals,
                stats.behinds,
            ),
            expected,
        )

    def test_kick_stat_effects(self):
        KickEvent(self.player, 10, 1, self.team).apply()

        self.assert_player_stats((1, 1, 0, 0, 0, 0))

    def test_handball_stat_effects(self):
        HandballEvent(self.player, 10, 1, self.team).apply()

        self.assert_player_stats((1, 0, 1, 0, 0, 0))

    def test_mark_stat_effects(self):
        Mark(self.player, 10, 1, self.team).apply()

        self.assert_player_stats((0, 0, 0, 1, 0, 0))

    def test_goal_stat_effects(self):
        GoalEvent(self.player, 10, 1, self.team).apply()

        self.assert_player_stats((1, 1, 0, 0, 1, 0))

    def test_behind_stat_effects(self):
        BehindEvent(self.player, 10, 1, self.team).apply()

        self.assert_player_stats((1, 1, 0, 0, 0, 1))

    def test_rushed_behind_stat_effects(self):
        RushedBehindEvent(self.player, 10, 1, self.team).apply()

        self.assert_player_stats((0, 0, 0, 0, 0, 0))


if __name__ == "__main__":
    unittest.main()