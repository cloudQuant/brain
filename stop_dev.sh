#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$PROJECT_ROOT/frontend"
BACKEND_DIR="$PROJECT_ROOT/backend"
VITE_PORT="${BRAINDAILY_VITE_PORT:-5173}"
BACKEND_PORT="${BRAINDAILY_BACKEND_PORT:-8000}"
PID_DIR="${BRAINDAILY_PID_DIR:-${TMPDIR:-/tmp}/braindaily-dev}"
DRY_RUN="${BRAINDAILY_DRY_RUN:-0}"
STOP_WAIT_ATTEMPTS="${BRAINDAILY_STOP_WAIT_ATTEMPTS:-20}"
STOP_WAIT_DELAY_SECONDS="${BRAINDAILY_STOP_WAIT_DELAY_SECONDS:-0.1}"

process_cwd() {
  local pid="$1"

  command -v lsof >/dev/null 2>&1 || return 1
  lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1
}

cwd_belongs_to_checkout() {
  local actual_cwd="$1"
  local expected_root="$2"
  local canonical_actual canonical_expected

  canonical_actual="$(cd "$actual_cwd" 2>/dev/null && pwd -P)" || return 1
  canonical_expected="$(cd "$expected_root" 2>/dev/null && pwd -P)" || return 1

  case "$canonical_actual/" in
    "$canonical_expected/"*) return 0 ;;
    *) return 1 ;;
  esac
}

active_process_group_pids() {
  local process_group="$1"

  ps -axo pid=,pgid=,state= 2>/dev/null \
    | awk -v target="$process_group" '$2 == target && $3 !~ /^Z/ { print $1 }'
}

process_group_is_active() {
  local process_group="$1"
  local pids

  pids="$(active_process_group_pids "$process_group")"
  [ -n "$pids" ]
}

process_group_belongs_to_checkout() {
  local description="$1"
  local process_group="$2"
  local expected_cwd="$3"
  local pid actual_cwd pids

  pids="$(active_process_group_pids "$process_group")"
  [ -n "$pids" ] || return 1
  while IFS= read -r pid; do
    [ -n "$pid" ] || continue
    actual_cwd="$(process_cwd "$pid" || true)"
    if [ -z "$actual_cwd" ] || ! cwd_belongs_to_checkout "$actual_cwd" "$expected_cwd"; then
      printf '%s process group %s contains PID %s with cwd %q, outside %s; refusing to kill the group.\n' \
        "$description" "$process_group" "$pid" "$actual_cwd" "$expected_cwd" >&2
      return 1
    fi
  done <<< "$pids"
}

wait_for_process_group_exit() {
  local process_group="$1"
  local attempt=1

  while process_group_is_active "$process_group" \
    && (( attempt <= STOP_WAIT_ATTEMPTS )); do
    sleep "$STOP_WAIT_DELAY_SECONDS"
    ((attempt += 1))
  done
  ! process_group_is_active "$process_group"
}

owned_listener_pids() {
  local port="$1"
  local expected_cwd="$2"
  local pid actual_cwd pids

  command -v lsof >/dev/null 2>&1 || return 1
  pids="$(lsof -nP -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  while IFS= read -r pid; do
    [ -n "$pid" ] || continue
    actual_cwd="$(process_cwd "$pid" || true)"
    if [ -n "$actual_cwd" ] && cwd_belongs_to_checkout "$actual_cwd" "$expected_cwd"; then
      printf '%s\n' "$pid"
    fi
  done <<< "$pids"
}

stop_process_group() {
  local description="$1"
  local pid_file="$2"
  local expected_cwd="$3"
  local process_group="$4"
  local current_group

  if ! process_group_is_active "$process_group"; then
    [ "$DRY_RUN" = "1" ] || rm -f "$pid_file"
    return 0
  fi

  current_group="$(ps -o pgid= -p "$$" 2>/dev/null | tr -d '[:space:]')"
  if [ -z "$current_group" ] || [ "$process_group" = "$current_group" ]; then
    printf '%s process group %s is not isolated from stop_dev.sh; refusing to kill it.\n' \
      "$description" "$process_group" >&2
    return 1
  fi
  if ! process_group_belongs_to_checkout "$description" "$process_group" "$expected_cwd"; then
    return 1
  fi

  if [ "$DRY_RUN" = "1" ]; then
    printf '  DRY RUN: stop owned %s process group %s under %s\n' \
      "$description" "$process_group" "$expected_cwd"
    return 0
  fi

  kill -TERM -- "-$process_group" 2>/dev/null || true
  if ! wait_for_process_group_exit "$process_group"; then
    printf '  Owned %s process group %s did not stop after SIGTERM; sending SIGKILL.\n' \
      "$description" "$process_group" >&2
    kill -KILL -- "-$process_group" 2>/dev/null || true
    if ! wait_for_process_group_exit "$process_group"; then
      printf 'Owned %s process group %s is still active; preserving %s.\n' \
        "$description" "$process_group" "$pid_file" >&2
      return 1
    fi
  fi

  # No process in the isolated owned group remains, so none of its listeners
  # can remain. Only now is it safe to discard the ownership record.
  rm -f "$pid_file"
  printf '  Stopped owned %s process group %s\n' "$description" "$process_group"
}

stop_legacy_pid() {
  local description="$1"
  local pid_file="$2"
  local expected_cwd="$3"
  local port="$4"
  local pid="$5"
  local actual_cwd attempt=1 remaining_listeners

  if kill -0 "$pid" 2>/dev/null; then
    actual_cwd="$(process_cwd "$pid" || true)"
    if [ -z "$actual_cwd" ] || ! cwd_belongs_to_checkout "$actual_cwd" "$expected_cwd"; then
      printf '%s PID %s has cwd %q, outside %s; refusing to kill it.\n' \
        "$description" "$pid" "$actual_cwd" "$expected_cwd" >&2
      return 1
    fi

    if [ "$DRY_RUN" = "1" ]; then
      printf '  DRY RUN: stop legacy owned %s PID %s (cwd %s)\n' \
        "$description" "$pid" "$actual_cwd"
      return 0
    fi

    kill "$pid" 2>/dev/null || true
    while kill -0 "$pid" 2>/dev/null && (( attempt <= STOP_WAIT_ATTEMPTS )); do
      sleep "$STOP_WAIT_DELAY_SECONDS"
      ((attempt += 1))
    done
    if kill -0 "$pid" 2>/dev/null; then
      printf 'Owned %s PID %s did not stop after SIGTERM; preserving %s.\n' \
        "$description" "$pid" "$pid_file" >&2
      return 1
    fi
  elif [ "$DRY_RUN" = "1" ]; then
    printf '  DRY RUN: legacy %s PID %s is no longer active\n' "$description" "$pid"
    return 0
  fi

  remaining_listeners="$(owned_listener_pids "$port" "$expected_cwd" || true)"
  if [ -n "$remaining_listeners" ]; then
    printf 'Legacy %s PID %s exited but checkout-owned listener PID(s) %s remain; preserving %s.\n' \
      "$description" "$pid" "$(printf '%s' "$remaining_listeners" | tr '\n' ' ')" "$pid_file" >&2
    return 1
  fi

  rm -f "$pid_file"
  printf '  Stopped legacy owned %s PID %s\n' "$description" "$pid"
}

stop_pid_file() {
  local description="$1"
  local pid_file="$2"
  local expected_cwd="$3"
  local port="$4"
  local record process_group pid

  [ -f "$pid_file" ] || return 0
  record="$(tr -d '[:space:]' < "$pid_file" 2>/dev/null || true)"
  if [[ "$record" =~ ^pgid:([0-9]+)$ ]]; then
    process_group="${BASH_REMATCH[1]}"
    stop_process_group "$description" "$pid_file" "$expected_cwd" "$process_group"
    return
  fi
  if ! [[ "$record" =~ ^[0-9]+$ ]]; then
    printf 'Untrusted %s PID file %s contains %q; refusing to kill any process.\n' \
      "$description" "$pid_file" "$record" >&2
    return 1
  fi
  pid="$record"
  stop_legacy_pid "$description" "$pid_file" "$expected_cwd" "$port" "$pid"
}

check_port_is_free() {
  local description="$1"
  local port="$2"
  local pids display_pids

  if ! command -v lsof >/dev/null 2>&1; then
    if [ "$DRY_RUN" = "1" ]; then
      printf '  DRY RUN: cannot inspect %s port %s because lsof is unavailable; no listener will be stopped.\n' \
        "$description" "$port"
      return 0
    fi
    printf 'Cannot verify %s port %s because lsof is unavailable.\n' "$description" "$port" >&2
    return 1
  fi

  pids="$(lsof -nP -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [ -n "$pids" ]; then
    display_pids="$(printf '%s' "$pids" | tr '\n' ' ' | sed 's/ $//')"
    if [ "$DRY_RUN" = "1" ]; then
      printf '  DRY RUN: %s port %s is occupied; no listener will be stopped. PID(s): %s\n' \
        "$description" "$port" "$display_pids"
      return 0
    fi
    printf '%s port %s is still occupied by PID(s) %s. Refusing to kill processes not proven to belong to this checkout.\n' \
      "$description" "$port" "$display_pids" >&2
    return 1
  fi
}

status=0
printf 'Stopping BrainDaily local development services...\n'
stop_pid_file 'Vite' "$PID_DIR/frontend.pid" "$FRONTEND_DIR" "$VITE_PORT" || status=1
stop_pid_file 'Uvicorn' "$PID_DIR/backend.pid" "$BACKEND_DIR" "$BACKEND_PORT" || status=1
check_port_is_free 'Vite' "$VITE_PORT" || status=1
check_port_is_free 'Uvicorn' "$BACKEND_PORT" || status=1

if (( status != 0 )); then
  printf 'BrainDaily local services were not stopped because ownership could not be verified.\n' >&2
  exit "$status"
fi

printf 'BrainDaily local development services stopped.\n'
