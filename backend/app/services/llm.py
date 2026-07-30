import json
from collections.abc import AsyncIterator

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


async def chat_completion_stream(payload: ChatRequest) -> AsyncIterator[str]:
    settings = get_settings()
    messages = [message.model_dump() for message in payload.messages]

    if settings.llm_provider == 'ollama':
        async for content in _ollama_chat_stream(messages, payload.temperature):
            yield content
        return
    async for content in _openai_chat_stream(messages, payload.temperature):
        yield content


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


async def _openai_chat_stream(
    messages: list[dict[str, str]],
    temperature: float,
) -> AsyncIterator[str]:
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
            stream=True,
        )
        async for chunk in response:
            if not chunk.choices:
                continue
            content = chunk.choices[0].delta.content
            if content:
                yield content
    except APIError as exc:
        raise LlmRequestError(f'OpenAI 协议请求失败：{exc}') from exc
    finally:
        await client.close()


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


async def _ollama_chat_stream(
    messages: list[dict[str, str]],
    temperature: float,
) -> AsyncIterator[str]:
    settings = get_settings()
    request_data = {
        'model': settings.ollama_model,
        'messages': messages,
        'stream': True,
        'options': {'temperature': temperature},
    }
    try:
        async with httpx.AsyncClient(timeout=settings.llm_request_timeout_seconds) as client:
            async with client.stream(
                'POST',
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json=request_data,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    if data.get('error'):
                        raise LlmRequestError(
                            f"Ollama 协议请求失败：{data['error']}"
                        )
                    content = data.get('message', {}).get('content', '')
                    if content:
                        yield content
    except (httpx.HTTPError, json.JSONDecodeError) as exc:
        raise LlmRequestError(f'Ollama 协议请求失败：{exc}') from exc
