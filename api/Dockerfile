# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.12.13 AS uv
FROM ghcr.io/gitleaks/gitleaks:v8.30.1 AS gitleaks

FROM python:3.12.14-slim-bookworm AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first, so code changes do not reinstall them.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable
# The default embedding model, fetched at its pinned revision, and the voyage-code-4 tokenizer, so switching
# to the hosted model needs no download. The id is the settings' default, so the image and the code cannot
# disagree about which model is inside. The parser grammars come with their packages.
RUN HF_HUB_CACHE=/opt/models /app/.venv/bin/python -c \
    "from repolens.config import Settings; from repolens.embeddings import fetch; \
fetch(Settings().embedder); fetch('voyage-code-4')" \
  && chmod -R a+rX /opt/models

FROM python:3.12.14-slim-bookworm
# git clones GitHub sources, and ca-certificates lets it verify github.com.
RUN apt-get update \
  && apt-get install -y --no-install-recommends git ca-certificates \
  && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 --no-create-home repolens
COPY --from=gitleaks /usr/bin/gitleaks /usr/local/bin/gitleaks
COPY --from=build /app/.venv /app/.venv
COPY --from=build /opt/models /opt/models
# Offline at run time: a missing model file fails at once, instead of starting a download.
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 HF_HUB_CACHE=/opt/models HF_HUB_OFFLINE=1
USER repolens
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=15s --retries=6 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["uvicorn", "--factory", "repolens.main:create_app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
