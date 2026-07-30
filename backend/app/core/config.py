from functools import lru_cache
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str
    app_env: str
    app_host: str
    app_port: int = Field(gt=0, le=65535)
    app_version: str
    api_v1_prefix: str
    api_docs_url: str
    api_redoc_url: str
    app_timezone: str

    cors_origins: str
    cors_allow_credentials: bool
    cors_allow_methods: str
    cors_allow_headers: str

    database_url: str
    database_pool_pre_ping: bool
    database_pool_recycle_seconds: int = Field(gt=0)

    upload_directory: str
    max_upload_size_mb: int = Field(gt=0)
    allowed_document_extensions: str
    document_upload_read_size_bytes: int = Field(gt=0)
    document_list_default_limit: int = Field(gt=0)
    document_list_max_limit: int = Field(gt=0)
    knowledge_base_list_default_limit: int = Field(gt=0)
    knowledge_base_list_max_limit: int = Field(gt=0)
    document_process_supported_extensions: str
    document_process_max_pages: int = Field(gt=0)

    text_min_chars_per_page: int = Field(ge=0)
    text_max_invalid_char_ratio: float = Field(ge=0, le=1)
    text_file_encodings: str
    pdf_render_dpi: int = Field(gt=0)
    ocr_min_confidence: float = Field(ge=0, le=1)
    ocr_refine_enabled: bool
    ocr_refine_gap_height_ratio: float = Field(gt=1)
    ocr_refine_tile_height: int = Field(gt=0)
    ocr_refine_tile_overlap: int = Field(ge=0)
    ocr_refine_max_line_height_ratio: float = Field(gt=1)
    ocr_result_merge_iou_threshold: float = Field(gt=0, le=1)
    ocr_result_merge_containment_threshold: float = Field(gt=0, le=1)
    chunk_size: int = Field(gt=0)
    chunk_overlap: int = Field(ge=0)
    chunk_separators_json: str
    chunk_integrity_check: bool

    chroma_persist_directory: str
    chroma_collection_name: str
    chroma_distance_metric: Literal['l2', 'ip', 'cosine']
    chroma_anonymized_telemetry: bool

    embedding_provider: Literal['chroma', 'openai', 'ollama']
    embedding_model: str
    embedding_batch_size: int = Field(gt=0)
    embedding_request_timeout_seconds: float = Field(gt=0)

    rag_retrieval_candidate_count: int = Field(gt=0)
    rag_retrieval_top_k: int = Field(gt=0)
    rag_retrieval_max_top_k: int = Field(gt=0)
    rag_relevance_threshold: float = Field(ge=0, le=1)
    rag_high_relevance_threshold: float = Field(ge=0, le=1)
    rag_rerank_enabled: bool
    rag_rerank_weight: float = Field(ge=0, le=1)
    rag_rerank_temperature: float = Field(ge=0, le=2)
    rag_rerank_content_max_chars: int = Field(gt=0)
    rag_rerank_fallback_enabled: bool
    rag_answer_temperature: float = Field(ge=0, le=2)
    rag_context_max_chars: int = Field(gt=0)
    rag_history_max_messages: int = Field(gt=0)
    rag_citation_snippet_max_chars: int = Field(gt=0)
    rag_conversation_list_limit: int = Field(gt=0)
    rag_recommendation_threshold: float = Field(ge=0, le=1)
    rag_recommendation_limit: int = Field(gt=0)
    rag_langgraph_enabled: bool
    rag_scope_guard_enabled: bool
    rag_scope_relevance_threshold: float = Field(ge=0, le=1)
    rag_scope_guard_temperature: float = Field(ge=0, le=2)
    rag_query_understanding_enabled: bool
    rag_query_understanding_temperature: float = Field(ge=0, le=2)
    rag_query_understanding_history_max_messages: int = Field(ge=0)
    rag_query_understanding_history_max_chars: int = Field(gt=0)
    rag_query_understanding_max_sub_queries: int = Field(gt=0)
    rag_query_understanding_fallback_enabled: bool

    llm_provider: Literal['openai', 'ollama']
    llm_model: str
    llm_request_timeout_seconds: float = Field(gt=0)
    llm_default_temperature: float = Field(ge=0, le=2)
    openai_api_key: str
    openai_base_url: str
    ollama_base_url: str
    ollama_model: str

    paddleocr_language: str
    paddleocr_use_angle_cls: bool
    paddleocr_show_log: bool

    model_config = SettingsConfigDict(
        env_file=PROJECT_DIR / '.env',
        env_file_encoding='utf-8',
        extra='ignore',
    )

    @model_validator(mode='after')
    def validate_related_settings(self) -> 'Settings':
        if self.document_list_default_limit > self.document_list_max_limit:
            raise ValueError(
                'DOCUMENT_LIST_DEFAULT_LIMIT 不能大于 DOCUMENT_LIST_MAX_LIMIT。'
            )
        if self.knowledge_base_list_default_limit > self.knowledge_base_list_max_limit:
            raise ValueError(
                'KNOWLEDGE_BASE_LIST_DEFAULT_LIMIT 不能大于 '
                'KNOWLEDGE_BASE_LIST_MAX_LIMIT。'
            )
        if not self.api_v1_prefix.startswith('/'):
            raise ValueError('API_V1_PREFIX 必须以 / 开头。')
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError('CHUNK_OVERLAP 必须小于 CHUNK_SIZE。')
        if self.ocr_refine_tile_overlap >= self.ocr_refine_tile_height:
            raise ValueError(
                'OCR_REFINE_TILE_OVERLAP 必须小于 OCR_REFINE_TILE_HEIGHT。'
            )
        if self.rag_retrieval_top_k > self.rag_retrieval_candidate_count:
            raise ValueError(
                'RAG_RETRIEVAL_TOP_K 不能大于 RAG_RETRIEVAL_CANDIDATE_COUNT。'
            )
        if self.rag_retrieval_top_k > self.rag_retrieval_max_top_k:
            raise ValueError(
                'RAG_RETRIEVAL_TOP_K 不能大于 RAG_RETRIEVAL_MAX_TOP_K。'
            )
        if self.rag_retrieval_max_top_k > self.rag_retrieval_candidate_count:
            raise ValueError(
                'RAG_RETRIEVAL_MAX_TOP_K 不能大于 '
                'RAG_RETRIEVAL_CANDIDATE_COUNT。'
            )
        if self.rag_high_relevance_threshold < self.rag_relevance_threshold:
            raise ValueError(
                'RAG_HIGH_RELEVANCE_THRESHOLD 不能小于 RAG_RELEVANCE_THRESHOLD。'
            )
        try:
            separators = json.loads(self.chunk_separators_json)
        except json.JSONDecodeError as exc:
            raise ValueError('CHUNK_SEPARATORS_JSON 必须是合法 JSON。') from exc
        if not isinstance(separators, list) or not all(
            isinstance(separator, str) for separator in separators
        ):
            raise ValueError('CHUNK_SEPARATORS_JSON 必须是字符串数组。')
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(',') if origin.strip()]

    @property
    def cors_allow_method_list(self) -> list[str]:
        return [method.strip() for method in self.cors_allow_methods.split(',') if method.strip()]

    @property
    def cors_allow_header_list(self) -> list[str]:
        return [header.strip() for header in self.cors_allow_headers.split(',') if header.strip()]

    @property
    def allowed_document_extension_set(self) -> set[str]:
        return {
            extension.strip().lower()
            for extension in self.allowed_document_extensions.split(',')
            if extension.strip()
        }

    @property
    def document_process_supported_extension_set(self) -> set[str]:
        return {
            extension.strip().lower()
            for extension in self.document_process_supported_extensions.split(',')
            if extension.strip()
        }

    @property
    def text_file_encoding_list(self) -> list[str]:
        return [encoding.strip() for encoding in self.text_file_encodings.split(',') if encoding.strip()]

    @property
    def chunk_separator_list(self) -> list[str]:
        return json.loads(self.chunk_separators_json)

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_directory)
        return path if path.is_absolute() else PROJECT_DIR / path

    @property
    def chroma_path(self) -> Path:
        path = Path(self.chroma_persist_directory)
        return path if path.is_absolute() else PROJECT_DIR / path

    @property
    def active_llm_model(self) -> str:
        return self.ollama_model if self.llm_provider == 'ollama' else self.llm_model

    @property
    def llm_is_configured(self) -> bool:
        return self.llm_provider == 'ollama' or bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
