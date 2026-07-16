#!/usr/bin/env bash

set -euo pipefail

RESPONSE_BODY="$(mktemp)"
RESPONSE_HEADERS="$(mktemp)"
EMAIL="proxy-check-$(date +%s%N)@example.com"

cleanup() {
  rm -f "$RESPONSE_BODY" "$RESPONSE_HEADERS"
}

trap cleanup EXIT

status="$(curl --silent --show-error \
  --output "$RESPONSE_BODY" \
  --dump-header "$RESPONSE_HEADERS" \
  --write-out '%{http_code}' \
  --request POST http://127.0.0.1:5173/api/v1/auth/register \
  --header 'Content-Type: application/json' \
  --data "{\"email\":\"$EMAIL\",\"password\":\"StrongPass1\",\"display_name\":\"Proxy Check\"}")"

if [ "$status" != '201' ]; then
  printf 'Expected a 201 JSON registration response through the frontend, got HTTP %s.\n' "$status" >&2
  cat "$RESPONSE_BODY" >&2
  exit 1
fi

if ! rg -qi '^content-type: application/json' "$RESPONSE_HEADERS"; then
  printf 'Registration response was not JSON.\n' >&2
  cat "$RESPONSE_HEADERS" >&2
  exit 1
fi

if ! rg -q '"access_token"' "$RESPONSE_BODY"; then
  printf 'Registration response did not include an access token.\n' >&2
  cat "$RESPONSE_BODY" >&2
  exit 1
fi

printf 'Production frontend proxies registration requests to the API.\n'
