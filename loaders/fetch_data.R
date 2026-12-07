install.packages("fitzRoy", repos = "https://cloud.r-project.org")
library(fitzRoy)

# Change this year to fetch a different season.
season <- 2026
stats <- fetch_player_stats(season = season)

# Save to the matching year folder so Python can read it.
output_dir <- file.path("data", "raw", "fitzroy", season)
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
write.csv(stats, file.path(output_dir, paste0("afl_stats_", season, ".csv")), row.names = FALSE)

print(paste("Done — rows:", nrow(stats)))
print(colnames(stats))