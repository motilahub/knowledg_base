"""add AI chat history

Revision ID: 20260730_004
Revises: 20260729_003
Create Date: 2026-07-30 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '20260730_004'
down_revision: str | Sequence[str] | None = '20260729_003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        't_ai_chat_conversations',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('knowledge_base_id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['knowledge_base_id'],
            ['knowledge_bases.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_t_ai_chat_conversations_knowledge_base_id',
        't_ai_chat_conversations',
        ['knowledge_base_id'],
    )
    op.create_index(
        'ix_t_ai_chat_conversations_updated_at',
        't_ai_chat_conversations',
        ['updated_at'],
    )
    op.create_table(
        't_ai_chat_messages',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('conversation_id', sa.Uuid(), nullable=False),
        sa.Column('sequence', sa.Integer(), nullable=False),
        sa.Column('role', sa.String(length=16), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column(
            'citations',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            'evaluation',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column('provider', sa.String(length=32), nullable=True),
        sa.Column('model', sa.String(length=255), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('user', 'assistant')",
            name='ck_ai_chat_messages_role',
        ),
        sa.ForeignKeyConstraint(
            ['conversation_id'],
            ['t_ai_chat_conversations.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'conversation_id',
            'sequence',
            name='uq_ai_chat_messages_sequence',
        ),
    )
    op.create_index(
        'ix_t_ai_chat_messages_conversation_id',
        't_ai_chat_messages',
        ['conversation_id'],
    )


def downgrade() -> None:
    op.drop_index(
        'ix_t_ai_chat_messages_conversation_id',
        table_name='t_ai_chat_messages',
    )
    op.drop_table('t_ai_chat_messages')
    op.drop_index(
        'ix_t_ai_chat_conversations_updated_at',
        table_name='t_ai_chat_conversations',
    )
    op.drop_index(
        'ix_t_ai_chat_conversations_knowledge_base_id',
        table_name='t_ai_chat_conversations',
    )
    op.drop_table('t_ai_chat_conversations')
