import math


QUARTERS = 4
QUARTER_MINUTES = 20
GAME_MINUTES = QUARTERS * QUARTER_MINUTES
ON_FIELD = 18
JITTER_FRACTION = 0.2
INTERVAL_TOLERANCE = 1e-9


def _allocate_with_cap(values, total, cap):
    """Scale non-negative values to total without assigning above cap."""
    if not values:
        if total:
            raise ValueError("cannot allocate a positive total to no players")
        return []

    if total < -INTERVAL_TOLERANCE or total > len(values) * cap + INTERVAL_TOLERANCE:
        raise ValueError("requested allocation cannot fit within the per-player cap")
    total = min(max(total, 0.0), len(values) * cap)
    weights = [max(float(value), 0.0) for value in values]
    if math.fsum(weights) == 0:
        weights = [1.0] * len(values)

    allocation = [0.0] * len(values)
    remaining = total
    active = set(range(len(values)))
    while active and remaining > INTERVAL_TOLERANCE:
        weight_sum = math.fsum(weights[index] for index in active)
        if weight_sum == 0:
            share = remaining / len(active)
            proposed = {index: share for index in active}
        else:
            proposed = {
                index: remaining * weights[index] / weight_sum
                for index in active
            }

        capped = [index for index in active if proposed[index] >= cap - INTERVAL_TOLERANCE]
        if not capped:
            for index in active:
                allocation[index] = proposed[index]
            remaining = 0.0
            break

        for index in capped:
            allocation[index] = cap
            remaining -= cap
            active.remove(index)

    if remaining > 1e-7:
        raise ValueError("could not redistribute capped rest allocation")
    return allocation


def _rescale_rests(team_players, seats):
    """Return scaled rest minutes and each player's rescale adjustment since the database stores each players tog as a whole number
    so there are rounding errors that need to be corrected for in the final rest allocation."""
    rests = []
    for player in team_players:
        pct = player.get("time_on_ground_pct")
        if pct is None or not math.isfinite(float(pct)) or not 0 <= float(pct) <= 100:
            raise ValueError(
                f"invalid time_on_ground_pct for {player.get('name', '<unnamed>')!r}: {pct!r}"
            )
        rests.append(GAME_MINUTES * (1.0 - float(pct) / 100.0))

    target = seats * GAME_MINUTES
    scaled = _allocate_with_cap(rests, target, GAME_MINUTES)
    adjustments = [new - old for new, old in zip(scaled, rests)]
    return scaled, adjustments


def _quarter_quotas(rests, seats, rng):
    """Jitter quarter rest while preserving player totals and quarter totals."""
    target = seats * QUARTER_MINUTES
    matrix = []
    for rest in rests:
        base = rest / QUARTERS
        matrix.append([
            base * rng.uniform(1.0 - JITTER_FRACTION, 1.0 + JITTER_FRACTION)
            for _ in range(QUARTERS)
        ])

    # Iterative capped proportional fitting satisfies both sets of margins:
    # each player's four quotas add to their scaled rest, and each quarter
    # contains exactly the available bench-seat minutes.
    for _ in range(1000):
        for player_index, rest in enumerate(rests):
            matrix[player_index] = _allocate_with_cap(
                matrix[player_index], rest, QUARTER_MINUTES
            )
        for quarter in range(QUARTERS):
            column = _allocate_with_cap(
                [matrix[player_index][quarter] for player_index in range(len(rests))],
                target,
                QUARTER_MINUTES,
            )
            for player_index, quota in enumerate(column):
                matrix[player_index][quarter] = quota

        row_errors = [
            abs(math.fsum(row) - rest) for row, rest in zip(matrix, rests)
        ]
        if max(row_errors, default=0.0) <= 1e-8:
            break
    else:
        raise ValueError("could not balance quarter rest quotas")

    return [
        [matrix[player_index][quarter] for player_index in range(len(rests))]
        for quarter in range(QUARTERS)
    ]


def _split_tape_block(start, duration, quarter_start, seats):
    """Map a contiguous seat-tape block into quarter-clock rest intervals."""
    pieces = []
    cursor = _snap_tape_boundary(start)
    end = start + duration
    end = _snap_tape_boundary(end)
    while cursor < end - INTERVAL_TOLERANCE:
        seat_start = math.floor(cursor / QUARTER_MINUTES) * QUARTER_MINUTES
        seat_end = min(seat_start + QUARTER_MINUTES, seats * QUARTER_MINUTES)
        piece_end = min(end, seat_end)
        on = cursor - seat_start
        off = piece_end - seat_start
        if off - on > INTERVAL_TOLERANCE:
            pieces.append((round(quarter_start + on, 9), round(quarter_start + off, 9)))
        cursor = piece_end
    return pieces


def _snap_tape_boundary(value):
    nearest = round(value / QUARTER_MINUTES) * QUARTER_MINUTES
    return float(nearest) if abs(value - nearest) <= INTERVAL_TOLERANCE else value


def _lay_quarter(rest_intervals, quotas, quarter, rng):
    """Lay one quarter's quotas onto seat tape and collect clock intervals."""
    seats = len(quotas) - ON_FIELD
    if any(quota > QUARTER_MINUTES + INTERVAL_TOLERANCE for quota in quotas):
        raise ValueError("a quarter rest quota exceeds one quarter")
    nonzero = [index for index, quota in enumerate(quotas) if quota > INTERVAL_TOLERANCE]
    rng.shuffle(nonzero)
    if quarter == 0:
        # This puts the largest rests first; the shuffle only randomizes ties.
        nonzero.sort(key=lambda index: quotas[index], reverse=True)

    cursor = 0.0
    quarter_start = quarter * QUARTER_MINUTES
    tape_end = seats * QUARTER_MINUTES
    for position, index in enumerate(nonzero):
        quota = tape_end - cursor if position == len(nonzero) - 1 else quotas[index]
        rest_intervals[index].extend(
            _split_tape_block(cursor, quota, quarter_start, seats=seats)
        )
        cursor += quota

    boundaries = {quarter_start, quarter_start + QUARTER_MINUTES}
    for index in range(len(quotas)):
        for on, off in rest_intervals[index]:
            if quarter_start <= on <= quarter_start + QUARTER_MINUTES:
                boundaries.add(on)
            if quarter_start <= off <= quarter_start + QUARTER_MINUTES:
                boundaries.add(off)
    points = sorted(boundaries)
    for left, right in zip(points, points[1:]):
        midpoint = (left + right) / 2
        resting_count = sum(
            any(on <= midpoint < off for on, off in intervals)
            for intervals in rest_intervals
        )
        if resting_count != seats:
            raise ValueError(
                f"quarter {quarter + 1} tape has {resting_count} resting players "
                f"instead of {seats} at minute {midpoint}"
            )


def _merge_intervals(intervals):
    """Sort intervals and merge overlapping or touching intervals."""
    merged = []
    for on, off in sorted(intervals):
        if off - on <= INTERVAL_TOLERANCE:
            continue
        if merged and on <= merged[-1][1] + INTERVAL_TOLERANCE:
            merged[-1] = (merged[-1][0], max(merged[-1][1], off))
        else:
            merged.append((on, off))
    return merged


def _complement(intervals):
    """Return the on-ground complement of rest intervals on the game clock."""
    on_ground = []
    cursor = 0.0
    for on, off in intervals:
        if on - cursor > INTERVAL_TOLERANCE:
            on_ground.append((cursor, on))
        cursor = max(cursor, off)
    if GAME_MINUTES - cursor > INTERVAL_TOLERANCE:
        on_ground.append((cursor, float(GAME_MINUTES)))
    return on_ground


def build_windows(team_players, rng):
    """Build one team's on-ground windows from player time-on-ground percentages.

    Return ``{player_name: [(on, off), ...]}`` on the continuous clock from
    0 to 80 minutes. Intervals are half-open: ``[on, off)``.
    """
    if len(team_players) < ON_FIELD:
        raise ValueError(
            f"A team needs at least {ON_FIELD} players; got {len(team_players)}"
        )

    names = [player.get("name") for player in team_players]
    if any(name is None for name in names):
        raise ValueError("every player must have a name")
    if len(set(names)) != len(names):
        raise ValueError("player names must be unique within a team")

    seats = len(team_players) - ON_FIELD
    if seats == 0:
        return {name: [(0.0, float(GAME_MINUTES))] for name in names}

    rests, _ = _rescale_rests(team_players, seats)
    quotas_by_quarter = _quarter_quotas(rests, seats, rng)
    rest_intervals = [[] for _ in team_players]

    for quarter, quotas in enumerate(quotas_by_quarter):
        _lay_quarter(rest_intervals, quotas, quarter, rng)

    windows = {}
    for name, intervals in zip(names, rest_intervals):
        merged_rests = _merge_intervals(intervals)
        windows[name] = _complement(merged_rests)
    return windows