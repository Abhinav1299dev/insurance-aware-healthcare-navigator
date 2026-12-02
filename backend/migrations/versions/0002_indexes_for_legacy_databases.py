"""Add the foreign-key indexes that pre-migration databases lack.

Databases created by create_all() before migrations existed were stamped at
0001 without these two indexes. Fresh databases already have them from 0001,
so they are created only if missing.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_recommendations_policy_id", "recommendations", ["policy_id"], if_not_exists=True)
    op.create_index("ix_feedback_recommendation_id", "feedback", ["recommendation_id"], if_not_exists=True)


def downgrade() -> None:
    # 0001 creates these indexes for fresh databases, so they stay after a downgrade.
    pass
