import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.db.session import get_db_session
from app.models.ai_chat import AiChatConversation, AiChatMessage
from app.models.knowledge_base import KnowledgeBase
from app.schemas.rag import (
    RagAnswerRequest,
    RagAnswerResponse,
    RagConversationAnswerRequest,
    RagConversationAnswerResponse,
    RagConversationCreate,
    RagConversationDetail,
    RagConversationMessageResponse,
    RagConversationSummary,
    RagEvaluationRequest,
    RagEvaluationResponse,
    RagHistoryMessage,
    RagQueryRequest,
    RagRetrieveResponse,
)
from app.services.embedding import EmbeddingError
from app.services.llm import LlmConfigurationError, LlmRequestError
from app.services.rag import answer_question, evaluate_retrieval, retrieve_response
from app.services.reranker import RerankError

router = APIRouter()
settings = get_settings()
CONVERSATION_TITLE_MAX_CHARS = 40


@router.get('/conversations', response_model=list[RagConversationSummary])
def list_conversations(
    knowledge_base_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(
        default=settings.rag_conversation_list_limit,
        ge=1,
        le=settings.rag_conversation_list_limit,
    ),
    session: Session = Depends(get_db_session),
) -> list[RagConversationSummary]:
    statement = (
        select(
            AiChatConversation,
            KnowledgeBase.name,
            func.count(AiChatMessage.id),
        )
        .join(KnowledgeBase, KnowledgeBase.id == AiChatConversation.knowledge_base_id)
        .outerjoin(
            AiChatMessage,
            AiChatMessage.conversation_id == AiChatConversation.id,
        )
        .group_by(AiChatConversation.id, KnowledgeBase.name)
        .order_by(AiChatConversation.updated_at.desc())
        .limit(limit)
    )
    if knowledge_base_id is not None:
        statement = statement.where(
            AiChatConversation.knowledge_base_id == knowledge_base_id
        )
    return [
        _conversation_summary(conversation, knowledge_base_name, message_count)
        for conversation, knowledge_base_name, message_count
        in session.execute(statement)
    ]


@router.post(
    '/conversations',
    response_model=RagConversationSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: RagConversationCreate,
    session: Session = Depends(get_db_session),
) -> RagConversationSummary:
    knowledge_base = _ensure_knowledge_base(payload.knowledge_base_id, session)
    conversation = AiChatConversation(
        knowledge_base_id=knowledge_base.id,
        title='新对话',
    )
    session.add(conversation)
    session.commit()
    session.refresh(conversation)
    return _conversation_summary(conversation, knowledge_base.name, 0)


@router.get('/conversations/{conversation_id}', response_model=RagConversationDetail)
def get_conversation(
    conversation_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> RagConversationDetail:
    conversation = session.scalar(
        select(AiChatConversation)
        .options(
            joinedload(AiChatConversation.knowledge_base),
            selectinload(AiChatConversation.messages),
        )
        .where(AiChatConversation.id == conversation_id)
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail='对话不存在。')
    return RagConversationDetail(
        **_conversation_summary(
            conversation,
            conversation.knowledge_base.name,
            len(conversation.messages),
        ).model_dump(),
        messages=[_message_response(item) for item in conversation.messages],
    )


@router.delete(
    '/conversations/{conversation_id}',
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> Response:
    conversation = session.get(AiChatConversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail='对话不存在。')
    session.delete(conversation)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    '/conversations/{conversation_id}/answer',
    response_model=RagConversationAnswerResponse,
)
async def answer_conversation(
    conversation_id: uuid.UUID,
    payload: RagConversationAnswerRequest,
    session: Session = Depends(get_db_session),
) -> RagConversationAnswerResponse:
    conversation = session.get(AiChatConversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail='对话不存在。')

    history = _conversation_history(conversation.id, session)
    next_sequence = session.scalar(
        select(func.coalesce(func.max(AiChatMessage.sequence), 0)).where(
            AiChatMessage.conversation_id == conversation.id
        )
    ) + 1
    now = datetime.now(timezone.utc)
    user_message = AiChatMessage(
        conversation_id=conversation.id,
        sequence=next_sequence,
        role='user',
        content=payload.query,
    )
    if not history:
        conversation.title = _conversation_title(payload.query)
    conversation.updated_at = now
    session.add(user_message)
    session.commit()
    session.refresh(user_message)

    try:
        result = await answer_question(
            conversation.knowledge_base_id,
            payload.query,
            history,
            payload.top_k,
        )
    except (EmbeddingError, RerankError, LlmRequestError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except LlmConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    assistant_message = AiChatMessage(
        conversation_id=conversation.id,
        sequence=next_sequence + 1,
        role='assistant',
        content=result.answer,
        citations=[item.model_dump(mode='json') for item in result.citations],
        evaluation=result.evaluation.model_dump(mode='json'),
        provider=result.provider,
        model=result.model,
    )
    conversation.updated_at = datetime.now(timezone.utc)
    session.add(assistant_message)
    session.commit()
    session.refresh(assistant_message)
    return RagConversationAnswerResponse(
        **result.model_dump(),
        conversation_id=conversation.id,
        conversation_title=conversation.title,
        user_message_id=user_message.id,
        assistant_message_id=assistant_message.id,
    )


@router.post('/retrieve', response_model=RagRetrieveResponse)
async def retrieve(
    payload: RagQueryRequest,
    session: Session = Depends(get_db_session),
) -> RagRetrieveResponse:
    _ensure_knowledge_base(payload.knowledge_base_id, session)
    try:
        return await retrieve_response(
            payload.knowledge_base_id,
            payload.query.strip(),
            payload.top_k,
        )
    except (EmbeddingError, RerankError, LlmRequestError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except LlmConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.post('/answer', response_model=RagAnswerResponse)
async def answer(
    payload: RagAnswerRequest,
    session: Session = Depends(get_db_session),
) -> RagAnswerResponse:
    _ensure_knowledge_base(payload.knowledge_base_id, session)
    try:
        return await answer_question(
            payload.knowledge_base_id,
            payload.query.strip(),
            payload.history,
            payload.top_k,
        )
    except (EmbeddingError, RerankError, LlmRequestError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except LlmConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.post('/evaluate', response_model=RagEvaluationResponse)
async def evaluate(
    payload: RagEvaluationRequest,
    session: Session = Depends(get_db_session),
) -> RagEvaluationResponse:
    _ensure_knowledge_base(payload.knowledge_base_id, session)
    try:
        return await evaluate_retrieval(
            payload.knowledge_base_id,
            payload.query.strip(),
            payload.expected_chunk_ids,
            payload.top_k,
        )
    except (EmbeddingError, RerankError, LlmRequestError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except LlmConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


def _conversation_summary(
    conversation: AiChatConversation,
    knowledge_base_name: str,
    message_count: int,
) -> RagConversationSummary:
    return RagConversationSummary(
        id=conversation.id,
        knowledge_base_id=conversation.knowledge_base_id,
        knowledge_base_name=knowledge_base_name,
        title=conversation.title,
        message_count=message_count,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


def _message_response(message: AiChatMessage) -> RagConversationMessageResponse:
    return RagConversationMessageResponse(
        id=message.id,
        sequence=message.sequence,
        role=message.role,
        content=message.content,
        citations=message.citations or [],
        evaluation=message.evaluation,
        provider=message.provider,
        model=message.model,
        created_at=message.created_at,
    )


def _conversation_history(
    conversation_id: uuid.UUID,
    session: Session,
) -> list[RagHistoryMessage]:
    messages = list(
        session.scalars(
            select(AiChatMessage)
            .where(AiChatMessage.conversation_id == conversation_id)
            .order_by(AiChatMessage.sequence.desc())
            .limit(settings.rag_history_max_messages)
        )
    )
    return [
        RagHistoryMessage(role=message.role, content=message.content)
        for message in reversed(messages)
    ]


def _conversation_title(query: str) -> str:
    normalized = ' '.join(query.split())
    if len(normalized) <= CONVERSATION_TITLE_MAX_CHARS:
        return normalized
    return f'{normalized[:CONVERSATION_TITLE_MAX_CHARS]}...'


def _ensure_knowledge_base(
    knowledge_base_id: uuid.UUID,
    session: Session,
) -> KnowledgeBase:
    knowledge_base = session.get(KnowledgeBase, knowledge_base_id)
    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='知识库不存在。',
        )
    return knowledge_base
