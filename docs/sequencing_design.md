## Pipeline

targets -> counts -> plan -> windows -> event placement -> engine replay -> compare with targets

- `build_plan` decides which events exist. It has no times.
- Sequencing assigns a quarter and a time to each event. The engine sorts by `(quarter, time)` itself.

## Decisions

### 1. Randomness, not quotas
- No spreading rules, such as an even number of events per quarter.
- Each event gets a uniformly random instant from its player's on-ground time, weighted by window length.
- Totals are fixed, but order is random, so streaks (three goals in a row) and comebacks emerge by chance.
- Limitation: this gives chance clustering only, not real momentum. An optional later step is a per-match random "team form" curve that raises or lowers event density.

### 2. The clock
- Four quarters, with `QUARTER_MINUTES = 20` as a named constant.
- Internally there is one continuous clock from 0 to 80. It converts to `(quarter, minute-in-quarter)` only when emitting event dicts, because the engine restarts time each quarter.
- Windows are half-open, `[on, off)`. A player is on at the minute they come on and off at the minute they leave.
- Events and interchanges get distinct timestamps, because the engine's sort is stable and ties keep list order.

### 3. Time on ground is a hard requirement
- A player's events must fall inside their on-ground windows. The engine does not enforce this (`apply()` never checks `on_ground`), so the generator does.
- An independent validator checks every event against its player's windows. It raises an error naming the player, the time and the nearest window.
- The validator should never fire, because placement draws from the windows. It exists to catch bugs.

### 4. Windows (`build_windows`)
- The data shows each team's time-on-ground percentages sum to about 1800 (observed 1796 to 1805), so exactly 18 players are on at every moment and every interchange is a one-for-one swap.
- Rest seats = squad size minus 18. A 22-player squad has 4 seats, each always occupied by a resting player.
- Steps:
  1. Convert percentages to rest minutes, then rescale so the team total is exactly `seats * 80`. This absorbs the integer-rounding wobble.
  2. Split each player's rest across the four quarters, with about ±20% jitter. Each player's quotas sum to their rest, and each quarter sums to `seats * 20`.
  3. Per quarter, lay the rest blocks end to end on a seat "tape". A block that crosses a seat boundary splits into two non-overlapping pieces.
  4. Merge rests that touch across quarters, then flip rest into on-ground windows.
- Randomness comes from the seeded shuffle and the jitter. Q1 orders the largest rests first, so players with the most rest start on the bench and the stars start on the ground.
- Rotations are deliberately **random, not strategic**. Realistic sub times are deferred (see gaps).
- Tests cover these properties:
  - exactly 18 on at every sampled instant
  - minutes within tolerance of the targets
  - no overlaps
  - determinism for a given seed
  - edge cases
  - every real team, across several seeds

### 5. Interchange events
- Each point where one player's window ends and another's begins becomes an `interchange` event:
  `event_type, team, player_off, player_on, time, quarter` as a flat dict.
- `Team.interchange` requires that the player coming off is on and the player coming on is off, so the engine checks the schedule too.
- The starting 18 are whoever is on at time 0.

### 6. Chains and possession (B2)
- With default flags, only scores close a chain. Alternating teams does not split chains, because `changes_possession()` is false for default disposals and marks.
- Chain structure therefore comes from flags: `is_turnover` and `is_clanger` on disposals, and `is_intercept` on marks.
- This needs `turnovers`, `clangers` and `intercept_marks` added to the targets.
- The generator doesn't emit free kicks, so all turnovers are treated as disposal turnovers. Raise a clear error if a player's turnovers exceed their kicks plus handballs.
- Sequencing then builds possessions: runs of one team's events that end in a turnover, clanger or score.
- Deferred until B1 works end to end.

### 7. Determinism and the seed
- One `random.Random(seed)` is created at the top and passed down to everything. The global `random` module is never used.
- The seed is stored with the output, so any run can be regenerated exactly.

### 8. Roster and engine integration
- Every player on the box score is on the roster. Who starts on the ground comes from the windows.
- Output events are flat dicts in the `events.json` shape (`event_type`, `player`, `team`, `time`, `quarter`, flags as top-level keys). The player and team names must match the roster exactly.
- Run the engine quietly by calling `load_event`, `process` and `process_chain` directly, then `finalize`. Don't use `MatchEngine.run()`, which prints everything.
- The roster builder needs `jumper_number` and `position`, which are now in the targets.

## Accepted limitations (known gaps)

- **Time winning** is meaningless, because scores are placed randomly.
- **Rushed behinds** are not generated. Team scores come out a point or two under the real score. A later layer can compute them as `real score - (6*goals + behinds)` per team, which needs a scores source.
- **Behind sources:** every player behind is modelled as kick-sourced. A handball-sourced behind would be mislabelled, although the totals still reconcile.
- **Rotations are random:** real clubs use a four-player bench and standard sub times, clustered at quarter breaks. Snapping swaps to preferred minutes is a possible later step.
- **Positions and clutch minutes** are not modelled.
- **Default flags** are all False, so chain-derived team stats are meaningless until B2.
- **Rescaled minutes** differ slightly from the database because of the rescale.
- **The engine's `time_on_ground_minutes`** only accrues between events, so it approximates the database and is a secondary check with a tolerance.
- **Stats outside the five** (tackles, clearances, contested possessions and so on) are not targeted yet.
