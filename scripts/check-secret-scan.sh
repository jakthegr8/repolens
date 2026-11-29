#!/usr/bin/env bash
# Proves the secret scan catches a credential: plants a freshly generated, credential-shaped token in a
# throwaway repository and expects the scan to fail on it, in the repository and in a worktree of it. Also expects
# the scan to fail on a repository with no commits, which gitleaks alone passes. The token is never written into
# this repository. It runs scripts/secret-scan.sh, the scan that make secrets runs.
set -euo pipefail

export GITLEAKS_IMAGE="${GITLEAKS_IMAGE:-ghcr.io/gitleaks/gitleaks:v8.30.1}"
scan="$(dirname "$0")/secret-scan.sh"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

token="ghp_$(python3 -c 'import secrets, string; a = string.ascii_letters + string.digits; print("".join(secrets.choice(a) for _ in range(36)))')"
git -C "$scratch" init -q repo
printf 'GITHUB_TOKEN=%s\n' "$token" >"$scratch/repo/config.txt"
git -C "$scratch/repo" add config.txt
git -C "$scratch/repo" -c user.name=selftest -c user.email=selftest@example.invalid commit -q -m "plant token"
git -C "$scratch/repo" worktree add -q "$scratch/worktree"
git -C "$scratch" init -q empty

failed=0
# Usage: expect_failure <checkout> <what it is> <text the failing scan must print>
expect_failure() {
  local output
  if output="$("$scan" "$1" 2>&1)"; then
    printf 'FAIL: the secret scan passed %s:\n%s\n' "$2" "$output" >&2
    failed=1
  # A non-zero exit alone could be a scanner error; require the finding itself.
  elif ! grep -q "$3" <<<"$output"; then
    printf 'FAIL: the scan of %s failed without printing "%s":\n%s\n' "$2" "$3" "$output" >&2
    failed=1
  fi
}

expect_failure "$scratch/repo" "a repository that contains a credential" "leaks found: 1"
expect_failure "$scratch/worktree" "a worktree whose history contains a credential" "leaks found: 1"
expect_failure "$scratch/empty" "a repository with no commits" "scanned no commits"
[ "$failed" -eq 0 ] || exit 1
echo "ok: the secret scan rejects a planted credential, in a repository and in a worktree, and a scan of no commits"
