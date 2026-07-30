from collections.abc import AsyncIterator
from datetime import datetime, timezone
import json
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased, joinedload, selectinload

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
    RagRecommendedQuestion,
    RagRetrieveResponse,
)
from app.services.embedding import EmbeddingError
from app.services.llm import (
    LlmConfigurationError,
    LlmRequestError,
    chat_completion_stream,
)
from app.services.query_understanding import QueryUnderstandingError
from app.services.query_scope import QueryScopeError
from app.services.rag import (
    answer_question,
    build_answer_response,
    evaluate_retrieval,
    prepare_answer,
    rank_candidates,
    retrieve_candidates_for_query,
    retrieve_response,
)
from app.services.rag_workflow import execute_rag_workflow, stream_rag_workflow
from app.services.reranker import RerankError

router = APIRouter()
settings = get_settings()
logger = logging.getLogger(__name__)
CONVERSATION_TITLE_MAX_CHARS = 40
ANSWER_PROGRESS_TOTAL_STEPS = 6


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


@router.get('/recommendations', response_model=list[RagRecommendedQuestion])
def list_recommended_questions(
    knowledge_base_id: uuid.UUID = Query(),
    session: Session = Depends(get_db_session),
) -> list[RagRecommendedQuestion]:
    _ensure_knowledge_base(knowledge_base_id, session)
    user_message = aliased(AiChatMessage)
    assistant_message = aliased(AiChatMessage)
    score = assistant_message.evaluation['max_relevance_score'].as_float()
    maximum_score = func.max(score).label('max_relevance_score')
    statement = (
        select(user_message.content, maximum_score)
        .join(
            assistant_message,
            and_(
                assistant_message.conversation_id == user_message.conversation_id,
                assistant_message.sequence == user_message.sequence + 1,
                assistant_message.role == 'assistant',
            ),
        )
        .join(
            AiChatConversation,
            AiChatConversation.id == user_message.conversation_id,
        )
        .where(
            AiChatConversation.knowledge_base_id == knowledge_base_id,
            user_message.role == 'user',
            assistant_message.evaluation.is_not(None),
            assistant_message.provider.is_not(None),
            func.length(assistant_message.content) > 0,
            score > settings.rag_recommendation_threshold,
        )
        .group_by(user_message.content)
        .order_by(func.random())
        .limit(settings.rag_recommendation_limit)
    )
    return [
        RagRecommendedQuestion(
            question=question,
            max_relevance_score=round(float(relevance_score), 4),
        )
        for question, relevance_score in session.execute(statement)
    ]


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
    knowledge_base = _ensure_knowledge_base(conversation.knowledge_base_id, session)

    history, user_message, next_sequence = _start_conversation_answer(
        conversation,
        payload,
        session,
    )

    try:
        if settings.rag_langgraph_enabled:
            result = await execute_rag_workflow(
                conversation.knowledge_base_id,
                knowledge_base.name,
                knowledge_base.description,
                payload.query,
                history,
                payload.top_k,
            )
        else:
            result = await answer_question(
                conversation.knowledge_base_id,
                payload.query,
                history,
                payload.top_k,
            )
    except (
        EmbeddingError,
        QueryScopeError,
        QueryUnderstandingError,
        RerankError,
        LlmRequestError,
    ) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except LlmConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return _finish_conversation_answer(
        conversation,
        user_message,
        next_sequence,
        result,
        session,
    )


@router.post('/conversations/{conversation_id}/answer/stream')
async def stream_conversation_answer(
    conversation_id: uuid.UUID,
    payload: RagConversationAnswerRequest,
    session: Session = Depends(get_db_session),
) -> StreamingResponse:
    conversation = session.get(AiChatConversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail='对话不存在。')
    knowledge_base = _ensure_knowledge_base(conversation.knowledge_base_id, session)

    history, user_message, next_sequence = _start_conversation_answer(
        conversation,
        payload,
        session,
    )

    async def event_stream() -> AsyncIterator[str]:
        try:
            query_analysis = None
            scope_assessment = None
            if settings.rag_langgraph_enabled:
                prepared = None
                answer = ''
                async for event, event_payload in stream_rag_workflow(
                    conversation.knowledge_base_id,
                    knowledge_base.name,
                    knowledge_base.description,
                    payload.query,
                    history,
                    payload.top_k,
                ):
                    if event == 'workflow_result':
                        prepared, answer, query_analysis, scope_assessment = event_payload
                    else:
                        yield _stream_event(event, event_payload)
                if prepared is None or not answer:
                    raise LlmRequestError('LangGraph 未返回完整回答。')
            else:
                yield _progress_event(1, '范围判断已关闭', 'completed', 17)
                yield _progress_event(2, '语义理解已关闭', 'completed', 33)
                yield _progress_event(3, '正在召回知识点', 'active', 33)
                candidates = await retrieve_candidates_for_query(
                    conversation.knowledge_base_id,
                    payload.query,
                )
                yield _progress_event(4, '正在进行 Rerank 重排', 'active', 50)
                ranked, rerank_applied = await rank_candidates(
                    payload.query,
                    candidates,
                    payload.top_k,
                )
                prepared = prepare_answer(
                    payload.query,
                    history,
                    ranked,
                    rerank_applied,
                )
                yield _progress_event(5, '正在生成回答', 'active', 67)
                answer_parts: list[str] = []
                if prepared.immediate_answer is not None:
                    answer_parts.append(prepared.immediate_answer)
                    yield _stream_event('delta', {'content': prepared.immediate_answer})
                else:
                    if prepared.request is None:
                        raise LlmRequestError('回答请求未正确生成。')
                    async for content in chat_completion_stream(prepared.request):
                        answer_parts.append(content)
                        yield _stream_event('delta', {'content': content})
                answer = ''.join(answer_parts).strip()
                if not answer:
                    raise LlmRequestError('模型未返回回答内容。')

            yield _progress_event(6, '正在保存回答', 'active', 83)
            result = build_answer_response(
                prepared,
                answer,
                query_analysis,
                scope_assessment,
            )
            response = _finish_conversation_answer(
                conversation,
                user_message,
                next_sequence,
                result,
                session,
            )
            yield _progress_event(6, '回答已完成', 'completed', 100)
            yield _stream_event('result', response.model_dump(mode='json'))
        except (
            EmbeddingError,
            QueryScopeError,
            QueryUnderstandingError,
            RerankError,
            LlmRequestError,
        ) as exc:
            session.rollback()
            yield _stream_event('error', {'detail': str(exc)})
        except LlmConfigurationError as exc:
            session.rollback()
            yield _stream_event('error', {'detail': str(exc)})
        except Exception:
            session.rollback()
            logger.exception('流式知识库问答失败。')
            yield _stream_event('error', {'detail': '知识库问答失败，请稍后重试。'})

    return StreamingResponse(
        event_stream(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
        },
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
    knowledge_base = _ensure_knowledge_base(payload.knowledge_base_id, session)
    try:
        if settings.rag_langgraph_enabled:
            return await execute_rag_workflow(
                payload.knowledge_base_id,
                knowledge_base.name,
                knowledge_base.description,
                payload.query.strip(),
                payload.history,
                payload.top_k,
            )
        return await answer_question(
            payload.knowledge_base_id,
            payload.query.strip(),
            payload.history,
            payload.top_k,
        )
    except (
        EmbeddingError,
        QueryScopeError,
        QueryUnderstandingError,
        RerankError,
        LlmRequestError,
    ) as exc:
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


def _start_conversation_answer(
    conversation: AiChatConversation,
    payload: RagConversationAnswerRequest,
    session: Session,
) -> tuple[list[RagHistoryMessage], AiChatMessage, int]:
    history = _conversation_history(conversation.id, session)
    next_sequence = session.scalar(
        select(func.coalesce(func.max(AiChatMessage.sequence), 0)).where(
            AiChatMessage.conversation_id == conversation.id
        )
    ) + 1
    user_message = AiChatMessage(
        conversation_id=conversation.id,
        sequence=next_sequence,
        role='user',
        content=payload.query,
    )
    if not history:
        conversation.title = _conversation_title(payload.query)
    conversation.updated_at = datetime.now(timezone.utc)
    session.add(user_message)
    session.commit()
    session.refresh(user_message)
    return history, user_message, next_sequence


def _finish_conversation_answer(
    conversation: AiChatConversation,
    user_message: AiChatMessage,
    next_sequence: int,
    result: RagAnswerResponse,
    session: Session,
) -> RagConversationAnswerResponse:
    assistant_message = AiChatMessage(
        conversation_id=conversation.id,
        sequence=next_sequence + 1,
        role='assistant',
        content=result.answer,
        citations=[item.model_dump(mode='json') for item in result.citations],
        evaluation=result.evaluation.model_dump(mode='json'),
        query_analysis=(
            result.query_analysis.model_dump(mode='json')
            if result.query_analysis
            else None
        ),
        scope_assessment=(
            result.scope_assessment.model_dump(mode='json')
            if result.scope_assessment
            else None
        ),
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


def _progress_event(
    step: int,
    label: str,
    event_status: str,
    percent: int,
) -> str:
    return _stream_event(
        'progress',
        {
            'step': step,
            'total': ANSWER_PROGRESS_TOTAL_STEPS,
            'label': label,
            'status': event_status,
            'percent': percent,
        },
    )


def _stream_event(event: str, payload: dict) -> str:
    data = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
    return f'event: {event}\ndata: {data}\n\n'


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
        query_analysis=message.query_analysis,
        scope_assessment=message.scope_assessment,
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
