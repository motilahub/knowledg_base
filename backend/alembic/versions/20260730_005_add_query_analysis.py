"""add query analysis

Revision ID: 20260730_005
Revises: 20260730_004
Create Date: 2026-07-30
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '20260730_005'
down_revision: str | None = '20260730_004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        't_ai_chat_messages',
        sa.Column('query_analysis', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('t_ai_chat_messages', 'query_analysis')
