import pandas as pd

df = pd.read_csv("data/raw/fitzroy/2024/afl_stats_2024.csv")
print(df.shape)
print(df.columns.tolist())
print(df.head(3).T)           # transposed so every column fits on screen
print("null values per column:")
print(df.isna().sum().sort_values(ascending=False).head(20))
print(df.duplicated(["providerId", "player.playerId"]).sum())          # want 0
print(df["providerId"].nunique())                                       # want ~216 (207 home-and-away + 9 finals)
print(df.groupby("providerId").size().value_counts())                   # rows per match, expect ~46 (23 per team)
print(df["status"].value_counts())                                      # want all CONCLUDED
print((df["player.playerId"] == df["player.player.player.playerId"]).mean())  # want 1.0