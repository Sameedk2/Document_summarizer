"""Centralised, environment-driven application configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_MIB = 1024 * 1024


class Settings(BaseSettings):
    """All tunables live here; nothing configurable is hardcoded elsewhere."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Application
    app_name: str = "AI Document Summarizer API"
    app_version: str = "1.0.0"
    environment: str = "development"
    log_level: str = "INFO"
    log_json: bool = True
    cors_allow_origins: list[str] = Field(default_factory=list)

    # Uploads and document limits
    upload_dir: Path = Path("uploads")
    max_upload_bytes: int = Field(10 * _MIB, gt=0)
    max_pdf_pages: int = Field(500, gt=0)
    max_docx_uncompressed_bytes: int = Field(50 * _MIB, gt=0)
    max_document_chars: int = Field(600_000, gt=0)

    # Chunking and summarization
    chunk_size_chars: int = Field(12_000, ge=500)
    chunk_overlap_chars: int = Field(800, ge=0)
    single_pass_max_chars: int = Field(40_000, ge=1_000)
    map_concurrency: int = Field(4, ge=1, le=16)
    max_reduce_input_chars: int = Field(40_000, ge=2_000)
    max_consolidation_rounds: int = Field(3, ge=0)
    llm_validation_retries: int = Field(2, ge=0, le=5)

    # xAI / Grok
    xai_api_key: SecretStr | None = None
    xai_base_url: str = "https://api.x.ai/v1"
    xai_model: str = "grok-4"
    xai_timeout_seconds: float = Field(60.0, gt=0)
    xai_max_retries: int = Field(2, ge=0, le=5)
    xai_retry_backoff_seconds: float = Field(1.0, ge=0)
    xai_temperature: float = Field(0.2, ge=0.0, le=2.0)
    xai_max_output_tokens: int = Field(8192, gt=0)
    xai_json_mode: bool = True

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = Field(60, gt=0)
    rate_limit_summarize_per_minute: int = Field(10, gt=0)
    trust_proxy_headers: bool = False

    @model_validator(mode="after")
    def _check_chunking(self) -> "Settings":
        if self.chunk_overlap_chars >= self.chunk_size_chars:
            raise ValueError("CHUNK_OVERLAP_CHARS must be smaller than CHUNK_SIZE_CHARS")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
