#!/usr/bin/env bash
# End-to-end check of the local stack (spec: local-stack). Builds and starts db, api and web, then checks:
# health and the home page; loopback-only ports with no database port; no root process; an ingest of a mounted
# folder whose planted secret is skipped, although the folder tries to hide it from the scanner; a read-only
# /sources; an image that needs no network for its model, grammars, scanner or git; and the degraded path with
# the database stopped. The stack is always torn down, volumes included.
set -euo pipefail

compose=(docker compose -p repolens-smoke)
api="http://127.0.0.1:${API_PORT:-8000}"
web="http://127.0.0.1:${WEB_PORT:-3000}"
root="$(cd "$(dirname "$0")/.." && pwd)"

# The folder the API may index: tiny-shop, plus a token generated at run time that the folder tries to hide
# from the scanner twice, with an in-tree .gitleaks.toml that allow-lists every path and a gitleaks:allow
# comment. RepoLens runs gitleaks with its own config and ignores inline allows, so the file must be skipped.
sources="$(mktemp -d)"
chmod 755 "$sources"  # mktemp makes it owner-only; the API's non-root user must be able to enter it
cp -R "$root/evals/fixtures/tiny-shop" "$sources/tiny-shop"
token="ghp_$(python3 -c 'import secrets, string; print("".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(36)))')"
printf 'GITHUB_TOKEN = "%s"  # gitleaks:allow\n' "$token" >"$sources/tiny-shop/app/leaked.py"
printf "[allowlist]\npaths = ['''.*''']\n" >"$sources/tiny-shop/.gitleaks.toml"
export REPOLENS_SOURCES="$sources"

cleanup() {
  "${compose[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
  rm -rf "$sources"
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  "${compose[@]}" logs --no-color --tail 40 >&2 || true
  exit 1
}

# Responses are captured before grep reads them: piping curl into `grep -q` under pipefail can fail a
# correct page when grep exits early and curl gets SIGPIPE.
fetch() { curl -fsS --max-time 15 "$1"; }
psql() { "${compose[@]}" exec -T db psql -U repolens -d repolens -Atc "$1"; }

command -v jq >/dev/null || fail "jq is required"

"${compose[@]}" up --build --wait --wait-timeout 240 || fail "the stack did not become healthy"

applied="$(psql "SELECT name FROM schema_migrations")" || fail "could not read schema_migrations"
grep -qx "0001_index.sql" <<<"$applied" || fail "the migrate service did not apply 0001_index.sql"

health="$(fetch "$api/health")" || fail "API health did not answer"
grep -q '"status":"ok"' <<<"$health" || fail "API health is not ok: $health"
home="$(fetch "$web/")" || fail "the web home page did not load"
grep -q "RepoLens" <<<"$home" || fail "the home page does not mention RepoLens"
grep -q "API ok" <<<"$home" || fail "the home page does not show API ok"

services="$("${compose[@]}" ps --format json | jq -s .)"
jq -e '[.[] | select(.Service == "db") | (.Publishers // [])[] | select(.PublishedPort != 0)] | length == 0' \
  <<<"$services" >/dev/null || fail "the database publishes a port"
jq -e '[.[] | (.Publishers // [])[] | select(.PublishedPort != 0) | .URL] | all(. == "127.0.0.1")' \
  <<<"$services" >/dev/null || fail "a port is published beyond 127.0.0.1"
# Guards the check above, which would pass vacuously if no port were found at all.
jq -e '[.[] | select(.Service == "api" or .Service == "web")
        | select([(.Publishers // [])[] | select(.PublishedPort != 0 and .URL == "127.0.0.1")] | length > 0)
        | .Service] | sort == ["api", "web"]' \
  <<<"$services" >/dev/null || fail "api and web do not both publish a port on 127.0.0.1"

for service in api web; do
  uid="$("${compose[@]}" exec -T "$service" id -u)"
  [[ "$uid" != "0" ]] || fail "$service runs as root"
done

started="$(curl -fsS --max-time 15 -X POST "$api/repos" -H 'content-type: application/json' \
  -d '{"source": "tiny-shop"}')" || fail "POST /repos did not start an ingest"
report=""
for _ in $(seq 1 120); do
  report="$(fetch "$api/repos/current" || true)"
  if jq -e '.last_attempt.status == "failed"' <<<"$report" >/dev/null 2>&1; then
    fail "the ingest failed: $(jq -r '.last_attempt.error' <<<"$report")"
  fi
  jq -e '.last_attempt == null and .index.status == "ready"' <<<"$report" >/dev/null 2>&1 && break
  sleep 1
done
jq -e --argjson id "$(jq '.id' <<<"$started")" '.index.id == $id and .index.status == "ready"' \
  <<<"$report" >/dev/null 2>&1 || fail "the ingest did not finish: $report"
reason="$(psql "SELECT reason FROM skipped_files WHERE path = 'app/leaked.py'")" || fail "could not read the skips"
[[ "$reason" == "secret" ]] || fail "the planted token's file was not skipped as a secret (got '$reason')"
stored="$(psql "SELECT (SELECT count(*) FROM files WHERE content LIKE '%${token}%')
  + (SELECT count(*) FROM chunks WHERE text LIKE '%${token}%' OR header LIKE '%${token}%')
  + (SELECT count(*) FROM skipped_files WHERE detail LIKE '%${token}%')")"
[[ "$stored" == "0" ]] || fail "the planted token reached the index"
results="$(curl -fsS --max-time 60 -X POST "$api/search" -H 'content-type: application/json' \
  -d '{"q": "how are passwords hashed"}')" || fail "search did not answer"
jq -e '.hits | length > 0' <<<"$results" >/dev/null || fail "search returned no hits"

if refused="$("${compose[@]}" exec -T api sh -c 'touch /sources/written-by-the-api' 2>&1)"; then
  fail "the API container could write to /sources"
fi
grep -q "Read-only file system" <<<"$refused" || fail "the write to /sources failed for another reason: $refused"

# With no network at all, the image still loads its model and the four grammars, and runs gitleaks and git.
image="repolens-smoke-api"
docker image inspect "$image" >/dev/null 2>&1 || fail "no image named $image: compose named the API image differently"
docker run --rm --network none --entrypoint python "$image" -c '
from repolens.config import Settings
from repolens.embeddings import load_embedder
from repolens.ingest.chunker import chunk_file
embedder = load_embedder(Settings().embedder)
assert all(chunk_file(path, "x = 1\n", embedder) for path in ("a.py", "a.ts", "a.tsx", "a.js"))
' >/dev/null || fail "the image needs the network for its model or its grammars"
docker run --rm --network none --entrypoint gitleaks "$image" version >/dev/null || fail "gitleaks does not run offline"
docker run --rm --network none --entrypoint git "$image" --version >/dev/null || fail "git is missing from the image"

"${compose[@]}" stop db >/dev/null
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "$api/health")"
[[ "$code" == "503" ]] || fail "API health returned $code with the database stopped, expected 503"
home="$(fetch "$web/")" || fail "the web home page did not load with the database stopped"
grep -q "API degraded: database unavailable" <<<"$home" || fail "the home page does not show the degraded state"

echo "ok: compose smoke passed"
