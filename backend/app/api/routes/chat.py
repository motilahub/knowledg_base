from fastapi import APIRouter, HTTPException, status

from app.schemas.chat import ChatRequest, ChatResponse
from app.services.llm import LlmConfigurationError, LlmRequestError, chat_completion

router = APIRouter()


@router.post('/completions', response_model=ChatResponse)
async def create_chat_completion(payload: ChatRequest) -> ChatResponse:
    try:
        return await chat_completion(payload)
    except LlmConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except LlmRequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

