#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

docker run --rm \
  -v "$PROJECT_ROOT/frontend:/app:ro" \
  -w /app \
  node:24-alpine \
  npm ci --dry-run

printf 'Frontend lockfile works in the Docker build environment.\n'
