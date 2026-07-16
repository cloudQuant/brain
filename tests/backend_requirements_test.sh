#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

docker run --rm \
  -v "$PROJECT_ROOT/backend:/app:ro" \
  -w /app \
  python:3.12-slim \
  pip install --dry-run --disable-pip-version-check -r requirements.txt

printf 'Backend requirements resolve in the Docker build environment.\n'
