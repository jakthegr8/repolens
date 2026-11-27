#!/usr/bin/env bash
# End-to-end check of the demo overlay (spec: demo-deploy), on this machine. Starts the stack with
# compose.demo.yml under the name demo.localhost, which Caddy serves with its own local CA, then checks what a
# visitor sees: plain HTTP redirects, a request without the password gets 401, and with it the home page and the
# API's own answer come back through the web app's guard, with the security headers; a page on another site gets
# 403, and a body over the cap 413. Then what the host exposes: only Caddy publishes beyond 127.0.0.1, /sources
# is empty, and the lower caps, the memory limit and the restart policies are set. Always torn down, volumes
# included.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
overlay="$root/compose.demo.yml"
[[ -f "$overlay" ]] || { echo "FAIL: $overlay does not exist" >&2; exit 1; }
caddy_image="$(awk '$1 == "image:" && $2 ~ /^caddy:/ { print $2 }' "$overlay")"
[[ -n "$caddy_image" ]] || { echo "FAIL: compose.demo.yml names no caddy image" >&2; exit 1; }

host="demo.localhost"
export REPOLENS_DOMAIN="$host"
# Ports of the smoke's own, so that it can run beside a stack on 80, 443, 3000 or 8000.
export DEMO_HTTP_PORT="${DEMO_HTTP_PORT:-18080}" DEMO_HTTPS_PORT="${DEMO_HTTPS_PORT:-18443}"
export API_PORT="${API_PORT:-18000}" WEB_PORT="${WEB_PORT:-13000}"
url="https://$host:$DEMO_HTTPS_PORT"

# The smoke runs keyless, even where a developer's .env.local holds keys: an empty value means no key.
keyless="$(mktemp)"
printf 'services:\n  api:\n    environment:\n      ANTHROPIC_API_KEY: ""\n      VOYAGE_API_KEY: ""\n' >"$keyless"
compose=(docker compose -p repolens-demo-smoke -f "$root/docker-compose.yml" -f "$overlay" -f "$keyless")
# The password reaches curl through a netrc file, never its arguments.
netrc="$(mktemp)"
big="$(mktemp)"

cleanup() {
  "${compose[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
  rm -f "$keyless" "$netrc" "$big"
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  "${compose[@]}" logs --no-color --tail 40 >&2 || true
  exit 1
}

command -v jq >/dev/null || fail "jq is required"
command -v openssl >/dev/null || fail "openssl is required"

password="$(openssl rand -base64 24)"
REPOLENS_DEMO_HASH="$(docker run --rm "$caddy_image" caddy hash-password --plaintext "$password")" \
  || fail "caddy could not hash the password"
export REPOLENS_DEMO_HASH
printf 'machine %s login demo password %s\n' "$host" "$password" >"$netrc"

"${compose[@]}" up --build --wait --wait-timeout 300 || fail "the demo stack did not become healthy"

# The certificate comes from Caddy's local CA, which this machine does not trust: -k. The checks are about the
# proxy, not the certificate.
resolve=(--resolve "$host:$DEMO_HTTPS_PORT:127.0.0.1" --resolve "$host:$DEMO_HTTP_PORT:127.0.0.1")
status() { curl -sk "${resolve[@]}" --max-time 15 -o /dev/null -w '%{http_code}' "$@"; }
signed=(--netrc-file "$netrc")

for _ in $(seq 1 30); do
  [[ "$(status "$url/")" == "401" ]] && break
  sleep 1
done
[[ "$(status "$url/")" == "401" ]] || fail "a request without the password was not refused with 401"
[[ "$(status -u "demo:not-the-password" "$url/")" == "401" ]] || fail "a wrong password was not refused with 401"
[[ "$(status "http://$host:$DEMO_HTTP_PORT/")" == "308" ]] || fail "plain HTTP did not redirect to HTTPS"

home="$(curl -fsSk "${resolve[@]}" "${signed[@]}" --max-time 15 "$url/")" || fail "the home page did not load"
grep -q "RepoLens" <<<"$home" || fail "the home page does not mention RepoLens"
headers="$(curl -fsSk "${resolve[@]}" "${signed[@]}" --max-time 15 -o /dev/null -D - "$url/")" \
  || fail "the home page did not load"
grep -qi '^strict-transport-security: max-age=31536000' <<<"$headers" || fail "the proxy sends no HSTS header"
grep -qi '^x-content-type-options: nosniff' <<<"$headers" || fail "the proxy sends no nosniff header"
grep -qi '^referrer-policy: no-referrer' <<<"$headers" || fail "the proxy sends no Referrer-Policy header"
grep -qi "^content-security-policy: default-src 'self'" <<<"$headers" \
  || fail "the web app's Content-Security-Policy did not come through the proxy"

# The guard serves the demo's host name, so the API's own 404 comes back, not the guard's 403.
current="$(curl -sk "${resolve[@]}" "${signed[@]}" --max-time 15 "$url/api/repos/current")"
[[ "$(jq -r '.detail' <<<"$current" 2>/dev/null)" == "no repository has been ingested" ]] \
  || fail "GET /api/repos/current did not reach the API through the guard: $current"
[[ "$(status "${signed[@]}" -X POST "$url/api/ask" -H 'content-type: application/json' \
  -H 'origin: https://attacker.example' -d '{"question": "x"}')" == "403" ]] \
  || fail "a POST from another site was not refused with 403"
head -c 3000000 /dev/zero >"$big"
[[ "$(status "${signed[@]}" -X POST "$url/api/ask" -H 'content-type: application/json' \
  --data-binary "@$big")" == "413" ]] || fail "a body over 2 MB was not refused with 413"
[[ "$(status "${signed[@]}" -X POST "$url/api/repos" -H 'content-type: application/json' \
  -d '{"source": "deploy"}')" == "400" ]] || fail "a folder of the host was not refused with 400"
[[ -z "$("${compose[@]}" exec -T api ls -A /sources)" ]] || fail "/sources is not empty in the demo"

services="$("${compose[@]}" ps --all --format json | jq -s .)"
jq -e '[.[] | select(.Service != "caddy") | (.Publishers // [])[] | select(.PublishedPort != 0) | .URL]
       | all(. == "127.0.0.1")' <<<"$services" >/dev/null || fail "a service other than caddy publishes beyond 127.0.0.1"
jq -e '[.[] | select(.Service == "db") | (.Publishers // [])[] | select(.PublishedPort != 0)] | length == 0' \
  <<<"$services" >/dev/null || fail "the database publishes a port"
# Guards the checks above, which would pass vacuously if no port were found at all.
jq -e '[.[] | select(.Service == "caddy") | (.Publishers // [])[] | select(.PublishedPort != 0) | .TargetPort]
       | unique == [80, 443]' <<<"$services" >/dev/null || fail "caddy does not publish 80 and 443"

config="$("${compose[@]}" config --format json)"
jq -e '.services.api.environment
       | .REPOLENS_CLONE_MAX_BYTES == "104857600" and .REPOLENS_CLONE_TIMEOUT_S == "60"
         and .REPOLENS_MAX_FILES == "5000"' <<<"$config" >/dev/null || fail "the API's ingest caps are not lowered"
for service in db api web caddy migrate; do
  id="$("${compose[@]}" ps --all -q "$service")"
  [[ -n "$id" ]] || fail "no container for $service"
  policy="$(docker inspect -f '{{.HostConfig.RestartPolicy.Name}}' "$id")"
  if [[ "$service" == "migrate" ]]; then
    [[ "$policy" == "no" || -z "$policy" ]] || fail "the one-shot migrate service restarts: $policy"
  else
    [[ "$policy" == "unless-stopped" ]] || fail "$service restarts with '$policy', not unless-stopped"
  fi
done
memory="$(docker inspect -f '{{.HostConfig.Memory}}' "$("${compose[@]}" ps -q api)")"
[[ "$memory" == "2147483648" ]] || fail "the API's memory limit is $memory bytes, not 2 GiB"

echo "ok: demo smoke passed"
