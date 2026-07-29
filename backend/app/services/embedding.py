import httpx
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from openai import APIError, OpenAI

from app.core.config import get_settings


class EmbeddingError(RuntimeError):
    pass


def create_embeddings(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    if settings.embedding_provider == 'chroma':
        return _chroma_embeddings(texts)
    if settings.embedding_provider == 'ollama':
        return _ollama_embeddings(texts)
    return _openai_embeddings(texts)


def _chroma_embeddings(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    embedding_function = DefaultEmbeddingFunction()
    if embedding_function is None:
        raise EmbeddingError('Chroma 本地 Embedding 依赖不可用。')
    model_name = getattr(embedding_function, 'MODEL_NAME', None)
    if model_name and model_name != settings.embedding_model:
        raise EmbeddingError(
            f'EMBEDDING_MODEL 应配置为 Chroma 本地模型 {model_name}。'
        )
    try:
        vectors = embedding_function(texts)
    except Exception as exc:
        raise EmbeddingError(f'Chroma 本地 Embedding 失败：{exc}') from exc
    return [vector.tolist() if hasattr(vector, 'tolist') else list(vector) for vector in vectors]


def _openai_embeddings(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    if not settings.openai_api_key:
        raise EmbeddingError('OPENAI_API_KEY 尚未配置。')
    client = OpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        timeout=settings.embedding_request_timeout_seconds,
    )
    embeddings: list[list[float]] = []
    try:
        for batch in _batches(texts, settings.embedding_batch_size):
            response = client.embeddings.create(model=settings.embedding_model, input=batch)
            embeddings.extend(item.embedding for item in sorted(response.data, key=lambda item: item.index))
    except APIError as exc:
        raise EmbeddingError(f'OpenAI 协议 Embedding 请求失败：{exc}') from exc
    return embeddings


def _ollama_embeddings(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    embeddings: list[list[float]] = []
    try:
        with httpx.Client(timeout=settings.embedding_request_timeout_seconds) as client:
            for batch in _batches(texts, settings.embedding_batch_size):
                response = client.post(
                    f"{settings.ollama_base_url.rstrip('/')}/api/embed",
                    json={'model': settings.embedding_model, 'input': batch},
                )
                response.raise_for_status()
                embeddings.extend(response.json().get('embeddings', []))
    except httpx.HTTPError as exc:
        raise EmbeddingError(f'Ollama Embedding 请求失败：{exc}') from exc
    if len(embeddings) != len(texts):
        raise EmbeddingError('Ollama 返回的向量数量与切片数量不一致。')
    return embeddings


def _batches(values: list[str], size: int):
    for start in range(0, len(values), size):
        yield values[start:start + size]
