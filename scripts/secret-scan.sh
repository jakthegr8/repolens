#!/usr/bin/env bash
# Scans the full git history of a checkout for secrets with gitleaks, in docker, from a clone or a worktree. Fails
# on a leak, and when gitleaks scanned no commits. make secrets runs it on this repository, and
# scripts/check-secret-scan.sh on throwaway ones.
# Usage: GITLEAKS_IMAGE=<image> scripts/secret-scan.sh [checkout], by default the current folder.
set -euo pipefail

image="${GITLEAKS_IMAGE:?set GITLEAKS_IMAGE to the gitleaks image, as make secrets does}"
repo="$(cd "${1:-.}" && pwd)"
# A worktree's .git file points into the main checkout's git directory, outside the checkout, so that directory
# is mounted too, at its own path. In a clone, it is the checkout's own .git.
common="$(git -C "$repo" rev-parse --path-format=absolute --git-common-dir)"

status=0
output="$(docker run --rm -v "$repo:/repo" -v "$common:$common:ro" "$image" \
  git /repo --redact --no-banner --no-color 2>&1)" || status=$?
printf '%s\n' "$output"
if [ "$status" -ne 0 ]; then
  exit "$status"
fi
# gitleaks exits 0 when git cannot read the history, so require the count it logs, as in "583 commits scanned.".
if ! grep -Eq ' [1-9][0-9]* commits scanned' <<<"$output"; then
  echo "FAIL: gitleaks scanned no commits, so the secret scan checked nothing" >&2
  exit 1
fi
