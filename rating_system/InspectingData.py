import pandas as pd
'''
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

print(df[df["extendedStats.effectiveKicks"].isna()][
    ["providerId", "player.givenName", "player.surname", "timeOnGroundPercentage", "disposals"]])

sizes = df.groupby("providerId").size()
print(sizes[sizes == 47])

print(df.dtypes.to_string()) '''

import pandas as pd
for y in (2024, 2025, 2026):
    df = pd.read_csv(f"data/raw/fitzroy/{y}/afl_stats_{y}.csv")
    print(y, df["providerId"].str[4:8].unique(), df["utcStartTime"].min(), df["utcStartTime"].max())