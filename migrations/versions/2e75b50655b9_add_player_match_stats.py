"""add player_match_stats

Revision ID: 2e75b50655b9
Revises: c9aa186863ec
Create Date: 2026-12-06 15:05:59.105250

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '2e75b50655b9'
down_revision: Union[str, Sequence[str], None] = 'c9aa186863ec'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Hardcoded on purpose: a migration is history and must not import app code that may change later.
INT_STATS = [
    "goals", "behinds", "kicks", "handballs", "disposals", "marks", "bounces",
    "tackles", "contested_possessions", "uncontested_possessions",
    "inside_50s", "marks_inside_50", "contested_marks", "hitouts",
    "one_percenters", "clangers", "frees_for", "frees_against",
    "rebound_50s", "goal_assists", "turnovers", "intercepts",
    "tackles_inside_50", "shots_at_goal", "score_involvements",
    "centre_clearances", "stoppage_clearances", "total_clearances",
    "effective_disposals", "ground_ball_gets", "pressure_acts", "spoils",
    "intercept_marks", "hitouts_to_advantage", "dream_team_points",
]
FLOAT_STATS = ["time_on_ground_pct", "metres_gained", "rating_points"]


def upgrade():
    op.add_column("matches", sa.Column("venue", sa.Text))
    op.create_table(
        "player_match_stats",
        sa.Column("match_id", sa.Integer, sa.ForeignKey("matches.id"), nullable=False),
        sa.Column("player_id", sa.Integer, sa.ForeignKey("players.id"), nullable=False),
        sa.Column("club_id", sa.Integer, sa.ForeignKey("clubs.id"), nullable=False),
        sa.Column("position", sa.Text),
        sa.Column("jumper_number", sa.Integer),
        *[sa.Column(n, sa.Float) for n in FLOAT_STATS],
        *[sa.Column(n, sa.Integer) for n in INT_STATS],
        sa.Column("extra", postgresql.JSONB),
        sa.PrimaryKeyConstraint("match_id", "player_id"),
    )
    op.create_index("ix_pms_player_id", "player_match_stats", ["player_id"])


def downgrade():
    op.drop_index("ix_pms_player_id", table_name="player_match_stats")
    op.drop_table("player_match_stats")
    op.drop_column("matches", "venue")
