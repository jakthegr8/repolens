#!/usr/bin/env bash
# End-to-end check of the local stack (spec: local-stack). Builds and starts db, api and web, then checks:
# health and the home page; loopback-only ports with no database port; no root process; and the degraded
# path with the database stopped. The stack is always torn down, volumes included.
set -euo pipefail

compose=(docker compose -p repolens-smoke)
api="http://127.0.0.1:${API_PORT:-8000}"
web="http://127.0.0.1:${WEB_PORT:-3000}"

cleanup() { "${compose[@]}" down -v --remove-orphans >/dev/null 2>&1 || true; }
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  "${compose[@]}" logs --no-color --tail 40 >&2 || true
  exit 1
}

"${compose[@]}" up --build --wait --wait-timeout 240 || fail "the stack did not become healthy"

curl -fsS "$api/health" | grep -q '"status":"ok"' || fail "API health is not ok"
home="$(curl -fsS "$web/")" || fail "the web home page did not load"
grep -q "RepoLens" <<<"$home" || fail "the home page does not mention RepoLens"
grep -q "API ok" <<<"$home" || fail "the home page does not show API ok"

services="$("${compose[@]}" ps --format json | jq -s .)"
jq -e '[.[] | select(.Service == "db") | (.Publishers // [])[] | select(.PublishedPort != 0)] | length == 0' \
  <<<"$services" >/dev/null || fail "the database publishes a port"
jq -e '[.[] | (.Publishers // [])[] | select(.PublishedPort != 0) | .URL] | all(. == "127.0.0.1")' \
  <<<"$services" >/dev/null || fail "a port is published beyond 127.0.0.1"

for service in api web; do
  uid="$("${compose[@]}" exec -T "$service" id -u)"
  [[ "$uid" != "0" ]] || fail "$service runs as root"
done

"${compose[@]}" stop db >/dev/null
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$api/health")"
[[ "$code" == "503" ]] || fail "API health returned $code with the database stopped, expected 503"
curl -fsS "$web/" | grep -q "API degraded: database unavailable" || fail "the home page does not show the degraded state"

echo "ok: compose smoke passed"
