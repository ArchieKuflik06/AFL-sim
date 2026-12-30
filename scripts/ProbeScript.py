from features.Player import Player
from features.Team import Team

def setUp(self):
    self.player = Player("Player", 1, "Midfield", None)
    self.team = Team("Team", [self.player], [], 0)
    self.player.team = self.team
