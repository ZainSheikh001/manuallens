"""All runtime settings, read from environment variables (and `.env` if present)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed view of the environment. Secrets are SecretStr so they never print in logs."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: SecretStr | None = None
    gemini_answer_model: str | None = None
    gemini_judge_model: str | None = None

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr | None = None

    data_dir: Path = Path("./data")
    render_dpi: int = Field(default=150, ge=36, le=600)

    refusal_threshold: float = 0.0

    # Visual retriever (late interaction)
    visual_model: str = "vidore/colqwen2-v1.0"
    qdrant_collection: str = "manuallens_pages"

    # OCR baseline
    ocr_embed_model: str = "BAAI/bge-small-en-v1.5"
    tesseract_cmd: str | None = None  # full path if tesseract is not on PATH

    # Kept as a raw comma-separated string; use `origins` for the parsed list.
    allowed_origins: str = "http://localhost:3000"

    @field_validator("gemini_api_key", "qdrant_api_key", mode="before")
    @classmethod
    def _empty_secret_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("gemini_answer_model", "gemini_judge_model", "tesseract_cmd", mode="before")
    @classmethod
    def _empty_model_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @property
    def origins(self) -> list[str]:
        """Allowed CORS origins as a list, with blanks removed."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def pages_dir(self) -> Path:
        """Where rendered page images live (never committed)."""
        return self.data_dir / "pages"

    @property
    def pdf_dir(self) -> Path:
        """Where downloaded manual PDFs live (never committed)."""
        return self.data_dir / "pdfs"

    @property
    def manifest_path(self) -> Path:
        """The committed list of manuals and their official sources."""
        return self.data_dir / "manifest.csv"

    @property
    def pages_jsonl(self) -> Path:
        """One PageRecord per rendered page (never committed)."""
        return self.data_dir / "pages.jsonl"

    @property
    def embeddings_dir(self) -> Path:
        """Page and query multivectors for the configured visual model (never committed)."""
        slug = self.visual_model.replace("/", "__")
        return self.data_dir / "embeddings" / slug


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings, loaded once."""
    return Settings()
