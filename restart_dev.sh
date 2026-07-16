#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
FRONTEND_DIR="$PROJECT_ROOT/frontend"
ENV_FILE="${BRAINDAILY_ENV_FILE:-$PROJECT_ROOT/.env}"
CONDA_BIN="${BRAINDAILY_CONDA_BIN:-/Users/yunjinqi/opt/anaconda3/bin/conda}"
NPM_BIN="${BRAINDAILY_NPM_BIN:-npm}"
VITE_PORT="${BRAINDAILY_VITE_PORT:-5173}"
BACKEND_PORT="${BRAINDAILY_BACKEND_PORT:-8000}"
STARTUP_ATTEMPTS="${BRAINDAILY_STARTUP_ATTEMPTS:-60}"
STARTUP_DELAY_SECONDS="${BRAINDAILY_STARTUP_DELAY_SECONDS:-2}"
CURL_CONNECT_TIMEOUT="${BRAINDAILY_CURL_CONNECT_TIMEOUT:-2}"
CURL_MAX_TIME="${BRAINDAILY_CURL_MAX_TIME:-5}"
DB_STARTUP_ATTEMPTS="${BRAINDAILY_DB_STARTUP_ATTEMPTS:-15}"
DB_STARTUP_DELAY_SECONDS="${BRAINDAILY_DB_STARTUP_DELAY_SECONDS:-1}"
LOG_DIR="${BRAINDAILY_LOG_DIR:-${TMPDIR:-/tmp}/braindaily-dev/logs}"
PID_DIR="${BRAINDAILY_PID_DIR:-${TMPDIR:-/tmp}/braindaily-dev}"
DRY_RUN="${BRAINDAILY_DRY_RUN:-0}"
LOCAL_CLEANUP_ARMED=0

load_env_file() {
  local line key value

  [ -f "$ENV_FILE" ] || return 0
  printf 'Loading local configuration from %s\n' "$ENV_FILE"
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="${line#export }"
    case "$line" in
      ''|'#'*) continue ;;
    esac
    [[ "$line" == *=* ]] || continue
    key="${line%%=*}"
    value="${line#*=}"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    if [ -n "${!key+x}" ]; then
      continue
    fi
    if [[ "$value" == \"*\" && "$value" == *\" ]]; then
      value="${value:1:${#value}-2}"
    elif [[ "$value" == \'*\' && "$value" == *\' ]]; then
      value="${value:1:${#value}-2}"
    fi
    export "$key=$value"
  done < "$ENV_FILE"
}

print_command() {
  printf '  DRY RUN:'
  printf ' %q' "$@"
  printf '\n'
}

redact_url() {
  local url="$1"

  if [[ "$url" =~ ^([^:]+://)([^:/@]+):([^@]*)@(.*)$ ]]; then
    printf '%s%s:***@%s' "${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}" "${BASH_REMATCH[4]}"
  else
    printf '%s' "$url"
  fi
}

run_command() {
  if [ "$DRY_RUN" = "1" ]; then
    print_command "$@"
  else
    "$@"
  fi
}

require_executable() {
  local description="$1"
  local executable="$2"

  if [[ "$executable" == */* ]]; then
    if [ ! -x "$executable" ]; then
      printf '%s was not found or is not executable: %s\n' "$description" "$executable" >&2
      exit 1
    fi
  elif ! command -v "$executable" >/dev/null 2>&1; then
    printf '%s was not found on PATH: %s\n' "$description" "$executable" >&2
    exit 1
  fi
}

conda_python() {
  "$CONDA_BIN" run -n base python "$@"
}

requirements_are_satisfied() {
  BRAINDAILY_REQUIREMENTS_FILE="$BACKEND_DIR/requirements.txt" \
    conda_python -c '
import os
from importlib.metadata import PackageNotFoundError, distribution, version
from pathlib import Path

try:
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    from packaging.version import Version
except ImportError:
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.utils import canonicalize_name
    from pip._vendor.packaging.version import Version

failures = []
pending = []
for raw_line in Path(os.environ["BRAINDAILY_REQUIREMENTS_FILE"]).read_text().splitlines():
    line = raw_line.strip()
    if not line or line.startswith("#"):
        continue
    requirement = Requirement(line)
    if requirement.marker and not requirement.marker.evaluate():
        continue
    pending.append(requirement)
    try:
        installed = Version(version(requirement.name))
    except PackageNotFoundError:
        failures.append(f"{requirement.name}: missing")
        continue
    if installed not in requirement.specifier:
        failures.append(f"{requirement.name}: installed {installed}, required {requirement.specifier}")

# Validate the transitive dependency closure of BrainDaily packages only. The
# shared base environment can contain unrelated broken packages from other
# projects, which must not become a permanent startup blocker here.
checked_extras = {}
while pending:
    parent = pending.pop()
    normalized = canonicalize_name(parent.name)
    requested_extras = set(parent.extras)
    try:
        package = distribution(parent.name)
        installed = Version(package.version)
    except PackageNotFoundError:
        failures.append(f"{parent.name}: missing")
        continue
    if parent.specifier and installed not in parent.specifier:
        failures.append(
            f"{parent.name}: installed {installed}, required {parent.specifier}"
        )
    # Every dependency edge carries its own version constraint. Validate that
    # constraint before using visited state to suppress repeated expansion of
    # an already-seen package/extras combination.
    if (
        normalized in checked_extras
        and requested_extras <= checked_extras[normalized]
    ):
        continue
    checked_extras.setdefault(normalized, set()).update(requested_extras)
    marker_extras = requested_extras or {""}
    for raw_dependency in package.requires or []:
        dependency = Requirement(raw_dependency)
        if dependency.marker and not any(
            dependency.marker.evaluate({"extra": extra}) for extra in marker_extras
        ):
            continue
        pending.append(dependency)
if failures:
    raise SystemExit("; ".join(dict.fromkeys(failures)))
' >/dev/null 2>&1
}

backend_dependencies_are_healthy() {
  requirements_are_satisfied
}

frontend_dependencies_are_healthy() {
  local dependency_status=0

  [ -x "$FRONTEND_DIR/node_modules/.bin/vite" ] || dependency_status=1
  (
    cd "$FRONTEND_DIR"
    "$NPM_BIN" ls --depth=0 >/dev/null 2>&1
  ) || dependency_status=1
  return "$dependency_status"
}

port_is_open() {
  local url="$1"
  local default_port="$2"

  BRAINDAILY_PROBE_URL="$url" BRAINDAILY_PROBE_DEFAULT_PORT="$default_port" \
    "$CONDA_BIN" run -n base python -c '
import os, socket
from urllib.parse import urlsplit
url = os.environ["BRAINDAILY_PROBE_URL"].replace("mysql+pymysql://", "mysql://", 1)
parts = urlsplit(url)
host = parts.hostname or "127.0.0.1"
port = parts.port or int(os.environ["BRAINDAILY_PROBE_DEFAULT_PORT"])
with socket.create_connection((host, port), timeout=1):
    pass
' >/dev/null 2>&1
}

ensure_local_service_port() {
  local description="$1"
  local url="$2"
  local default_port="$3"
  local formula="$4"
  local attempt=1
  local installed_formula=''
  local safe_url

  safe_url="$(redact_url "$url")"

  if [ "$DRY_RUN" = "1" ]; then
    printf '  DRY RUN: verify %s port from %s\n' "$description" "$safe_url"
    return 0
  fi

  if port_is_open "$url" "$default_port"; then
    return 0
  fi

  if [[ "$url" == *'127.0.0.1'* || "$url" == *'localhost'* ]] \
    && command -v brew >/dev/null 2>&1; then
    installed_formula="$(
      HOMEBREW_NO_AUTO_UPDATE=1 brew list --formula 2>/dev/null \
        | awk -v prefix="$formula" '$0 == prefix || index($0, prefix "@") == 1 { print; exit }'
    )"
  fi

  if [ -n "$installed_formula" ]; then
    printf '%s port is not ready; starting Homebrew service %s...\n' \
      "$description" "$installed_formula"
    HOMEBREW_NO_AUTO_UPDATE=1 brew services start "$installed_formula" >/dev/null
    while (( attempt <= DB_STARTUP_ATTEMPTS )); do
      if port_is_open "$url" "$default_port"; then
        return 0
      fi
      sleep "$DB_STARTUP_DELAY_SECONDS"
      ((attempt += 1))
    done
  fi

  printf '%s is not reachable at %s. Start the local service and retry.\n' \
    "$description" "$safe_url" >&2
  return 1
}

mysql_app_connection_works() {
  conda_python -c '
import os
from sqlalchemy import create_engine, text
engine = create_engine(
    os.environ["BRAINDAILY_MYSQL_URL"],
    pool_pre_ping=True,
    connect_args={"connect_timeout": 3},
)
try:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
finally:
    engine.dispose()
' >/dev/null 2>&1
}

bootstrap_mysql() {
  local admin_url="$1"

  BRAINDAILY_EFFECTIVE_MYSQL_ADMIN_URL="$admin_url" \
    "$CONDA_BIN" run -n base python -c '
import os, re
import pymysql
from sqlalchemy.engine import make_url

app = make_url(os.environ["BRAINDAILY_MYSQL_URL"])
admin = make_url(os.environ["BRAINDAILY_EFFECTIVE_MYSQL_ADMIN_URL"])
account_host = os.environ["BRAINDAILY_MYSQL_APP_USER_HOST"]
database = app.database or ""
username = app.username or ""
password = app.password or ""
if not re.fullmatch(r"[A-Za-z0-9_]+", database):
    raise SystemExit("unsafe database name")
if not username or not re.fullmatch(r"[A-Za-z0-9_.-]+", username):
    raise SystemExit("unsafe application user")
if not re.fullmatch(r"[A-Za-z0-9_.:%-]+", account_host):
    raise SystemExit("unsafe application user host")

connection = pymysql.connect(
    host=admin.host or "127.0.0.1",
    port=admin.port or 3306,
    user=admin.username or "root",
    password=admin.password or "",
    database=admin.database or None,
    autocommit=True,
    connect_timeout=3,
    read_timeout=5,
    write_timeout=5,
)
try:
    quoted_user = connection.escape(username)
    quoted_host = connection.escape(account_host)
    quoted_password = connection.escape(password)
    with connection.cursor() as cursor:
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.execute(f"CREATE USER IF NOT EXISTS {quoted_user}@{quoted_host} IDENTIFIED BY {quoted_password}")
        cursor.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES "
            f"ON `{database}`.* TO {quoted_user}@{quoted_host}"
        )
finally:
    connection.close()
' >/dev/null 2>&1
}

ensure_mysql_database() {
  local admin_url
  local admin_source

  if [ "$DRY_RUN" = "1" ]; then
    printf '  DRY RUN: verify the MySQL application connection and safely bootstrap it only with admin credentials\n'
    return 0
  fi

  if mysql_app_connection_works; then
    return 0
  fi

  if [ -n "${BRAINDAILY_MYSQL_ADMIN_URL:-}" ]; then
    admin_url="$BRAINDAILY_MYSQL_ADMIN_URL"
    admin_source='BRAINDAILY_MYSQL_ADMIN_URL'
  else
    admin_url='mysql+pymysql://root@127.0.0.1:3306/mysql'
    admin_source='the local root account with no password'
  fi

  printf 'MySQL application login failed; attempting safe bootstrap with %s...\n' "$admin_source"
  if ! bootstrap_mysql "$admin_url"; then
    printf '%s\n' \
      'Unable to initialize the BrainDaily MySQL account.' \
      'Set BRAINDAILY_MYSQL_ADMIN_URL to a working local administrator URL, for example:' \
      '  BRAINDAILY_MYSQL_ADMIN_URL=mysql+pymysql://root:YOUR_PASSWORD@127.0.0.1:3306/mysql' \
      'Alternatively, create the braindaily database/user and grant privileges manually.' \
      'No database credentials were reset and no memory-store fallback was used.' >&2
    return 1
  fi

  if ! mysql_app_connection_works; then
    printf '%s\n' \
      'MySQL bootstrap completed but the application login still fails.' \
      'Check BRAINDAILY_MYSQL_URL and BRAINDAILY_MYSQL_APP_USER_HOST, then retry.' \
      'No memory-store fallback was used.' >&2
    return 1
  fi
}

ensure_mongodb_connection() {
  local safe_url
  safe_url="$(redact_url "$BRAINDAILY_MONGODB_URL")"

  if [ "$DRY_RUN" = "1" ]; then
    printf '  DRY RUN: ping MongoDB at %s\n' "$safe_url"
    return 0
  fi

  if ! conda_python -c '
import os
from pymongo import MongoClient
client = MongoClient(os.environ["BRAINDAILY_MONGODB_URL"], serverSelectionTimeoutMS=3000)
try:
    client.admin.command("ping")
finally:
    client.close()
' >/dev/null 2>&1; then
    printf 'MongoDB ping failed at %s. Check the service and BRAINDAILY_MONGODB_URL; startup aborted.\n' \
      "$safe_url" >&2
    return 1
  fi
}

run_backend_step() {
  if [ "$DRY_RUN" = "1" ]; then
    (
      cd "$BACKEND_DIR"
      print_command "$CONDA_BIN" run -n base python "$@"
    )
  else
    (
      cd "$BACKEND_DIR"
      "$CONDA_BIN" run -n base python "$@"
    )
  fi
}

wait_for_url() {
  local description="$1"
  local url="$2"
  local log_file="$3"
  local attempt=1

  if [ "$DRY_RUN" = "1" ]; then
    printf '  DRY RUN: wait for %s at %s\n' "$description" "$url"
    return 0
  fi

  while ! curl --fail --silent --show-error \
    --connect-timeout "$CURL_CONNECT_TIMEOUT" --max-time "$CURL_MAX_TIME" \
    "$url" >/dev/null 2>&1; do
    if (( attempt >= STARTUP_ATTEMPTS )); then
      printf 'Timed out waiting for %s at %s. Log: %s\n' "$description" "$url" "$log_file" >&2
      if [ -f "$log_file" ]; then
        tail -50 "$log_file" >&2 || true
      fi
      return 1
    fi
    sleep "$STARTUP_DELAY_SECONDS"
    ((attempt += 1))
  done
}

cleanup_local_on_exit() {
  local exit_code="$?"

  trap - EXIT INT TERM
  if [ "$LOCAL_CLEANUP_ARMED" = "1" ]; then
    printf 'Local startup did not complete; cleaning up services started by this checkout...\n' >&2
    set +e
    "$PROJECT_ROOT/stop_dev.sh" >&2
  fi
  exit "$exit_code"
}

arm_local_cleanup() {
  LOCAL_CLEANUP_ARMED=1
  trap cleanup_local_on_exit EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
}

disarm_local_cleanup() {
  LOCAL_CLEANUP_ARMED=0
  trap - EXIT INT TERM
}

launch_service_group() {
  local working_directory="$1"
  local log_file="$2"
  local pid_file="$3"
  local service_pid temporary_pid_file
  shift 3

  temporary_pid_file="$pid_file.tmp.$$"
  rm -f "$pid_file" "$temporary_pid_file"
  (
    cd "$working_directory"
    # Bash monitor mode assigns a distinct process group to each background
    # job even in a non-interactive script. All wrapper/reloader descendants
    # inherit it, so stop_dev.sh can terminate the complete owned tree.
    set -m
    nohup "$@" >"$log_file" 2>&1 &
    service_pid="$!"
    umask 077
    if ! printf 'pgid:%s\n' "$service_pid" > "$temporary_pid_file" \
      || ! mv "$temporary_pid_file" "$pid_file"; then
      kill -TERM -- "-$service_pid" 2>/dev/null || true
      rm -f "$temporary_pid_file"
      return 1
    fi
  )
}

group_id_from_pid_file() {
  local record

  record="$(cat "$1")"
  printf '%s\n' "${record#pgid:}"
}

start_local_servers() {
  local frontend_pid='dry-run'
  local backend_pid='dry-run'
  local status=0
  local frontend_log="$LOG_DIR/frontend.log"
  local backend_log="$LOG_DIR/backend.log"

  printf 'Starting Vite on port %s...\n' "$VITE_PORT"
  if [ "$DRY_RUN" = "1" ]; then
    (
      cd "$FRONTEND_DIR"
      print_command "$NPM_BIN" run dev -- --host 127.0.0.1 --port "$VITE_PORT"
    )
  else
    mkdir -p "$LOG_DIR" "$PID_DIR"
    launch_service_group \
      "$FRONTEND_DIR" "$frontend_log" "$PID_DIR/frontend.pid" \
      "$NPM_BIN" run dev -- --host 127.0.0.1 --port "$VITE_PORT"
    frontend_pid="$(group_id_from_pid_file "$PID_DIR/frontend.pid")"
    arm_local_cleanup
  fi

  printf 'Starting Uvicorn on port %s with the Anaconda base environment...\n' "$BACKEND_PORT"
  if [ "$DRY_RUN" = "1" ]; then
    (
      cd "$BACKEND_DIR"
      print_command "$CONDA_BIN" run -n base python -m uvicorn app.main:create_app --factory \
        --host 127.0.0.1 --port "$BACKEND_PORT" --reload
    )
  else
    PYTHONPATH=. launch_service_group \
      "$BACKEND_DIR" "$backend_log" "$PID_DIR/backend.pid" \
      "$CONDA_BIN" run -n base python -m uvicorn app.main:create_app --factory \
      --host 127.0.0.1 --port "$BACKEND_PORT" --reload
    backend_pid="$(group_id_from_pid_file "$PID_DIR/backend.pid")"
  fi

  if ! wait_for_url 'frontend' "http://127.0.0.1:$VITE_PORT/" "$frontend_log"; then
    status=1
  fi
  if ! wait_for_url 'backend API' "http://127.0.0.1:$BACKEND_PORT/api/v1/health" "$backend_log"; then
    status=1
  fi
  if (( status != 0 )); then
    return "$status"
  fi

  if [ "$DRY_RUN" != "1" ]; then
    disarm_local_cleanup
  fi

  printf '%s\n' \
    'BrainDaily local persistent development services are running.' \
    "Frontend: http://127.0.0.1:$VITE_PORT" \
    "Backend:  http://127.0.0.1:$BACKEND_PORT/api/v1/health" \
    "OpenAPI:  http://127.0.0.1:$BACKEND_PORT/docs" \
    "PIDs: frontend=$frontend_pid backend=$backend_pid" \
    "Logs: $frontend_log $backend_log"
}

load_env_file

export BRAINDAILY_ENVIRONMENT="${BRAINDAILY_ENVIRONMENT:-development}"
export BRAINDAILY_STORE_BACKEND="${BRAINDAILY_STORE_BACKEND:-persistent}"
export BRAINDAILY_MYSQL_URL="${BRAINDAILY_MYSQL_URL:-mysql+pymysql://braindaily:braindaily@127.0.0.1:3306/braindaily}"
export BRAINDAILY_MONGODB_URL="${BRAINDAILY_MONGODB_URL:-mongodb://127.0.0.1:27017}"
export BRAINDAILY_MONGODB_DATABASE="${BRAINDAILY_MONGODB_DATABASE:-braindaily}"
export BRAINDAILY_MYSQL_APP_USER_HOST="${BRAINDAILY_MYSQL_APP_USER_HOST:-127.0.0.1}"

if [ "$BRAINDAILY_STORE_BACKEND" != 'persistent' ]; then
  printf 'Local startup requires BRAINDAILY_STORE_BACKEND=persistent; got %s. Refusing memory fallback.\n' \
    "$BRAINDAILY_STORE_BACKEND" >&2
  exit 1
fi

printf '%s\n' \
  'Local persistent development mode' \
  "  BRAINDAILY_ENVIRONMENT=$BRAINDAILY_ENVIRONMENT" \
  "  BRAINDAILY_STORE_BACKEND=$BRAINDAILY_STORE_BACKEND" \
  "  BRAINDAILY_MYSQL_URL=$(redact_url "$BRAINDAILY_MYSQL_URL")" \
  "  BRAINDAILY_MONGODB_URL=$(redact_url "$BRAINDAILY_MONGODB_URL")" \
  "  BRAINDAILY_MONGODB_DATABASE=$BRAINDAILY_MONGODB_DATABASE" \
  "  BRAINDAILY_MYSQL_APP_USER_HOST=$BRAINDAILY_MYSQL_APP_USER_HOST"

require_executable 'Anaconda conda' "$CONDA_BIN"
require_executable 'npm' "$NPM_BIN"

if ! backend_dependencies_are_healthy; then
  printf 'Backend dependencies are missing, version-drifted, or inconsistent; installing pinned requirements into the Anaconda base environment...\n'
  run_command "$CONDA_BIN" run -n base python -m pip install -r "$BACKEND_DIR/requirements.txt"
  if [ "$DRY_RUN" != "1" ] && ! backend_dependencies_are_healthy; then
    printf 'Backend dependency verification still fails after installation.\n' >&2
    exit 1
  fi
fi

if ! frontend_dependencies_are_healthy; then
  printf 'Frontend dependencies or the npm dependency tree are incomplete; running npm ci...\n'
  (
    cd "$FRONTEND_DIR"
    run_command "$NPM_BIN" ci
  )
fi

ensure_local_service_port 'MySQL' "$BRAINDAILY_MYSQL_URL" 3306 mysql
ensure_local_service_port 'MongoDB' "$BRAINDAILY_MONGODB_URL" 27017 mongodb-community
ensure_mysql_database
ensure_mongodb_connection

"$PROJECT_ROOT/stop_dev.sh"

printf 'Applying database migrations and seed/index initialization...\n'
run_backend_step -m alembic -c alembic.ini upgrade head
run_backend_step -m scripts.seed_mysql
run_backend_step -m scripts.init_mongo

start_local_servers
