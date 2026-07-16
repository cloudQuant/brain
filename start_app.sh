#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STARTUP_ATTEMPTS="${BRAINDAILY_STARTUP_ATTEMPTS:-60}"
STARTUP_DELAY_SECONDS="${BRAINDAILY_STARTUP_DELAY_SECONDS:-2}"
CURL_CONNECT_TIMEOUT="${BRAINDAILY_CURL_CONNECT_TIMEOUT:-2}"
CURL_MAX_TIME="${BRAINDAILY_CURL_MAX_TIME:-5}"
DOCKER_CLEANUP_ARMED=0

usage() {
  printf 'Usage: %s [dev|local|docker]\n' "$(basename "$0")" >&2
}

ensure_docker_path() {
  if command -v docker >/dev/null 2>&1; then
    return
  fi

  local candidate
  for candidate in \
    /Applications/Docker.app/Contents/Resources/bin \
    /opt/homebrew/bin \
    /usr/local/bin; do
    if [ -x "$candidate/docker" ]; then
      export PATH="$candidate:$PATH"
      return
    fi
  done
}

require_docker_compose() {
  ensure_docker_path
  if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
    printf 'Docker Compose is required for docker mode. Start Docker Desktop and try again.\n' >&2
    exit 1
  fi
}

wait_for_url() {
  local description="$1"
  local url="$2"
  local attempt=1

  while ! curl --fail --silent --show-error \
    --connect-timeout "$CURL_CONNECT_TIMEOUT" --max-time "$CURL_MAX_TIME" \
    "$url" >/dev/null 2>&1; do
    if (( attempt >= STARTUP_ATTEMPTS )); then
      printf 'Timed out waiting for %s at %s.\n' "$description" "$url" >&2
      return 1
    fi
    sleep "$STARTUP_DELAY_SECONDS"
    ((attempt += 1))
  done
}

cleanup_docker_on_exit() {
  local exit_code="$?"

  trap - EXIT INT TERM
  if [ "$DOCKER_CLEANUP_ARMED" = "1" ]; then
    printf 'Docker startup did not complete; cleaning up the Compose stack while preserving volumes...\n' >&2
    set +e
    docker compose down --remove-orphans >&2
  fi
  exit "$exit_code"
}

arm_docker_cleanup() {
  DOCKER_CLEANUP_ARMED=1
  trap cleanup_docker_on_exit EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
}

disarm_docker_cleanup() {
  DOCKER_CLEANUP_ARMED=0
  trap - EXIT INT TERM
}

start_docker() {
  local status=0

  require_docker_compose
  cd "$PROJECT_ROOT"
  docker compose config --quiet
  printf 'Building and starting BrainDaily in explicit Docker mode...\n'
  arm_docker_cleanup
  docker compose up --detach --build

  if ! wait_for_url 'backend API' 'http://127.0.0.1:8000/api/v1/health'; then
    status=1
  fi
  if ! wait_for_url 'frontend' 'http://127.0.0.1:5173/'; then
    status=1
  fi

  if (( status != 0 )); then
    docker compose ps >&2 || true
    docker compose logs --tail=50 backend frontend >&2 || true
    return "$status"
  fi

  disarm_docker_cleanup

  printf 'BrainDaily Docker services are running.\n'
  printf 'Frontend: http://127.0.0.1:5173\n'
  printf 'Backend:  http://127.0.0.1:8000/api/v1/health\n'
  printf 'OpenAPI:  http://127.0.0.1:8000/docs\n'
}

mode="${1:-dev}"
if (( $# > 1 )); then
  usage
  exit 2
fi

case "$mode" in
  dev|local)
    exec "$PROJECT_ROOT/restart_dev.sh"
    ;;
  docker)
    start_docker
    ;;
  *)
    usage
    exit 2
    ;;
esac
