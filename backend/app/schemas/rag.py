import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings

settings = get_settings()


class RagHistoryMessage(BaseModel):
    role: Literal['user', 'assistant']
    content: str = Field(min_length=1, max_length=8000)


class RagQueryRequest(BaseModel):
    knowledge_base_id: uuid.UUID
    query: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(
        default=None,
        ge=1,
        le=settings.rag_retrieval_max_top_k,
    )

    @field_validator('query')
    @classmethod
    def validate_query(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError('问题不能为空。')
        return normalized


class RagAnswerRequest(RagQueryRequest):
    history: list[RagHistoryMessage] = Field(
        default_factory=list,
        max_length=settings.rag_history_max_messages,
    )


class RagConversationCreate(BaseModel):
    knowledge_base_id: uuid.UUID


class RagRecommendedQuestion(BaseModel):
    question: str
    max_relevance_score: float


class RagConversationAnswerRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(
        default=None,
        ge=1,
        le=settings.rag_retrieval_max_top_k,
    )

    @field_validator('query')
    @classmethod
    def validate_query(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError('问题不能为空。')
        return normalized


class RagEvaluationRequest(RagQueryRequest):
    expected_chunk_ids: list[uuid.UUID] = Field(min_length=1)


class RagCitation(BaseModel):
    rank: int
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    original_name: str
    page_number: int
    chunk_index: int
    content: str
    vector_score: float
    rerank_score: float | None
    relevance_score: float


class RagScoreSummary(BaseModel):
    retrieved_count: int
    relevant_count: int
    max_relevance_score: float
    average_relevance_score: float
    confidence: Literal['high', 'medium', 'low', 'none']
    rerank_applied: bool


class RagQueryAnalysis(BaseModel):
    original_query: str
    normalized_query: str
    intents: list[str] = Field(default_factory=list)
    entities: dict[str, str] = Field(default_factory=dict)
    sub_queries: list[str] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_question: str | None = None
    confidence: float = Field(ge=0, le=1)
    fallback_used: bool = False


class RagScopeAssessment(BaseModel):
    knowledge_base_name: str
    relevance_score: float = Field(ge=0, le=1)
    in_scope: bool
    reason: str


class RagRetrieveResponse(BaseModel):
    query: str
    citations: list[RagCitation]
    evaluation: RagScoreSummary


class RagAnswerResponse(RagRetrieveResponse):
    provider: Literal['openai', 'ollama']
    model: str
    answer: str
    query_analysis: RagQueryAnalysis | None = None
    scope_assessment: RagScopeAssessment | None = None


class RagConversationSummary(BaseModel):
    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    knowledge_base_name: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class RagConversationMessageResponse(BaseModel):
    id: uuid.UUID
    sequence: int
    role: Literal['user', 'assistant']
    content: str
    citations: list[RagCitation] = Field(default_factory=list)
    evaluation: RagScoreSummary | None = None
    provider: Literal['openai', 'ollama'] | None = None
    model: str | None = None
    query_analysis: RagQueryAnalysis | None = None
    scope_assessment: RagScopeAssessment | None = None
    created_at: datetime


class RagConversationDetail(RagConversationSummary):
    messages: list[RagConversationMessageResponse]


class RagConversationAnswerResponse(RagAnswerResponse):
    conversation_id: uuid.UUID
    conversation_title: str
    user_message_id: uuid.UUID
    assistant_message_id: uuid.UUID


class RagGroundTruthMetrics(BaseModel):
    expected_count: int
    matched_count: int
    precision_at_k: float
    recall_at_k: float
    hit_at_k: bool
    mean_reciprocal_rank: float
    matched_chunk_ids: list[uuid.UUID]


class RagEvaluationResponse(RagRetrieveResponse):
    metrics: RagGroundTruthMetrics
