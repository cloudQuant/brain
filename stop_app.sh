#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DRY_RUN="${BRAINDAILY_DRY_RUN:-0}"

usage() {
  printf 'Usage: %s [dev|local|docker|all]\n' "$(basename "$0")" >&2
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

docker_compose_is_available() {
  ensure_docker_path
  command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1
}

stop_docker() {
  if ! docker_compose_is_available; then
    printf 'Docker Compose is required for docker mode. Start Docker Desktop and try again.\n' >&2
    exit 1
  fi

  cd "$PROJECT_ROOT"
  printf 'Stopping BrainDaily Docker services...\n'
  docker compose down --remove-orphans
  printf 'Docker services stopped; named MySQL and MongoDB volumes were preserved.\n'
}

stop_running_docker_stack_if_present() {
  local running_services

  # Dry-run must not inspect or change an external Docker daemon. Local cleanup
  # below remains a no-op under BRAINDAILY_DRY_RUN as well.
  [ "$DRY_RUN" = "1" ] && return 0
  docker_compose_is_available || return 0

  if ! running_services="$(
    cd "$PROJECT_ROOT"
    docker compose ps --status running --quiet
  )"; then
    printf 'Unable to inspect BrainDaily Docker services; continuing with local cleanup only.\n' >&2
    return 0
  fi
  [ -n "$running_services" ] || return 0

  printf 'Detected running BrainDaily Docker services; stopping them before local cleanup.\n'
  stop_docker
}

stop_all() {
  local status=0

  stop_running_docker_stack_if_present || status=1
  "$PROJECT_ROOT/stop_dev.sh" || status=1
  return "$status"
}

mode="${1:-all}"
if (( $# > 1 )); then
  usage
  exit 2
fi

case "$mode" in
  dev|local)
    exec "$PROJECT_ROOT/stop_dev.sh"
    ;;
  docker)
    stop_docker
    ;;
  all)
    stop_all
    ;;
  *)
    usage
    exit 2
    ;;
esac
