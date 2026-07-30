import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db_session
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseListResponse,
    KnowledgeBasePagination,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)

router = APIRouter()
settings = get_settings()


def _response(knowledge_base: KnowledgeBase, document_count: int) -> KnowledgeBaseResponse:
    return KnowledgeBaseResponse(
        id=knowledge_base.id,
        name=knowledge_base.name,
        description=knowledge_base.description,
        document_count=document_count,
        created_at=knowledge_base.created_at,
        updated_at=knowledge_base.updated_at,
    )


@router.post('', response_model=KnowledgeBaseResponse, status_code=status.HTTP_201_CREATED)
def create_knowledge_base(
    payload: KnowledgeBaseCreate,
    session: Session = Depends(get_db_session),
) -> KnowledgeBaseResponse:
    knowledge_base = KnowledgeBase(
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
    )
    if not knowledge_base.name:
        raise HTTPException(status_code=400, detail='知识库名称不能为空。')
    try:
        session.add(knowledge_base)
        session.commit()
        session.refresh(knowledge_base)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail='知识库名称已存在。') from exc
    return _response(knowledge_base, 0)


@router.get('/options', response_model=list[KnowledgeBaseResponse])
def list_knowledge_base_options(
    session: Session = Depends(get_db_session),
) -> list[KnowledgeBaseResponse]:
    statement = (
        select(KnowledgeBase, func.count(Document.id))
        .outerjoin(Document, Document.knowledge_base_id == KnowledgeBase.id)
        .group_by(KnowledgeBase.id)
        .order_by(KnowledgeBase.created_at.asc())
    )
    return [
        _response(knowledge_base, document_count)
        for knowledge_base, document_count in session.execute(statement)
    ]


@router.get('', response_model=KnowledgeBaseListResponse)
def list_knowledge_bases(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(
        default=settings.knowledge_base_list_default_limit,
        ge=1,
        le=settings.knowledge_base_list_max_limit,
    ),
    keyword: str | None = Query(default=None, max_length=128),
    session: Session = Depends(get_db_session),
) -> KnowledgeBaseListResponse:
    statement = select(KnowledgeBase, func.count(Document.id)).outerjoin(
        Document,
        Document.knowledge_base_id == KnowledgeBase.id,
    )
    count_statement = select(func.count(KnowledgeBase.id))
    normalized_keyword = keyword.strip() if keyword else ''
    if normalized_keyword:
        keyword_filter = or_(
            KnowledgeBase.name.ilike(f'%{normalized_keyword}%'),
            KnowledgeBase.description.ilike(f'%{normalized_keyword}%'),
        )
        statement = statement.where(keyword_filter)
        count_statement = count_statement.where(keyword_filter)
    total = session.scalar(count_statement) or 0
    statement = (
        statement.group_by(KnowledgeBase.id)
        .order_by(KnowledgeBase.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return KnowledgeBaseListResponse(
        items=[
            _response(knowledge_base, document_count)
            for knowledge_base, document_count in session.execute(statement)
        ],
        pagination=KnowledgeBasePagination(page=page, page_size=page_size, total=total),
    )


@router.put('/{knowledge_base_id}', response_model=KnowledgeBaseResponse)
def update_knowledge_base(
    knowledge_base_id: uuid.UUID,
    payload: KnowledgeBaseUpdate,
    session: Session = Depends(get_db_session),
) -> KnowledgeBaseResponse:
    knowledge_base = session.get(KnowledgeBase, knowledge_base_id)
    if knowledge_base is None:
        raise HTTPException(status_code=404, detail='知识库不存在。')
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail='知识库名称不能为空。')
    knowledge_base.name = name
    knowledge_base.description = payload.description.strip() if payload.description else None
    try:
        session.commit()
        session.refresh(knowledge_base)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail='知识库名称已存在。') from exc
    document_count = session.scalar(
        select(func.count(Document.id)).where(Document.knowledge_base_id == knowledge_base.id)
    ) or 0
    return _response(knowledge_base, document_count)


@router.delete('/{knowledge_base_id}', status_code=status.HTTP_204_NO_CONTENT)
def delete_knowledge_base(
    knowledge_base_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> Response:
    knowledge_base = session.get(KnowledgeBase, knowledge_base_id)
    if knowledge_base is None:
        raise HTTPException(status_code=404, detail='知识库不存在。')
    document_count = session.scalar(
        select(func.count(Document.id)).where(Document.knowledge_base_id == knowledge_base.id)
    ) or 0
    if document_count:
        raise HTTPException(status_code=409, detail='知识库中仍有文档，不能删除。')
    session.delete(knowledge_base)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
