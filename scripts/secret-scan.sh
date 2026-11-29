#!/usr/bin/env bash
# Scans the full git history of a checkout for secrets with gitleaks, in docker. make secrets runs it on this
# repository, and scripts/check-secret-scan.sh on throwaway ones.
# Usage: GITLEAKS_IMAGE=<image> scripts/secret-scan.sh [checkout], by default the current folder.
set -euo pipefail

image="${GITLEAKS_IMAGE:?set GITLEAKS_IMAGE to the gitleaks image, as make secrets does}"
repo="$(cd "${1:-.}" && pwd)"

docker run --rm -v "$repo:/repo" "$image" git /repo --redact --no-banner --no-color
