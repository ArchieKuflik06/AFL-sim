# Player state and per-game stats live here.
from game_stats.Data_Classes import PlayerStats as Stats, RatingWeightings, FantasyWeightings
class Player:
    def __init__(self, name, number, position, team):
        self.number = number
        self.position = position
        self.name = name
        self.team = team
        self.current_game_stats = Stats()
        self.career_stats = Stats()
        self.weightings = RatingWeightings()
        self.fantasy_weightings = FantasyWeightings()

    def get_weightings(self):
        return self.weightings

    def get_fantasy_weightings(self):
        return self.fantasy_weightings

    def reset_game_stats(self):
        self.current_game_stats = Stats()

    def display_stats(self):
        print(f"{self.name} stats:", self.current_game_stats.to_dict())
        print("\n")

    def get_name(self):
        return self.name
    
    def get_team(self):
        return self.team
    
    def get_position(self):
        return self.position
    
    def get_rating(self):
        return self.current_game_stats.live_rating
    
    
