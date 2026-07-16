#!/usr/bin/env bash

set -euo pipefail

for path in sw.js registerSW.js; do
  headers="$(curl --silent --show-error --head "http://127.0.0.1:5173/$path")"
  if ! printf '%s' "$headers" | rg -qi '^cache-control: no-cache'; then
    printf '%s must be served with Cache-Control: no-cache.\n' "$path" >&2
    printf '%s\n' "$headers" >&2
    exit 1
  fi
done

printf 'PWA update entry points are not long-cached.\n'
