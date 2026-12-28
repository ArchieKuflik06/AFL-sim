# Player-level event classes and shared stat helpers.
from abc import ABC, abstractmethod
from enum import Enum


class FreeKickReason(Enum):
    # Individual High-Frequency Infractions
    HOLDING_BALL = "Holding the Ball"
    HIGH_CONTACT = "High Tackle"
    PUSH_IN_BACK = "Push in the Back"
    HOLDING_MAN = "Holding the Man"
    OUT_ON_FULL = "Out on the Full"
    FIFTY_METRE = "50m Free Kick"
    INSUFFICIENT_INTENT = "Insufficient Intent"  
    LAST_DISPOSAL = "Lasso"  

    
    # Parent Categories (Grouped low-frequency/technical infractions)
    ILLEGAL_CONTACT = "Prohibited Contact"       
    CONTEST_INFRINGEMENT = "Contest Infringement" 
    DELAY_OF_GAME = "Delay of Game"               
    TECHNICAL_BREACH = "Technical Breach"     

class Event(ABC):
    """Root abstract class for all match events."""

    def __init__(self, player, time, quarter, team, event_id=None):
        self.id = event_id          
        self.event_id = event_id
        self.player = player
        self.time = time
        self.quarter = quarter
        self.team = team

    def get_player(self):
        return self.player
    
    def player_stats(self):
        return getattr(self.player, "current_game_stats", None)

    def team_stats(self):
        return getattr(self.team, "current_game_stats", None)

    def _get_stats_for(self, entity):
        return getattr(entity, "current_game_stats", None)

    def _get_player_stats(self):
        return self.player_stats()
    
    def _increment_stats(self, entity, *stat_names, amount=1):
        stats = self._get_stats_for(entity)
        if stats is None:
            return None
        for stat_name in stat_names:
            stats.inc(stat_name, amount=amount)
        return stats

    def _increment_shared_stats(self, *stat_names, amount=1):
        self._increment_stats(self.player, *stat_names, amount=amount)
        self._increment_stats(self.team, *stat_names, amount=amount)

    def _increment_player_rating(self, player, *stat_names, amount=1):
        stats = self._get_stats_for(player)
        if stats is None:
            return None
        for stat_name in stat_names:
            stats.inc_rating(player.get_weightings().get_weight(stat_name) * amount)
        if hasattr(player, "current_game_stats"):
            player.rating = stats.live_rating
        return stats

    def _increment_team_stats(self, *stat_names, amount=1):
        return self._increment_stats(self.team, *stat_names, amount=amount)
    
    def _apply_to_player_and_team(self, player, team, *stat_names):
        self._increment_stats(player, *stat_names)
        self._increment_stats(team, *stat_names)


    def _increment_player_fantasy(self, player, weight_key, count=1):
        stats = self._get_stats_for(player)
        if stats is None:
            return None
        weight = player.get_fantasy_weightings().get_weight(weight_key)
        stats.inc_fantasy(int(weight * count))
        return stats
    
    def _calc_goal_accuracy(self, player):
        stats = self._get_stats_for(player)
        stats.calc_goal_accuracy()
    
    def _calc_disposal_efficiency(self, player):
        stats = self._get_stats_for(player)
        stats.calc_disposal_efficiency()

    def _format_base_event(self, label, counter_attr, stats=None):
        if stats is None:
            stats = self._get_player_stats()
        if stats is None:
            return None
        return f"{label} #{getattr(stats, counter_attr, 0)} by {self.player.name} at {self.time} mins in Q{self.quarter}"

    def _format_flagged_message(self, base, stats, flags, distance=None):
        if stats is None:
            return None

        details = [
            f"{label} #{getattr(stats, attr, 0)}"
            for active, label, attr in flags if active
        ]

        if distance is not None:
            details.append(f"{distance}m")

        return f"{base} ({', '.join(details)})" if details else base
    
    def starts_chain(self):
        """Return True when this event can start a possession chain."""
        return False

    def is_reviewable(self):
        """Return True when this event can be the target of an EventReview."""
        # Reviewable events opt in here rather than being handled by a central list.
        return False

    def changes_possession(self):
        """Return True when this event should start a new chain because possession changes."""
        return False

    def ends_chain(self):
        """Determine if this event ends the current chain."""
        # Chain-ending rules are still expressed per event here; a more explicit
        # interface could make this easier to extend.
        return False  # Default implementation; override in subclasses if needed

    @property
    def chain_end_reason(self):
        """Why this event ended the chain. Only meaningful when ends_chain() is True."""
        return "turnover"

    @property
    @abstractmethod
    def event_type(self):
        raise NotImplementedError()

    @abstractmethod
    def apply(self):
        """Apply this event to player/team state."""
        raise NotImplementedError()

    @abstractmethod
    def display_event(self):
        raise NotImplementedError()
    
    def undo(self):
        pass


class DisposalEvent(Event, ABC):
    """Abstract base for all disposals: kicks and handballs."""

    def __init__(self, player, time, quarter, team,
                 is_effective=False,
                 is_contested=False,
                 is_clearance=False,
                 is_i50=False,
                 is_rebound50=False,
                 is_turnover=False,
                 is_clanger=False,
                 is_score_involvement=False,
                 is_goal_assist=False,
                 distance=None,
                 event_id=None):
        super().__init__(player, time, quarter, team, event_id=event_id)
        self.is_effective = is_effective
        self.is_contested = is_contested
        self.is_clearance = is_clearance
        self.is_i50 = is_i50
        self.is_rebound50 = is_rebound50
        self.is_turnover = is_turnover
        self.is_clanger = is_clanger
        self.is_score_involvement = is_score_involvement
        self.is_goal_assist = is_goal_assist
        self.distance = distance

    @property
    @abstractmethod
    def disposal_type(self):
        raise NotImplementedError()

    def apply(self, amount=1):
        """Apply shared disposal stats to both player and team totals."""
        self._increment_shared_stats("disposals", amount=amount)

        if self.disposal_type == "kick":
            self._increment_shared_stats("kicks", amount=amount)
            self._increment_player_rating(self.player, "kicks", amount=amount)
        elif self.disposal_type == "handball":
            self._increment_shared_stats("handballs", amount=amount)
            self._increment_player_rating(self.player, "handballs", amount=amount)

        for name, active in [("clearances", self.is_clearance),
                             ("i50_entries", self.is_i50),
                             ("rebound_50s", self.is_rebound50),
                             ("contested_disposals", self.is_contested),
                             ("effective_disposals", self.is_effective),
                             ("turnovers", self.is_turnover),
                             ("clangers", self.is_clanger)]:
            if active:
                self._increment_shared_stats(name, amount=amount)
                self._increment_player_rating(self.player, name, amount=amount)

        self._calc_disposal_efficiency(self.player)

    def display_event(self):
        stats = self._get_player_stats()
        if stats is None:
            return

        base = self._format_base_event(self.disposal_type.title(), self.disposal_type + "s", stats=stats)
        flags = [
            (self.is_effective,  "effective",  "effective_disposals"),
            (self.is_contested,  "contested",  "contested_disposals"),
            (self.is_clearance,  "clearance",  "clearances"),
            (self.is_i50,        "inside 50",  "i50_entries"),
            (self.is_rebound50,  "rebound 50", "rebound_50s"),
            (self.is_turnover,   "turnover",   "turnovers"),
            (self.is_clanger,    "clanger",    "clangers"),
        ]
        return self._format_flagged_message(base, stats, flags, distance=self.distance)

    def changes_possession(self):
        return self.is_turnover or self.is_clanger

    def starts_chain(self):
        return True
    
    def ends_chain(self):
        """Determine if this disposal event ends the current chain."""
        return self.is_turnover or self.is_clanger


class KickEvent(DisposalEvent):
    disposal_type = "kick"
    #to do :ensure effective disposal are counted correctly in terms of turnovers and clangers

    def __init__(self, player, time, quarter, team,
is_effective=False,
                 is_contested=False,
                 is_clearance=False,
                 is_i50=False,
                 is_rebound50=False,
                 is_turnover=False,
                 is_clanger=False,
                 is_score_involvement=False,
                 is_goal_assist=False,
                 distance=None,
                 event_id=None):
        super().__init__(player, time, quarter, team,
                         is_effective=is_effective,
                         is_contested=is_contested,
                         is_clearance=is_clearance,
                         is_i50=is_i50,
                         is_rebound50=is_rebound50,
                         is_turnover=is_turnover,
                         is_clanger=is_clanger,
                         is_score_involvement=is_score_involvement,
                         is_goal_assist=is_goal_assist,
                         distance=distance,
                         event_id=event_id)

    @property
    def event_type(self):
        return "kick"
    
    def apply_fantasy(self):
        self._increment_player_fantasy(self.player, "kick")


class HandballEvent(DisposalEvent):
    disposal_type = "handball"

    def __init__(self, player, time, quarter, team,
is_effective=False,
                 is_contested=False,
                 is_clearance=False,
                 is_i50=False,
                 is_rebound50=False,
                 is_turnover=False,
                 is_clanger=False,
                 is_score_involvement=False,
                 is_goal_assist=False,
                 distance=None,
                 event_id=None):
        super().__init__(player, time, quarter, team,
                         is_effective=is_effective,
                         is_contested=is_contested,
                         is_clearance=is_clearance,
                         is_i50=is_i50,
                         is_rebound50=is_rebound50,
                         is_turnover=is_turnover,
                         is_clanger=is_clanger,
                         is_score_involvement=is_score_involvement,
                         is_goal_assist=is_goal_assist,
                         distance=distance,
                         event_id=event_id)

    @property
    def event_type(self):
        return "handball"
    
    def apply_fantasy(self):
        self._increment_player_fantasy(self.player, "handball")
    

class ScoreEvent(KickEvent, ABC):
    """Abstract score event for goals and behinds."""

    def is_reviewable(self):
        # Scores are reviewable because a review can change the result from goal to behind or vice versa.
        return True

    @property
    @abstractmethod
    def score_type(self):
        raise NotImplementedError()

    @property
    @abstractmethod
    def score_value(self):
        raise NotImplementedError()

    @property
    def is_player_attributed(self):
        """Whether this score event counts toward the player's own stats/rating
        (False for team-only events like rushed behinds — the player is still
        recorded on the event, they just aren't credited for it statistically)."""
        return True

    @property
    def _stat_key(self):
        return self.score_type + "s"

    def apply(self, amount=1):
        if self.is_player_attributed:
            # Player-attributed scores update both the player and the team totals.
            super().apply(amount=amount)
            self._increment_player_rating(self.player, self._stat_key, amount=amount)
            self._increment_shared_stats(self._stat_key, amount=amount)
            self._calc_goal_accuracy(self.player)
        else:
            # Rushed behinds change the scoreboard but are not credited to an individual player.
            self._increment_team_stats(self._stat_key, amount=amount)

        self.team.score += self.score_value * amount

    def undo(self):
        # Negative application reverses every stat and score change made by this event.
        self.apply(amount=-1)

    def ends_chain(self):
        return True

    @property
    def chain_end_reason(self):
        return self.score_type


class GoalEvent(ScoreEvent):
    @property
    def event_type(self):
        return "goal"

    @property
    def score_type(self):
        return "goal"

    @property
    def score_value(self):
        return 6
    

class BehindEvent(ScoreEvent):
    @property
    def event_type(self):
        return "behind"

    @property
    def score_type(self):
        return "behind"

    @property
    def score_value(self):
        return 1
    
class RushedBehindEvent(BehindEvent):
    @property
    def event_type(self):
        return "rushed_behind"

    @property
    def score_type(self):
        return "rushed_behind"

    @property
    def is_player_attributed(self):
        return False
    

class Tackle(Event):
    """Tackle event: records the tackler and the tackled player."""
    def __init__(self, tackler, tackled_player, time, quarter, team, event_id=None):
        super().__init__(tackler, time, quarter, team, event_id=event_id)
        self.tackled_player = tackled_player

    def apply(self):
        self._increment_shared_stats("tackles")
        self._increment_player_rating(self.player, "tackles")

    def display_event(self):
        stats = self._get_player_stats()
        if stats is None:
            return

        tackler_name = self.player.name
        tackled_name = getattr(self.tackled_player, "name", "Unknown")
        return f"Tackle #{getattr(stats, 'tackles', 0)} by {tackler_name} on {tackled_name} at {self.time} mins in Q{self.quarter}"

    @property
    def event_type(self):
        return "tackle"
    
    def apply_fantasy(self):
        self._increment_player_fantasy(self.player, "tackle")

    def starts_chain(self):
        return False

    def changes_possession(self):
        # A tackle can force possession to move to the tackler's team.
        return getattr(self.tackled_player, "team", None) is not None and self.team != self.tackled_player.team

    def ends_chain(self):
        return self.changes_possession()

    @property
    def chain_end_reason(self):
        return "tackle"

class Mark(Event):
    """Mark event: records the player who took the mark."""
    def __init__(self, player, time, quarter, team,
                 is_i50=False,
                 is_contested=False,
                 is_intercept=False,
                 distance=None,
                 event_id=None):
        super().__init__(player, time, quarter, team, event_id=event_id)
        self.is_i50 = is_i50
        self.is_contested = is_contested
        self.is_intercept = is_intercept
        self.distance = distance

    def is_reviewable(self):
        # Marks are reviewable because they can be turned into a score or a different event outcome.
        return True

    def apply(self, amount=1):
        """Apply shared mark stats to both player and team totals."""
        self._increment_shared_stats("marks", amount=amount)
        self._increment_player_rating(self.player, "marks", amount=amount)

        for name, active in [("marks_inside_50", self.is_i50),
                             ("marks_contested", self.is_contested),
                             ("marks_intercept", self.is_intercept)]:
            if active:
                self._increment_shared_stats(name, amount=amount)
                self._increment_player_rating(self.player, name, amount=amount)

    def undo(self):
        self.apply(amount=-1)

    def display_event(self):
        stats = self._get_player_stats()
        if stats is None:
            return

        base = self._format_base_event("Mark", "marks", stats=stats)
        flags = [
            (self.is_contested,  "contested",  "marks_contested"),
            (self.is_i50,        "inside 50",  "marks_inside_50"),
            (self.is_intercept,  "intercept",  "marks_intercept"),
        ]
        return self._format_flagged_message(base, stats, flags, distance=self.distance)

    def changes_possession(self):
        return self.is_intercept

    def starts_chain(self):
        return True

    @property
    def event_type(self):
        return "mark"
    
    def apply_fantasy(self):
        self._increment_player_fantasy(self.player, "mark")


class FreeDisposal(Event):
    """Free kick event: records the player who received the free kick and who committed it."""
    def __init__(self, got_free_kick_player, committed_free_kick_player, time, quarter, team, reason=None, event_id=None):
        super().__init__(got_free_kick_player, time, quarter, team, event_id=event_id)
        self.committed_free_kick_player = committed_free_kick_player
        self.reason = reason if isinstance(reason, FreeKickReason) else FreeKickReason.ILLEGAL_CONTACT

    def apply(self):
        self._increment_shared_stats("frees_for")
        self._increment_player_rating(self.player, "frees_for")
        self._apply_to_player_and_team(
            self.committed_free_kick_player,
            getattr(self.committed_free_kick_player, "team", None),
            "frees_against",
            "turnovers",
        )
        self._increment_player_rating(self.committed_free_kick_player, "frees_against", "turnovers")

    def changes_possession(self):
        return True

    def starts_chain(self):
        return True

    def display_event(self):
        stats_for = self._get_stats_for(self.player)
        stats_against = self._get_stats_for(self.committed_free_kick_player)
        if stats_for is None or stats_against is None:
            return

        reason_str = f" ({self.reason.value})" if self.reason else ""
        return (
            f"Free Kick #{getattr(stats_for, 'frees_for', 0)} to {self.player.name}"
            f" by {self.committed_free_kick_player.name} #{getattr(stats_against, 'frees_against', 0)}"
            f"{reason_str} at {self.time} mins in Q{self.quarter}"
        )
    @property
    def event_type(self):
        return "free_kick"
    
    def apply_fantasy(self):
        self._increment_player_fantasy(self.player, "free_for")
        self._increment_player_fantasy(self.committed_free_kick_player, "free_against")

class Hitout(Event):
    def __init__(self, player, time, quarter, team,
                 is_to_advantage=False,
                 opponent=None,
                 event_id=None):
        super().__init__(player, time, quarter, team, event_id=event_id)
        self.is_to_advantage = is_to_advantage
        self.opponent = opponent

    def apply(self):
        self._increment_shared_stats("hitouts")
        self._increment_player_rating(self.player, "hitouts")
        if self.is_to_advantage:
            self._increment_shared_stats("hitouts_to_advantage")
            self._increment_player_rating(self.player, "hitouts_to_advantage")

    def starts_chain(self):
        return True

    def display_event(self):
        stats = self._get_player_stats()
        if stats is None:
            return
        base = f"Hitout #{getattr(stats, 'hitouts', 0)} by {self.player.name} at {self.time} mins in Q{self.quarter}"
        if self.is_to_advantage:
            base += f" (to advantage #{getattr(stats, 'hitouts_to_advantage', 0)})"
        return base

    @property
    def event_type(self):
        return "hitout"
    
    def apply_fantasy(self):
        self._increment_player_fantasy(self.player, "hitout")

class Spoil(Event):
    def __init__(self, player, time, quarter, team, event_id=None):
        super().__init__(player, time, quarter, team, event_id=event_id)


    def apply(self):
        self._increment_shared_stats("spoils")
        self._increment_player_rating(self.player, "spoils")

    def starts_chain(self):
        return False

    def apply_fantasy(self):
        self._increment_player_fantasy(self.player, "spoil")

    def display_event(self):
        stats = getattr(self.player, "current_game_stats", None)
        if stats is None:
            return
        return f"Spoil #{getattr(stats, 'spoils', 0)} by {self.player.name} at {self.time} mins in Q{self.quarter}"

    @property
    def event_type(self):
        return "spoil"
    


#
class GroundBallGet(Event):
    def __init__(self, player, time, quarter, team, event_id=None):
        super().__init__(player, time, quarter, team, event_id=event_id)

    def apply(self):
        self._increment_shared_stats("ground_ball_gets")
        self._increment_player_rating(self.player, "ground_ball_gets")

    def changes_possession(self):
        return True

    def starts_chain(self):
        return True

    def display_event(self):
        stats = getattr(self.player, "current_game_stats", None)
        if stats is None:
            return
        return f"Ground Ball Get #{getattr(stats, 'ground_ball_gets', 0)} by {self.player.name} at {self.time} mins in Q{self.quarter}"

    @property
    def event_type(self):
        return "ground_ball_get"
    
class OnePercenter(Event):
    def __init__(self, player, time, quarter, team, event_id=None):
        super().__init__(player, time, quarter, team, event_id=event_id)

    def apply(self):
        self._increment_shared_stats("one_percenters")
        self._increment_player_rating(self.player, "one_percenters")

    def starts_chain(self):
        return False

    def changes_possession(self):
        return True

    def display_event(self):
        stats = getattr(self.player, "current_game_stats", None)
        if stats is None:
            return
        return f"One Percenter #{getattr(stats, 'one_percenters', 0)} by {self.player.name} at {self.time} mins in Q{self.quarter}"

    @property
    def event_type(self):
        return "one_percenter"
    
class KnockOns(Event):
    def __init__(self, player, time, quarter, team, event_id=None):
        super().__init__(player, time, quarter, team, event_id=event_id)

    def apply(self):
        self._increment_shared_stats("knock_ons")
        self._increment_player_rating(self.player, "knock_ons")

    def starts_chain(self):
        return True

    def display_event(self):
        stats = getattr(self.player, "current_game_stats", None)
        if stats is None:
            return
        return f"Knock On #{getattr(stats, 'knock_ons', 0)} by {self.player.name} at {self.time} mins in Q{self.quarter}"

    @property
    def event_type(self):
        return "knock_on"

