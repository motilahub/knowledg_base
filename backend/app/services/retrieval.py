from dataclasses import dataclass, replace
import uuid

from app.core.config import get_settings
from app.services.embedding import create_embeddings
from app.services.vector_store import query_knowledge_base_vectors


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    original_name: str
    page_number: int
    chunk_index: int
    content: str
    vector_score: float
    rerank_score: float | None = None
    relevance_score: float = 0


def retrieve_candidates(
    knowledge_base_id: uuid.UUID,
    query: str,
) -> list[RetrievedChunk]:
    settings = get_settings()
    query_embedding = create_embeddings([query])[0]
    result = query_knowledge_base_vectors(
        str(knowledge_base_id),
        query_embedding,
        settings.rag_retrieval_candidate_count,
    )
    ids = _first_result(result, 'ids')
    documents = _first_result(result, 'documents')
    metadatas = _first_result(result, 'metadatas')
    distances = _first_result(result, 'distances')
    candidates = []
    for chunk_id, content, metadata, distance in zip(
        ids,
        documents,
        metadatas,
        distances,
    ):
        vector_score = _distance_score(float(distance))
        candidates.append(
            RetrievedChunk(
                chunk_id=uuid.UUID(str(chunk_id)),
                document_id=uuid.UUID(str(metadata['document_id'])),
                original_name=str(metadata['original_name']),
                page_number=int(metadata['page_number']),
                chunk_index=int(metadata['chunk_index']),
                content=str(content),
                vector_score=vector_score,
                relevance_score=vector_score,
            )
        )
    return candidates


def apply_rerank_score(
    chunk: RetrievedChunk,
    rerank_score: float,
    rerank_weight: float,
) -> RetrievedChunk:
    relevance_score = (
        rerank_weight * rerank_score
        + (1 - rerank_weight) * chunk.vector_score
    )
    return replace(
        chunk,
        rerank_score=rerank_score,
        relevance_score=round(relevance_score, 4),
    )


def _distance_score(distance: float) -> float:
    metric = get_settings().chroma_distance_metric
    if metric == 'cosine':
        score = 1 - distance / 2
    elif metric == 'l2':
        score = 1 / (1 + max(distance, 0))
    else:
        score = 1 - distance
    return round(max(0, min(1, score)), 4)


def _first_result(result: dict, key: str) -> list:
    values = result.get(key) or [[]]
    return values[0] or []
