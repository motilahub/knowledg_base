import httpx
from openai import APIError, AsyncOpenAI

from app.core.config import get_settings
from app.schemas.chat import ChatRequest, ChatResponse


class LlmConfigurationError(RuntimeError):
    pass


class LlmRequestError(RuntimeError):
    pass


async def chat_completion(payload: ChatRequest) -> ChatResponse:
    settings = get_settings()
    messages = [message.model_dump() for message in payload.messages]

    if settings.llm_provider == 'ollama':
        return await _ollama_chat(messages, payload.temperature)
    return await _openai_chat(messages, payload.temperature)


async def _openai_chat(messages: list[dict[str, str]], temperature: float) -> ChatResponse:
    settings = get_settings()
    if not settings.openai_api_key:
        raise LlmConfigurationError('OPENAI_API_KEY 尚未配置。')

    client = AsyncOpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        timeout=settings.llm_request_timeout_seconds,
    )
    try:
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            temperature=temperature,
        )
    except APIError as exc:
        raise LlmRequestError(f'OpenAI 协议请求失败：{exc}') from exc

    content = response.choices[0].message.content or ''
    return ChatResponse(provider='openai', model=settings.llm_model, content=content)


async def _ollama_chat(messages: list[dict[str, str]], temperature: float) -> ChatResponse:
    settings = get_settings()
    request_data = {
        'model': settings.ollama_model,
        'messages': messages,
        'stream': False,
        'options': {'temperature': temperature},
    }
    try:
        async with httpx.AsyncClient(timeout=settings.llm_request_timeout_seconds) as client:
            response = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json=request_data,
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise LlmRequestError(f'Ollama 协议请求失败：{exc}') from exc

    data = response.json()
    return ChatResponse(
        provider='ollama',
        model=settings.ollama_model,
        content=data.get('message', {}).get('content', ''),
    )
