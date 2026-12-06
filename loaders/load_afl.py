import pandas as pd
from sqlalchemy import MetaData, select
# Only the postgresql dialect's insert supports ON CONFLICT.
from sqlalchemy.dialects.postgresql import insert

from loaders.Cleaning import clean, INT_MAP, FLOAT_MAP
from loaders.db import get_engine


# Stored in every `source` column so another data source can't collide with these IDs.
SOURCE = "afl"


def to_int(v):
    """Convert a pandas value to a plain Python int, keeping None as None (NULL).

    pandas yields numpy numbers, which the database driver can reject, and
    missing values must stay NULL rather than become 0.
    """
    return None if v is None else int(v)


def to_float(v):
    """Same as to_int, but for floats."""
    return None if v is None else float(v)


def upsert_clubs(conn, tables, df):
    """Make sure every club in the data exists, and return {club name: club id}.

    The returned IDs are needed as foreign keys by matches and stats.
    """
    names = sorted(df["team.name"].unique())
    stmt = insert(tables["clubs"]).on_conflict_do_nothing(index_elements=["name"])
    conn.execute(stmt, [{"name": n} for n in names])

    rows = conn.execute(select(tables["clubs"].c.id, tables["clubs"].c.name))
    return {name: club_id for club_id, name in rows}


def upsert_players(conn, tables, df):
    """Create a player and alias row for every unseen AFL player ID.

    Returns {AFL player ID: our players.id}, so stats can reference players
    without ever storing the source's ID outside player_aliases.
    """
    aliases = tables["player_aliases"]

    existing = {
        src_id: pid
        for pid, src_id in conn.execute(
            select(aliases.c.player_id, aliases.c.source_player_id)
            .where(aliases.c.source == SOURCE)
        )
    }

    for r in df.drop_duplicates("player.playerId").to_dict("records"):
        src_id = r["player.playerId"]
        if src_id in existing:
            continue

        name = f'{r["player.givenName"]} {r["player.surname"]}'
        pid = conn.execute(
            insert(tables["players"]).values(full_name=name)
            .returning(tables["players"].c.id)
        ).scalar_one()

        conn.execute(insert(aliases).values(
            player_id=pid, source=SOURCE, source_player_id=src_id))
        existing[src_id] = pid
    return existing


def upsert_matches(conn, tables, df, club_ids):
    """Insert or update one row per match, and return {AFL match ID: matches.id}.

    Existing matches are overwritten so a corrected re-export replaces old values.
    """
    rows = []
    for r in df.drop_duplicates("providerId").to_dict("records"):
        played_at = pd.Timestamp(r["utcStartTime"]).to_pydatetime()
        rows.append({
            "source": SOURCE,
            "source_match_id": r["providerId"],
            "season": played_at.year,  # valid because AFL seasons don't span New Year
            "round": r["round.name"],
            "played_at": played_at,
            "venue": r["venue.name"],
            "home_club_id": club_ids[r["home.team.name"]],
            "away_club_id": club_ids[r["away.team.name"]],
        })
    m = tables["matches"]
    stmt = insert(m)
    stmt = stmt.on_conflict_do_update(
        index_elements=["source", "source_match_id"],
        set_={c: stmt.excluded[c] for c in
              ("round", "played_at", "venue", "home_club_id", "away_club_id")},
    )
    conn.execute(stmt, rows)
    # Scores are left empty: this source has none.
    found = conn.execute(select(m.c.id, m.c.source_match_id).where(m.c.source == SOURCE))
    return {src_id: mid for mid, src_id in found}


def upsert_stats(conn, tables, df, club_ids, player_ids, match_ids):
    """Insert or update one stat row per (match, player).

    Uses the lookup dicts from the earlier steps to fill the three foreign keys.
    """
    rows = []
    for r in df.to_dict("records"):
        row = {
            "match_id": match_ids[r["providerId"]],
            "player_id": player_ids[r["player.playerId"]],
            "club_id": club_ids[r["team.name"]],
            "position": r["player.player.position"],
            "jumper_number": to_int(r["player.jumperNumber"]),
        }
        # clean() already renamed columns, so mapping values are the keys to read.
        for col in INT_MAP.values():
            row[col] = to_int(r[col])
        for col in FLOAT_MAP.values():
            row[col] = to_float(r[col])
        rows.append(row)

    stmt = insert(tables["player_match_stats"])
    update_cols = [c for c in rows[0] if c not in ("match_id", "player_id")]
    stmt = stmt.on_conflict_do_update(
        index_elements=["match_id", "player_id"],
        set_={c: stmt.excluded[c] for c in update_cols},
    )
    conn.execute(stmt, rows)


def load(csv_path):
    """Load one exported CSV into Postgres: clean it, then upsert in one transaction.

    Safe to rerun: every step is an upsert, and a failure rolls everything back.
    """
    engine = get_engine()
    meta = MetaData()
    # Reflection reads table definitions from Postgres, so migrations stay the
    # single source of truth.
    meta.reflect(bind=engine)
    tables = meta.tables

    df = clean(pd.read_csv(csv_path))

    with engine.begin() as conn:
        # Foreign keys dictate this order.
        club_ids = upsert_clubs(conn, tables, df)
        player_ids = upsert_players(conn, tables, df)
        match_ids = upsert_matches(conn, tables, df, club_ids)
        upsert_stats(conn, tables, df, club_ids, player_ids, match_ids)
    print(f"loaded {len(df)} stat rows, {len(match_ids)} matches")


if __name__ == "__main__":
    load("data/raw/fitzroy/2024/afl_stats_2024.csv")