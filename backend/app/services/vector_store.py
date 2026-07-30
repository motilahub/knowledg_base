from functools import lru_cache
import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import get_settings


@lru_cache
def get_chroma_client() -> chromadb.ClientAPI:
    persist_directory = get_settings().chroma_path
    persist_directory.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(persist_directory),
        settings=ChromaSettings(
            anonymized_telemetry=get_settings().chroma_anonymized_telemetry,
        ),
    )


def get_chunk_collection():
    settings = get_settings()
    return get_chroma_client().get_or_create_collection(
        name=settings.chroma_collection_name,
        metadata={'hnsw:space': settings.chroma_distance_metric},
    )


def replace_document_vectors(
    document,
    chunks,
    embeddings: list[list[float]],
) -> None:
    if len(chunks) != len(embeddings):
        raise ValueError('切片数量与向量数量不一致。')
    collection = get_chunk_collection()
    document_id = str(document.id)
    collection.delete(where={'document_id': document_id})
    collection.upsert(
        ids=[str(chunk.id) for chunk in chunks],
        documents=[chunk.content for chunk in chunks],
        embeddings=embeddings,
        metadatas=[
            {
                'knowledge_base_id': str(document.knowledge_base_id),
                'document_id': document_id,
                'chunk_index': chunk.chunk_index,
                'page_number': chunk.page_number,
                'original_name': document.original_name,
                'sha256': document.sha256,
                'content_hash': chunk.content_hash,
            }
            for chunk in chunks
        ],
    )


def count_document_vectors(document_id: str) -> int:
    result = get_chunk_collection().get(
        where={'document_id': document_id},
        include=[],
    )
    return len(result['ids'])


def delete_document_vectors(document_id: str) -> None:
    get_chunk_collection().delete(where={'document_id': document_id})


def query_knowledge_base_vectors(
    knowledge_base_id: str,
    query_embedding: list[float],
    candidate_count: int,
) -> dict:
    collection = get_chunk_collection()
    if not collection.count():
        return {'ids': [[]], 'documents': [[]], 'metadatas': [[]], 'distances': [[]]}
    return collection.query(
        query_embeddings=[query_embedding],
        n_results=min(candidate_count, collection.count()),
        where={'knowledge_base_id': knowledge_base_id},
        include=['documents', 'metadatas', 'distances'],
    )


def check_chroma() -> dict[str, object]:
    try:
        heartbeat = get_chroma_client().heartbeat()
    except Exception as exc:
        return {'status': 'error', 'detail': str(exc)}
    return {
        'status': 'ok',
        'heartbeat': heartbeat,
        'collection': get_settings().chroma_collection_name,
    }
