.DEFAULT_GOAL := help
.PHONY: help check spec secrets secrets-selftest

GITLEAKS_IMAGE := ghcr.io/gitleaks/gitleaks:v8.30.1
OPENSPEC := npx --yes @fission-ai/openspec@2.0.0

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-17s %s\n", $$1, $$2}'

check: spec secrets ## Run every CI gate except the compose smoke

spec: ## Validate every OpenSpec change and spec in strict mode
	$(OPENSPEC) validate --all --strict

secrets: ## Scan the full git history for secrets
	docker run --rm -v "$(CURDIR):/repo" $(GITLEAKS_IMAGE) git /repo --redact --no-banner --no-color

secrets-selftest: ## Prove the secret scan fails on a planted credential
	GITLEAKS_IMAGE=$(GITLEAKS_IMAGE) scripts/check-secret-scan.sh
