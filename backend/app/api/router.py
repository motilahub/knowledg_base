from fastapi import APIRouter

from app.api.routes import chat, documents, health, knowledge_bases, ocr, rag

api_router = APIRouter()
api_router.include_router(health.router, tags=['system'])
api_router.include_router(chat.router, prefix='/chat', tags=['chat'])
api_router.include_router(ocr.router, prefix='/ocr', tags=['ocr'])
api_router.include_router(rag.router, prefix='/rag', tags=['rag'])
api_router.include_router(documents.router, prefix='/documents', tags=['documents'])
api_router.include_router(
    knowledge_bases.router,
    prefix='/knowledge-bases',
    tags=['knowledge-bases'],
)
