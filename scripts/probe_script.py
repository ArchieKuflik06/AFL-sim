from features.player import Player
from features.team import Team

def setUp(self):
    self.player = Player("Player", 1, "Midfield", None)
    self.team = Team("Team", [self.player], [], 0)
    self.player.team = self.team
