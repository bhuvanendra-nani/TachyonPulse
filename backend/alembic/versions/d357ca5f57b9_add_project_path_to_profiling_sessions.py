"""add project_path to profiling sessions

Revision ID: d357ca5f57b9
Revises: d63a3e9568da
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d357ca5f57b9"
down_revision: Union[str, Sequence[str], None] = "d63a3e9568da"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "profiling_sessions",
        sa.Column("project_path", sa.String(length=500), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("profiling_sessions", "project_path")
