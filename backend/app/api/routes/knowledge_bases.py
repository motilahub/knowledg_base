from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.schemas.knowledge_base import KnowledgeBaseCreate, KnowledgeBaseResponse

router = APIRouter()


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
    return KnowledgeBaseResponse.model_validate(knowledge_base)


@router.get('', response_model=list[KnowledgeBaseResponse])
def list_knowledge_bases(
    session: Session = Depends(get_db_session),
) -> list[KnowledgeBaseResponse]:
    statement = (
        select(KnowledgeBase, func.count(Document.id))
        .outerjoin(Document, Document.knowledge_base_id == KnowledgeBase.id)
        .group_by(KnowledgeBase.id)
        .order_by(KnowledgeBase.created_at.asc())
    )
    return [
        KnowledgeBaseResponse(
            id=knowledge_base.id,
            name=knowledge_base.name,
            description=knowledge_base.description,
            document_count=document_count,
            created_at=knowledge_base.created_at,
            updated_at=knowledge_base.updated_at,
        )
        for knowledge_base, document_count in session.execute(statement)
    ]
