#!/usr/bin/env bash
# Proves the secret scan catches a credential: plants a freshly generated, credential-shaped token in a
# throwaway repository and expects the scan to fail on it. The token is never written into this repository.
# It runs scripts/secret-scan.sh, the scan that make secrets runs.
set -euo pipefail

export GITLEAKS_IMAGE="${GITLEAKS_IMAGE:-ghcr.io/gitleaks/gitleaks:v8.30.1}"
scan="$(dirname "$0")/secret-scan.sh"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

token="ghp_$(python3 -c 'import secrets, string; a = string.ascii_letters + string.digits; print("".join(secrets.choice(a) for _ in range(36)))')"
git -C "$scratch" init -q
printf 'GITHUB_TOKEN=%s\n' "$token" >"$scratch/config.txt"
git -C "$scratch" add config.txt
git -C "$scratch" -c user.name=selftest -c user.email=selftest@example.invalid commit -q -m "plant token"

if output="$("$scan" "$scratch" 2>&1)"; then
  echo "FAIL: the secret scan passed a repository that contains a credential" >&2
  exit 1
fi
# A non-zero exit alone could be a scanner error; require the finding itself.
if ! grep -q "leaks found: 1" <<<"$output"; then
  printf 'FAIL: the scan failed without reporting the planted credential:\n%s\n' "$output" >&2
  exit 1
fi
echo "ok: the secret scan rejects a planted credential"
