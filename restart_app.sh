#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  printf 'Usage: %s [dev|docker]\n' "$(basename "$0")" >&2
}

mode="${1:-dev}"
if (( $# > 1 )); then
  usage
  exit 2
fi

case "$mode" in
  dev)
    exec "$PROJECT_ROOT/restart_dev.sh"
    ;;
  docker)
    "$PROJECT_ROOT/stop_app.sh" docker
    exec "$PROJECT_ROOT/start_app.sh" docker
    ;;
  *)
    usage
    exit 2
    ;;
esac
