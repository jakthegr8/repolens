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

# Responses are captured before grep reads them: piping curl into `grep -q` under pipefail can fail a
# correct page when grep exits early and curl gets SIGPIPE.
fetch() { curl -fsS --max-time 15 "$1"; }

command -v jq >/dev/null || fail "jq is required"

"${compose[@]}" up --build --wait --wait-timeout 240 || fail "the stack did not become healthy"

applied="$("${compose[@]}" exec -T db psql -U repolens -d repolens -Atc "SELECT name FROM schema_migrations")" \
  || fail "could not read schema_migrations"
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

"${compose[@]}" stop db >/dev/null
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "$api/health")"
[[ "$code" == "503" ]] || fail "API health returned $code with the database stopped, expected 503"
home="$(fetch "$web/")" || fail "the web home page did not load with the database stopped"
grep -q "API degraded: database unavailable" <<<"$home" || fail "the home page does not show the degraded state"

echo "ok: compose smoke passed"
