import pandas as pd

# CSV column -> player_match_stats column
INT_MAP = {
    "goals": "goals", "behinds": "behinds", "kicks": "kicks",
    "handballs": "handballs", "disposals": "disposals", "marks": "marks",
    "bounces": "bounces", "tackles": "tackles",
    "contestedPossessions": "contested_possessions",
    "uncontestedPossessions": "uncontested_possessions",
    "inside50s": "inside_50s", "marksInside50": "marks_inside_50",
    "contestedMarks": "contested_marks", "hitouts": "hitouts",
    "onePercenters": "one_percenters", "clangers": "clangers",
    "freesFor": "frees_for", "freesAgainst": "frees_against",
    "rebound50s": "rebound_50s", "goalAssists": "goal_assists",
    "turnovers": "turnovers", "intercepts": "intercepts",
    "tacklesInside50": "tackles_inside_50", "shotsAtGoal": "shots_at_goal",
    "scoreInvolvements": "score_involvements",
    "clearances.centreClearances": "centre_clearances",
    "clearances.stoppageClearances": "stoppage_clearances",
    "clearances.totalClearances": "total_clearances",
    "extendedStats.effectiveDisposals": "effective_disposals",
    "extendedStats.groundBallGets": "ground_ball_gets",
    "extendedStats.pressureActs": "pressure_acts",
    "extendedStats.spoils": "spoils",
    "extendedStats.interceptMarks": "intercept_marks",
    "extendedStats.hitoutsToAdvantage": "hitouts_to_advantage",
    "dreamTeamPoints": "dream_team_points",
}
FLOAT_MAP = {
    "timeOnGroundPercentage": "time_on_ground_pct",
    "metresGained": "metres_gained",
    "ratingPoints": "rating_points",
}

def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["status"] == "CONCLUDED"]
    df = df[df["timeOnGroundPercentage"] > 0]      # named but never played
    df = df.rename(columns={**INT_MAP, **FLOAT_MAP})
    # object dtype lets us hold None for missing values (NaN would break inserts)
    df = df.astype(object).where(df.notna(), None)
    return df

def to_int(v):
    return None if v is None else int(v)

df = pd.read_csv("data/raw/fitzroy/2024/afl_stats_2024.csv")
out = clean(df)
print(len(df), "->", len(out))      # expect 9941 -> 9936 or fewer (more if other 0% TOG rows exist)
print(out["providerId"].value_counts().value_counts())   # should now all be 44 rows or close to it
raw = pd.read_csv("data/raw/fitzroy/2024/afl_stats_2024.csv")
dropped = raw[raw["timeOnGroundPercentage"] == 0]
print(dropped[["providerId", "team.name", "player.givenName", "player.surname",
               "disposals", "kicks", "tackles"]])
print(dropped.groupby("providerId").size().value_counts())