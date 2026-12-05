from engines.MatchEngine import MatchEngine
from features.Match import Match
from features.MatchEvents import EventReview
from features.PlayerEvents import BehindEvent, GoalEvent
from features.player import Player
from features.team import Team


def test_sample_teams_have_full_afl_rosters_and_lineups():
    engine = MatchEngine()
    home = engine.create_home_team()
    away = engine.create_away_team()

    for team in (home, away):
        assert len(team.players) == 22
        assert len(team.on_ground) == 18
        assert len(team.off_ground) == 4


def test_interchange_updates_ground_sets_and_log():
    player_on = Player("On Player", 1, "Midfield", None)
    player_off = Player("Off Player", 2, "Forward", None)
    team = Team("Test Team", [player_on], [player_off], 0)

    team.interchange([(player_on, player_off)], 5, 1)

    assert player_off in team.on_ground
    assert player_on in team.off_ground
    assert player_on not in team.on_ground
    assert len(team.interchange_log) == 1
    assert team.interchange_log[0]["time"] == 5
    assert team.interchange_log[0]["quarter"] == 1


def test_getters_return_values_without_printing(capsys):
    player = Player("Test Player", 1, "Forward", None)
    team = Team("Test Team", [player], [], 3)

    assert player.get_name() == "Test Player"
    assert player.get_team() is None
    assert player.get_position() == "Forward"
    assert player.get_rating() == 0.0
    assert team.get_name() == "Test Team"
    assert team.get_score() == 3
    assert team.get_players() == [player]
    assert capsys.readouterr().out == ""


def test_event_review_reverses_and_replaces_score_event():
    player = Player("Test Player", 1, "Forward", None)
    home = Team("Home", [player], [], 0)
    away = Team("Away", [], [], 0)
    player.team = home
    match = Match(home, away, "MCG")
    goal = GoalEvent(player, 10, 1, home, event_id="goal-1")
    match.add_event(goal)
    goal.apply()

    review = EventReview(
        match, None, player, 11, 1, home,
        review_of="goal-1",
        overturned=True,
        new_event=BehindEvent(player, 11, 1, home),
    )
    review.apply()

    assert home.score == 1
    assert player.current_game_stats.goals == 0
    assert player.current_game_stats.behinds == 1
