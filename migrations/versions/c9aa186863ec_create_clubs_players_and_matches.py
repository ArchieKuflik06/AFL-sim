"""create clubs players and matches

Revision ID: c9aa186863ec
Revises: 
Create Date: 2026-12-06 11:40:47.140764

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c9aa186863ec'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.create_table(
        "clubs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.Text, nullable=False, unique=True),
        sa.Column("abbreviation", sa.Text),
    )
    op.create_table(
        "players",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("full_name", sa.Text, nullable=False),
        sa.Column("date_of_birth", sa.Date),
    )
    op.create_table(
        "player_aliases",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("player_id", sa.Integer, sa.ForeignKey("players.id"), nullable=False),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("source_player_id", sa.Text, nullable=False),
        sa.UniqueConstraint("source", "source_player_id"),
    )
    op.create_table(
        "matches",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("source_match_id", sa.Text, nullable=False),
        sa.Column("season", sa.Integer, nullable=False),
        sa.Column("round", sa.Text),
        sa.Column("played_at", sa.DateTime(timezone=True)),
        sa.Column("home_club_id", sa.Integer, sa.ForeignKey("clubs.id"), nullable=False),
        sa.Column("away_club_id", sa.Integer, sa.ForeignKey("clubs.id"), nullable=False),
        sa.Column("home_score", sa.Integer),
        sa.Column("away_score", sa.Integer),
        sa.UniqueConstraint("source", "source_match_id"),
    )


def downgrade():
    op.drop_table("matches")
    op.drop_table("player_aliases")
    op.drop_table("players")
    op.drop_table("clubs")