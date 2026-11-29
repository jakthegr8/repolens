.DEFAULT_GOAL := help
.PHONY: help setup tools models check spec secrets secrets-selftest test-db api-lint api-types api-test web-lint web-types web-test eval-smoke eval-report eval-retrieval eval-chunking eval-answers smoke demo-smoke record-answers

GITLEAKS_VERSION := 8.30.1
GITLEAKS_IMAGE := ghcr.io/gitleaks/gitleaks:v$(GITLEAKS_VERSION)
TOOLS_BIN := $(CURDIR)/.tools/bin
# The Hugging Face cache for embedding models. Tests load the smallest candidate from it, offline.
MODELS_DIR := $(CURDIR)/.tools/models
TEST_MODEL := BAAI/bge-small-en-v1.5
# Only the tokenizer: the model runs on Voyage's API. Tests count tokens with it, offline.
VOYAGE_MODEL := voyage-code-4
PGVECTOR_IMAGE := pgvector/pgvector:0.8.7-pg17
OPENSPEC := npx --yes @fission-ai/openspec@2.0.0
TEST_DB := repolens-test-db

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-17s %s\n", $$1, $$2}'

setup: ## Install the API and web dependencies from their lockfiles
	cd api && uv sync --locked
	cd web && npm ci

tools: ## Fetch pinned dev tools (gitleaks) into .tools/bin, checksum-verified
	@scripts/fetch-gitleaks.sh $(GITLEAKS_VERSION) $(TOOLS_BIN)

models: ## Fetch the test model and the voyage-code-4 tokenizer, pinned, into .tools/models (no network when cached)
	@cd api && export HF_HUB_CACHE="$(MODELS_DIR)" && \
		{ uv run --locked python -m repolens.embeddings --offline $(TEST_MODEL) $(VOYAGE_MODEL) 2>/dev/null || \
		  uv run --locked python -m repolens.embeddings $(TEST_MODEL) $(VOYAGE_MODEL); }

check: spec secrets secrets-selftest api-lint api-types api-test web-lint web-types web-test eval-smoke eval-report ## Run every CI gate except the compose smokes

test-db: ## Start the test Postgres on 127.0.0.1:5433 (no-op when it already runs)
	@docker start $(TEST_DB) >/dev/null 2>&1 || docker run -d --name $(TEST_DB) -p 127.0.0.1:5433:5432 \
		-e POSTGRES_USER=repolens -e POSTGRES_PASSWORD=repolens -e POSTGRES_DB=repolens $(PGVECTOR_IMAGE) >/dev/null
	@# The image's init phase runs a socket-only server first, so wait for TCP, not just the socket.
	@for _ in $$(seq 120); do docker exec $(TEST_DB) pg_isready -h 127.0.0.1 -U repolens -d repolens -q && exit 0; \
		sleep 0.5; done; echo "test database not ready after 60 s" >&2; exit 1

api-lint: ## Lint and format-check the API
	cd api && uv run --locked ruff check && uv run --locked ruff format --check

api-types: ## Type-check the API in mypy strict mode
	cd api && uv run --locked mypy

api-test: test-db tools models ## Run the API tests with coverage, failing below the floor in api/pyproject.toml
	cd api && PATH="$(TOOLS_BIN):$$PATH" HF_HUB_CACHE="$(MODELS_DIR)" HF_HUB_OFFLINE=1 uv run --locked pytest --cov

record-answers: test-db tools models ## Record the live answers CI replays (needs ANTHROPIC_API_KEY in .env.local; prints its estimate first)
	@set -a; [ ! -f .env.local ] || . ./.env.local; set +a; \
	[ -n "$$ANTHROPIC_API_KEY" ] || { echo "ANTHROPIC_API_KEY is not set: add it to .env.local" >&2; exit 1; }; \
	cd api && RECORD_ANTHROPIC_API_KEY="$$ANTHROPIC_API_KEY" PATH="$(TOOLS_BIN):$$PATH" HF_HUB_CACHE="$(MODELS_DIR)" \
	HF_HUB_OFFLINE=1 uv run --locked pytest -o addopts="-ra --strict-markers" -p no:socket -s \
	tests/answering/test_record_answers.py $(ARGS)

spec: ## Validate every OpenSpec change and spec in strict mode
	$(OPENSPEC) validate --all --strict

secrets: ## Scan the full git history for secrets, from a clone or a worktree, failing if no commits were scanned
	GITLEAKS_IMAGE=$(GITLEAKS_IMAGE) scripts/secret-scan.sh

secrets-selftest: ## Prove the secret scan fails on a planted credential, also from a worktree, and on no commits
	GITLEAKS_IMAGE=$(GITLEAKS_IMAGE) scripts/check-secret-scan.sh

web-lint: ## Lint the web app
	cd web && npm run lint

web-types: ## Type-check the web app
	cd web && npm run typecheck

web-test: ## Run the web tests with coverage, failing below the floors in web/vitest.config.mts
	cd web && npm test

eval-smoke: test-db tools models ## Validate the golden set, then gate keyless retrieval on the fixtures
	cd api && PATH="$(TOOLS_BIN):$$PATH" HF_HUB_CACHE="$(MODELS_DIR)" HF_HUB_OFFLINE=1 \
		uv run --locked python -m repolens.evals smoke

eval-report: ## Fail if a results table or the README's results sections no longer match their results files
	cd api && uv run --locked python -m repolens.evals report --check

eval-retrieval: test-db tools ## Full run: every model and mode, demo repository included (network; voyage-code-4 needs VOYAGE_API_KEY)
	@set -a; [ ! -f .env.local ] || . ./.env.local; set +a; \
	cd api && PATH="$(TOOLS_BIN):$$PATH" HF_HUB_CACHE="$(MODELS_DIR)" \
		uv run --locked python -m repolens.evals retrieval && uv run --locked python -m repolens.evals report

eval-chunking: test-db tools models ## Chunking sweep with every local model: line windows and three syntax budgets, demo repository included (network; fetches nomic and jina on first run)
	cd api && PATH="$(TOOLS_BIN):$$PATH" HF_HUB_CACHE="$(MODELS_DIR)" \
		uv run --locked python -m repolens.evals chunking $(ARGS) && uv run --locked python -m repolens.evals report

eval-answers: test-db tools models ## Answer evals: every case, agent and single-shot, live (needs ANTHROPIC_API_KEY; estimate first, $2 cap)
	@set -a; [ ! -f .env.local ] || . ./.env.local; set +a; \
	[ -n "$$ANTHROPIC_API_KEY" ] || { echo "ANTHROPIC_API_KEY is not set: add it to .env.local" >&2; exit 1; }; \
	cd api && PATH="$(TOOLS_BIN):$$PATH" HF_HUB_CACHE="$(MODELS_DIR)" \
		uv run --locked python -m repolens.evals answers $(ARGS) && uv run --locked python -m repolens.evals report

smoke: ## Build and start the whole stack, check it end to end, then tear it down
	scripts/compose-smoke.sh

demo-smoke: ## Start the demo overlay under demo.localhost, check its proxy end to end, then tear it down
	scripts/demo-smoke.sh
