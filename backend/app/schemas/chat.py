from typing import Literal

from pydantic import BaseModel, Field

from app.core.config import get_settings

settings = get_settings()


class ChatMessage(BaseModel):
    role: Literal['system', 'user', 'assistant']
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)
    temperature: float = Field(default=settings.llm_default_temperature, ge=0, le=2)


class ChatResponse(BaseModel):
    provider: Literal['openai', 'ollama']
    model: str
    content: str
