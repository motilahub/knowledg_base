from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    app_name: str = 'Knowledge Base'
    app_env: str = 'development'
    app_host: str = '127.0.0.1'
    app_port: int = 8000
    cors_origins: str = 'http://localhost:5173,http://127.0.0.1:5173'

    database_url: str = (
        'postgresql+psycopg://postgres:postgres@localhost:5433/knowledge_base'
    )
    upload_directory: str = str(PROJECT_DIR / 'data' / 'uploads')
    max_upload_size_mb: int = 50
    allowed_document_extensions: str = (
        '.pdf,.doc,.docx,.xls,.xlsx,.txt,.png,.jpg,.jpeg'
    )

    chroma_persist_directory: str = str(PROJECT_DIR / 'data' / 'chroma')
    chroma_collection_name: str = 'knowledge_chunks'

    llm_provider: Literal['openai', 'ollama'] = 'openai'
    llm_model: str = 'gpt-4.1-mini'
    openai_api_key: str = ''
    openai_base_url: str = 'https://api.openai.com/v1'
    ollama_base_url: str = 'http://localhost:11434'
    ollama_model: str = 'qwen2.5:7b'

    paddleocr_language: str = 'ch'

    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / '.env', BACKEND_DIR / '.env'),
        env_file_encoding='utf-8',
        extra='ignore',
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(',') if origin.strip()]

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
    def active_llm_model(self) -> str:
        return self.ollama_model if self.llm_provider == 'ollama' else self.llm_model

    @property
    def llm_is_configured(self) -> bool:
        return self.llm_provider == 'ollama' or bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
