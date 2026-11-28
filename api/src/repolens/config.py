"""Runtime settings, read from REPOLENS_* environment variables and the standard OTEL_* ones."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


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
    # Chosen on the demo repository by the retrieval evals: docs/adr/0005-embeddings.md.
    embedder: str = "BAAI/bge-small-en-v1.5"
    max_file_bytes: int = Field(default=1_048_576, gt=0)
    max_files: int = Field(default=20_000, gt=0)
    clone_timeout_s: float = Field(default=120, gt=0)
    clone_max_bytes: int = Field(default=524_288_000, gt=0)
    gitleaks_bin: str = "gitleaks"
    # Answers need a key; without one, /ask returns cited search results (m2-answers, design decision 13).
    anthropic_api_key: SecretStr | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
    # Needed only when `embedder` is voyage-code-4, which runs on Voyage's API (design decision 19).
    voyage_api_key: SecretStr | None = Field(default=None, validation_alias="VOYAGE_API_KEY")
    # The monthly limit set in Anthropic's console, copied here for the header to show beside this month's
    # spend. RepoLens does not enforce it; Anthropic does.
    spend_limit_usd: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    answer_model: str = "claude-sonnet-5-5"
    rewrite_model: str = "claude-haiku-5-5"
    # Host names the API answers to; any other is refused, which stops DNS rebinding. `api` is compose's.
    allowed_hosts: Annotated[list[str], NoDecode] = ["localhost", "127.0.0.1", "api"]

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def _comma_separated(cls, value: object) -> object:
        return (
            [host.strip() for host in value.split(",") if host.strip()] if isinstance(value, str) else value
        )

    @field_validator("anthropic_api_key", "voyage_api_key", "spend_limit_usd", mode="before")
    @classmethod
    def _blank_key_is_no_key(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value
