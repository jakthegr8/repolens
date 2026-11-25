"""Runtime settings, read from REPOLENS_* environment variables and the standard OTEL_* ones."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="REPOLENS_", extra="ignore")

    database_url: str = "postgresql://repolens:repolens@localhost:5432/repolens"
    db_check_timeout_s: float = Field(default=2.0, gt=0)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # One exporter only; the OpenTelemetry spec also allows comma lists such as "otlp,console".
    otel_traces_exporter: Literal["none", "console", "otlp"] = Field(
        default="none", validation_alias="OTEL_TRACES_EXPORTER"
    )
    sources_root: Path = Path("/sources")  # the only local root a source may come from
    # Provisional default: the smallest candidate, until the retrieval evals pick the model (task 8.4).
    embedder: str = "BAAI/bge-small-en-v1.5"
    max_file_bytes: int = Field(default=1_048_576, gt=0)
    max_files: int = Field(default=20_000, gt=0)
    clone_timeout_s: float = Field(default=120, gt=0)
    clone_max_bytes: int = Field(default=524_288_000, gt=0)
    gitleaks_bin: str = "gitleaks"
