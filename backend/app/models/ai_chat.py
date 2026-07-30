import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.knowledge_base import KnowledgeBase


class AiChatConversation(Base):
    __tablename__ = 't_ai_chat_conversations'

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    knowledge_base_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey('knowledge_bases.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        index=True,
    )

    knowledge_base: Mapped['KnowledgeBase'] = relationship(
        back_populates='chat_conversations'
    )
    messages: Mapped[list['AiChatMessage']] = relationship(
        back_populates='conversation',
        cascade='all, delete-orphan',
        order_by='AiChatMessage.sequence',
    )


class AiChatMessage(Base):
    __tablename__ = 't_ai_chat_messages'
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'assistant')",
            name='ck_ai_chat_messages_role',
        ),
        UniqueConstraint(
            'conversation_id',
            'sequence',
            name='uq_ai_chat_messages_sequence',
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey('t_ai_chat_conversations.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    evaluation: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    query_analysis: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    scope_assessment: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    conversation: Mapped['AiChatConversation'] = relationship(
        back_populates='messages'
    )
