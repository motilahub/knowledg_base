"""add knowledge bases and document chunks

Revision ID: 20260729_002
Revises: 20260729_001
Create Date: 2026-07-29 13:30:00
"""

from collections.abc import Sequence
import uuid

import sqlalchemy as sa
from alembic import op

revision: str = '20260729_002'
down_revision: str | Sequence[str] | None = '20260729_001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_KNOWLEDGE_BASE_ID = uuid.UUID('00000000-0000-0000-0000-000000000001')


def upgrade() -> None:
    op.create_table(
        'knowledge_bases',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.String(length=1000), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name'),
    )
    op.add_column('documents', sa.Column('knowledge_base_id', sa.Uuid(), nullable=True))
    op.add_column('documents', sa.Column('total_page_count', sa.Integer(), server_default='0', nullable=False))
    op.add_column('documents', sa.Column('ocr_page_count', sa.Integer(), server_default='0', nullable=False))
    op.add_column('documents', sa.Column('chunk_count', sa.Integer(), server_default='0', nullable=False))
    op.add_column('documents', sa.Column('error_message', sa.Text(), nullable=True))
    op.add_column('documents', sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True))
    op.execute(
        sa.text(
            "INSERT INTO knowledge_bases (id, name, description) "
            "VALUES (:id, :name, :description)"
        ).bindparams(
            id=DEFAULT_KNOWLEDGE_BASE_ID,
            name='默认知识库',
            description='系统迁移时创建，用于承接已有文档。',
        )
    )
    op.execute(
        sa.text('UPDATE documents SET knowledge_base_id = :id').bindparams(
            id=DEFAULT_KNOWLEDGE_BASE_ID
        )
    )
    op.alter_column('documents', 'knowledge_base_id', nullable=False)
    op.create_foreign_key(
        'fk_documents_knowledge_base_id',
        'documents',
        'knowledge_bases',
        ['knowledge_base_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.create_index('ix_documents_knowledge_base_id', 'documents', ['knowledge_base_id'])
    op.create_table(
        'document_chunks',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('document_id', sa.Uuid(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('content_hash', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('document_id', 'chunk_index', name='uq_document_chunks_index'),
    )
    op.create_index('ix_document_chunks_document_id', 'document_chunks', ['document_id'])
    op.create_index('ix_document_chunks_content_hash', 'document_chunks', ['content_hash'])


def downgrade() -> None:
    op.drop_index('ix_document_chunks_content_hash', table_name='document_chunks')
    op.drop_index('ix_document_chunks_document_id', table_name='document_chunks')
    op.drop_table('document_chunks')
    op.drop_index('ix_documents_knowledge_base_id', table_name='documents')
    op.drop_constraint('fk_documents_knowledge_base_id', 'documents', type_='foreignkey')
    op.drop_column('documents', 'processed_at')
    op.drop_column('documents', 'error_message')
    op.drop_column('documents', 'chunk_count')
    op.drop_column('documents', 'ocr_page_count')
    op.drop_column('documents', 'total_page_count')
    op.drop_column('documents', 'knowledge_base_id')
    op.drop_table('knowledge_bases')
