"""review: what was handed in and its answers

Revision ID: review0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "review0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "review",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=False),
        sa.Column("level", sa.String(length=64), nullable=False),
        sa.Column("decided_as", sa.String(length=64), nullable=True),
        sa.Column("period_id", sa.Integer(), nullable=True),
        sa.Column(
            "status", sa.String(length=16), nullable=False, server_default="pending"
        ),
        sa.Column("requested_by_id", sa.Integer(), nullable=True),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("decided_by_id", sa.Integer(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("pending_key", sa.String(length=128), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pending_key"),
    )
    op.create_index("ix_review_period_id", "review", ["period_id"])
    op.create_index("ix_review_target", "review", ["target_type", "target_id"])
    op.create_index("ix_review_target_id", "review", ["target_id"])
    op.create_index("ix_review_status", "review", ["status"])
    op.create_index("ix_review_requested_by_id", "review", ["requested_by_id"])


def downgrade():
    op.drop_table("review")
