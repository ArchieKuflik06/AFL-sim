import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import MetaData, select
# Only the postgresql dialect's insert supports ON CONFLICT.
from sqlalchemy.dialects.postgresql import insert

from loaders.Cleaning import clean, INT_MAP, FLOAT_MAP
from loaders.Db import get_engine


# Stored in every `source` column so another data source can't collide with these IDs.
SOURCE = "afl"
RAW_DIR = Path("data/raw/fitzroy")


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

    Returns ({AFL player ID: our players.id}, number of players created).
    The count is a health check: for a later season it should only be the new
    players, never a whole roster.
    """
    aliases = tables["player_aliases"]

    existing = {
        src_id: pid
        for pid, src_id in conn.execute(
            select(aliases.c.player_id, aliases.c.source_player_id)
            .where(aliases.c.source == SOURCE)
        )
    }

    created = 0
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
        created += 1
    return existing, created


def upsert_matches(conn, tables, df, club_ids):
    """Insert or update one row per match in this file, and return {AFL match ID: matches.id}.

    Existing matches are overwritten so a corrected re-export replaces old values.
    Only the matches in this file are returned.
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
    in_file = [r["source_match_id"] for r in rows]
    found = conn.execute(
        select(m.c.id, m.c.source_match_id)
        .where(m.c.source == SOURCE, m.c.source_match_id.in_(in_file))
    )
    return {src_id: mid for mid, src_id in found}


def upsert_stats(conn, tables, df, club_ids, player_ids, match_ids):
    """Insert or update one stat row per (match, player).

    Uses the lookup dicts from the earlier steps to fill the three foreign keys.
    A stat column missing from this export is stored as NULL.
    """
    rows = []
    for r in df.to_dict("records"):
        row = {
            "match_id": match_ids[r["providerId"]],
            "player_id": player_ids[r["player.playerId"]],
            "club_id": club_ids[r["team.name"]],
            "position": r.get("player.player.position"),
            "jumper_number": to_int(r.get("player.jumperNumber")),
        }
        # clean() already renamed columns, so mapping values are the keys to read.
        # .get() returns None for a column this export doesn't have.
        for col in INT_MAP.values():
            row[col] = to_int(r.get(col))
        for col in FLOAT_MAP.values():
            row[col] = to_float(r.get(col))
        rows.append(row)

    stmt = insert(tables["player_match_stats"])
    update_cols = [c for c in rows[0] if c not in ("match_id", "player_id")]
    stmt = stmt.on_conflict_do_update(
        index_elements=["match_id", "player_id"],
        set_={c: stmt.excluded[c] for c in update_cols},
    )
    conn.execute(stmt, rows)


def _reflect(engine):
    """Read the table definitions from Postgres, so migrations stay the single source of truth."""
    meta = MetaData()
    meta.reflect(bind=engine)
    return meta.tables


def load(csv_path, engine=None, tables=None):
    """Load one exported CSV into Postgres: clean it, then upsert in one transaction.

    Safe to rerun: every step is an upsert, and a failure rolls back this file only.
    engine and tables can be passed in so load_many doesn't rebuild them per file.
    Returns a small summary dict.
    """
    engine = engine or get_engine()
    tables = tables if tables is not None else _reflect(engine)

    raw = pd.read_csv(csv_path)

    # Match IDs embed the season (CD_M20240140001 -> 2024). The folder name must agree,
    # otherwise a mislabelled file would silently overwrite another season's rows.
    # Checked on the raw data, before clean() can drop anything.
    file_year = Path(csv_path).parent.name
    ids_year = set(raw["providerId"].str[4:8])
    if ids_year != {file_year}:
        raise ValueError(
            f"{csv_path}: match IDs are for {sorted(ids_year)}, folder says {file_year}"
        )

    df = clean(raw)
    if df.empty:
        print(f"{csv_path}: no finished matches, skipped")
        return {"rows": 0, "matches": 0, "new_players": 0}

    
    with engine.begin() as conn:
        # Foreign keys dictate this order.
        club_ids = upsert_clubs(conn, tables, df)
        player_ids, new_players = upsert_players(conn, tables, df)
        match_ids = upsert_matches(conn, tables, df, club_ids)
        upsert_stats(conn, tables, df, club_ids, player_ids, match_ids)

    summary = {"rows": len(df), "matches": len(match_ids), "new_players": new_players}
    print(f"{csv_path}: {summary['rows']} stat rows, "
          f"{summary['matches']} matches, {summary['new_players']} new players")
    return summary


def load_many(csv_paths):
    """Load several files in order, one transaction each, and return the paths that failed.

    A failure in one file doesn't stop the others, since each file commits or
    rolls back on its own.
    """
    engine = get_engine()
    tables = _reflect(engine)

    failed = []
    for path in csv_paths:
        try:
            load(path, engine=engine, tables=tables)
        except Exception as exc:
            print(f"{path}: FAILED ({type(exc).__name__}: {exc})")
            failed.append(path)
    return failed


if __name__ == "__main__":
    # Paths given on the command line win; otherwise load every season on disk.
    paths = sys.argv[1:] or sorted(str(p) for p in RAW_DIR.glob("*/*.csv"))
    if not paths:
        sys.exit(f"No CSV files found under {RAW_DIR}")

    failed = load_many(paths)
    if failed:
        sys.exit(f"{len(failed)} file(s) failed: {failed}")