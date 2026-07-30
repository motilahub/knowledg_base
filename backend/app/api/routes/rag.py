import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models.knowledge_base import KnowledgeBase
from app.schemas.rag import (
    RagAnswerRequest,
    RagAnswerResponse,
    RagEvaluationRequest,
    RagEvaluationResponse,
    RagQueryRequest,
    RagRetrieveResponse,
)
from app.services.embedding import EmbeddingError
from app.services.llm import LlmConfigurationError, LlmRequestError
from app.services.rag import answer_question, evaluate_retrieval, retrieve_response
from app.services.reranker import RerankError

router = APIRouter()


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


def _ensure_knowledge_base(knowledge_base_id: uuid.UUID, session: Session) -> None:
    if session.get(KnowledgeBase, knowledge_base_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='知识库不存在。',
        )
