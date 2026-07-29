from functools import lru_cache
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

    chroma_persist_directory: str
    chroma_collection_name: str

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
        if not self.api_v1_prefix.startswith('/'):
            raise ValueError('API_V1_PREFIX 必须以 / 开头。')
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
