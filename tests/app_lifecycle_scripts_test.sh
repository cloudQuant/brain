#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEST_DIR="$(mktemp -d)"
FIXTURE_ROOT="$TEST_DIR/project"
BIN_DIR="$TEST_DIR/bin"
CALL_LOG="$TEST_DIR/calls.log"
OUTPUT_FILE="$TEST_DIR/output.log"
CONDA_BIN="$BIN_DIR/conda"
NPM_BIN="$BIN_DIR/npm"
SELECTED_TEST="${1:-}"
FOREIGN_PIDS=()
PROCESS_GROUPS=()

cleanup() {
  local pid pgid
  for pid in "${FOREIGN_PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  for pgid in "${PROCESS_GROUPS[@]}"; do
    kill -TERM -- "-$pgid" 2>/dev/null || true
    kill -KILL -- "-$pgid" 2>/dev/null || true
  done
  rm -rf "$TEST_DIR"
}

trap cleanup EXIT

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  if [ -s "$OUTPUT_FILE" ]; then
    printf '%s\n' '--- script output ---' >&2
    cat "$OUTPUT_FILE" >&2
  fi
  if [ -s "$CALL_LOG" ]; then
    printf '%s\n' '--- recorded calls ---' >&2
    cat "$CALL_LOG" >&2
  fi
  exit 1
}

assert_contains() {
  local file="$1"
  local expected="$2"
  rg -Fq -- "$expected" "$file" || fail "expected '$expected' in $file"
}

assert_not_contains() {
  local file="$1"
  local unexpected="$2"
  if rg -Fq -- "$unexpected" "$file"; then
    fail "did not expect '$unexpected' in $file"
  fi
}

assert_order() {
  local file="$1"
  local first="$2"
  local second="$3"
  local first_line second_line

  first_line="$(rg -n -F -- "$first" "$file" | head -1 | cut -d: -f1 || true)"
  second_line="$(rg -n -F -- "$second" "$file" | head -1 | cut -d: -f1 || true)"
  [ -n "$first_line" ] || fail "missing ordered value '$first'"
  [ -n "$second_line" ] || fail "missing ordered value '$second'"
  (( first_line < second_line )) || fail "expected '$first' before '$second'"
}

assert_occurrences() {
  local file="$1"
  local expected="$2"
  local expected_count="$3"
  local actual_count

  actual_count="$(rg -F -c -- "$expected" "$file" || true)"
  [ "$actual_count" = "$expected_count" ] \
    || fail "expected '$expected' $expected_count times in $file, got $actual_count"
}

pid_from_file() {
  local record

  record="$(cat "$1")"
  printf '%s\n' "${record#pgid:}"
}

find_free_port() {
  local port="${1:-43000}"
  local lsof_bin

  lsof_bin="$(command -v lsof || true)"
  [ -n "$lsof_bin" ] || fail 'lsof is required to allocate a test port'
  while "$lsof_bin" -tiTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; do
    ((port += 1))
  done
  printf '%s\n' "$port"
}

create_vite_stub() {
  mkdir -p "$FIXTURE_ROOT/frontend/node_modules/.bin"
  printf '%s\n' '#!/usr/bin/env bash' 'exit 0' > "$FIXTURE_ROOT/frontend/node_modules/.bin/vite"
  chmod +x "$FIXTURE_ROOT/frontend/node_modules/.bin/vite"
}

reset_fixture() {
  rm -rf "$FIXTURE_ROOT" "$TEST_DIR/logs" "$TEST_DIR/pids"
  mkdir -p "$FIXTURE_ROOT/backend" "$FIXTURE_ROOT/frontend" "$FIXTURE_ROOT/tests"
  cp "$PROJECT_ROOT/start_app.sh" "$PROJECT_ROOT/restart_dev.sh" \
    "$PROJECT_ROOT/stop_dev.sh" "$PROJECT_ROOT/restart_app.sh" \
    "$PROJECT_ROOT/stop_app.sh" "$FIXTURE_ROOT/"
  cp "$PROJECT_ROOT/docker-compose.yml" "$FIXTURE_ROOT/"
  cp "$PROJECT_ROOT/backend/requirements.txt" "$FIXTURE_ROOT/backend/requirements.txt"
  printf '{"dependencies":{"vue":"3.5.0"}}\n' > "$FIXTURE_ROOT/frontend/package.json"
  printf '{}\n' > "$FIXTURE_ROOT/frontend/package-lock.json"
  chmod +x "$FIXTURE_ROOT"/*.sh
  : > "$CALL_LOG"
  : > "$OUTPUT_FILE"
  rm -f "$TEST_DIR/dependencies-installed" "$TEST_DIR/npm-installed" \
    "$TEST_DIR/mysql-app-failed"
}

write_fakes() {
  mkdir -p "$BIN_DIR"

  cat > "$BIN_DIR/docker" <<'EOF'
#!/usr/bin/env bash
printf 'docker' >> "$CALL_LOG"
printf ' <%s>' "$@" >> "$CALL_LOG"
printf '\n' >> "$CALL_LOG"
if [[ " $* " == *" compose up "* ]] && [ "${FAKE_DOCKER_UP_STATUS:-0}" != "0" ]; then
  exit "$FAKE_DOCKER_UP_STATUS"
fi
if [[ " $* " == *" compose ps "* ]]; then
  printf '%s\n' "${FAKE_DOCKER_RUNNING_SERVICES:-}"
fi
exit 0
EOF

  cat > "$CONDA_BIN" <<'EOF'
#!/usr/bin/env bash
printf 'conda' >> "$CALL_LOG"
printf ' <%s>' "$@" >> "$CALL_LOG"
printf '\n' >> "$CALL_LOG"

args=" $* "
if [ "${FAKE_LONG_LIVED_SERVICES:-0}" = "1" ] \
  && [[ "$args" == *" python -m uvicorn "* ]]; then
  exec sleep 120
fi
if [ "${FAKE_MYSQL_APP_FAIL_ONCE:-0}" = "1" ] \
  && [[ "$args" == *"create_engine"* ]] \
  && [ ! -e "$FAKE_MYSQL_APP_FAIL_MARKER" ]; then
  : > "$FAKE_MYSQL_APP_FAIL_MARKER"
  exit 1
fi
if [ "${FAKE_MYSQL_CONNECTION_FAIL:-0}" = "1" ] \
  && { [[ "$args" == *"create_engine"* ]] \
    || [[ "$args" == *"import pymysql"* && "$args" != *"importlib.metadata"* ]]; }; then
  exit 1
fi

if [[ "$args" == *"importlib.metadata"* || "$args" == *"import fastapi"* ]]; then
  if [ "${FAKE_BACKEND_DEPS_FAIL_ONCE:-0}" = "1" ] \
    && [ ! -e "$FAKE_DEPENDENCY_MARKER" ]; then
    exit 1
  fi
elif [[ "$args" == *" python -m pip check "* ]]; then
  if [ "${FAKE_PIP_CHECK_FAIL_ONCE:-0}" = "1" ] \
    && [ ! -e "$FAKE_DEPENDENCY_MARKER" ]; then
    exit 1
  fi
elif [[ "$args" == *" python -m pip install "* ]]; then
  : > "$FAKE_DEPENDENCY_MARKER"
fi
exit 0
EOF

  cat > "$NPM_BIN" <<'EOF'
#!/usr/bin/env bash
printf 'npm' >> "$CALL_LOG"
printf ' <%s>' "$@" >> "$CALL_LOG"
printf '\n' >> "$CALL_LOG"
if [ "${FAKE_LONG_LIVED_SERVICES:-0}" = "1" ] \
  && [[ " $* " == *" run dev "* ]]; then
  exec sleep 120
fi
if [[ " $* " == *" ls --depth=0 "* ]] \
  && [ "${FAKE_NPM_LS_FAIL_ONCE:-0}" = "1" ] \
  && [ ! -e "$FAKE_NPM_MARKER" ]; then
  exit 1
fi
if [[ " $* " == *" ci "* ]]; then
  : > "$FAKE_NPM_MARKER"
fi
exit 0
EOF

  cat > "$BIN_DIR/curl" <<'EOF'
#!/usr/bin/env bash
printf 'curl' >> "$CALL_LOG"
printf ' <%s>' "$@" >> "$CALL_LOG"
printf '\n' >> "$CALL_LOG"
exit "${FAKE_CURL_STATUS:-0}"
EOF

  cat > "$BIN_DIR/lsof" <<'EOF'
#!/usr/bin/env bash
if [ -n "${REAL_LSOF_BIN:-}" ]; then
  exec "$REAL_LSOF_BIN" "$@"
fi
if [[ "$*" == *"TCP:"* && "$*" == *"-sTCP:LISTEN"* ]] \
  && [ -n "${FAKE_LISTENER_PIDS:-}" ]; then
  printf '%s\n' $FAKE_LISTENER_PIDS
  exit 0
fi
if [[ " $* " == *" -d cwd "* ]]; then
  pid=''
  previous=''
  for argument in "$@"; do
    if [ "$previous" = '-p' ]; then
      pid="$argument"
      break
    fi
    previous="$argument"
  done
  frontend_record=''
  backend_record=''
  [ ! -f "$BRAINDAILY_PID_DIR/frontend.pid" ] \
    || frontend_record="$(cat "$BRAINDAILY_PID_DIR/frontend.pid")"
  [ ! -f "$BRAINDAILY_PID_DIR/backend.pid" ] \
    || backend_record="$(cat "$BRAINDAILY_PID_DIR/backend.pid")"
  frontend_record="${frontend_record#pgid:}"
  backend_record="${backend_record#pgid:}"
  if [ -n "$frontend_record" ] && [ "$frontend_record" = "$pid" ]; then
    printf 'p%s\nn%s\n' "$pid" "$FIXTURE_ROOT_FOR_FAKE/frontend"
  elif [ -n "$backend_record" ] && [ "$backend_record" = "$pid" ]; then
    printf 'p%s\nn%s\n' "$pid" "$FIXTURE_ROOT_FOR_FAKE/backend"
  fi
fi
exit 0
EOF

  cat > "$BIN_DIR/brew" <<'EOF'
#!/usr/bin/env bash
printf 'brew' >> "$CALL_LOG"
printf ' <%s>' "$@" >> "$CALL_LOG"
printf '\n' >> "$CALL_LOG"
if [[ " $* " == *" list --formula "* ]]; then
  printf '%s\n' 'mysql@9.4' 'mongodb-community@8.2'
fi
exit 0
EOF

  chmod +x "$BIN_DIR"/*
}

run_fixture() {
  local expected_status="$1"
  shift
  local actual_status=0

  : > "$CALL_LOG"
  : > "$OUTPUT_FILE"
  env \
    PATH="$BIN_DIR:/usr/bin:/bin:/usr/sbin:/sbin" \
    CALL_LOG="$CALL_LOG" \
    FIXTURE_ROOT_FOR_FAKE="$FIXTURE_ROOT" \
    FAKE_DEPENDENCY_MARKER="$TEST_DIR/dependencies-installed" \
    FAKE_NPM_MARKER="$TEST_DIR/npm-installed" \
    FAKE_MYSQL_APP_FAIL_MARKER="$TEST_DIR/mysql-app-failed" \
    BRAINDAILY_CONDA_BIN="$CONDA_BIN" \
    BRAINDAILY_NPM_BIN="$NPM_BIN" \
    BRAINDAILY_STARTUP_ATTEMPTS=1 \
    BRAINDAILY_STARTUP_DELAY_SECONDS=0 \
    BRAINDAILY_DB_STARTUP_ATTEMPTS=1 \
    BRAINDAILY_DB_STARTUP_DELAY_SECONDS=0 \
    BRAINDAILY_LOG_DIR="$TEST_DIR/logs" \
    BRAINDAILY_PID_DIR="$TEST_DIR/pids" \
    "$@" >"$OUTPUT_FILE" 2>&1 || actual_status=$?

  if [ "$actual_status" -ne "$expected_status" ]; then
    fail "expected status $expected_status, got $actual_status from: $*"
  fi
}

test_start_mode_dispatch_and_dry_run() {
  local mode

  for mode in default dev local; do
    reset_fixture
    create_vite_stub
    if [ "$mode" = default ]; then
      run_fixture 0 BRAINDAILY_DRY_RUN=1 "$FIXTURE_ROOT/start_app.sh"
    else
      run_fixture 0 BRAINDAILY_DRY_RUN=1 "$FIXTURE_ROOT/start_app.sh" "$mode"
    fi
    assert_contains "$OUTPUT_FILE" 'Local persistent development mode'
    assert_not_contains "$CALL_LOG" 'docker <compose> <up>'
    [ ! -e "$TEST_DIR/logs" ] || fail 'dry-run created the log directory'
    [ ! -e "$TEST_DIR/pids" ] || fail 'dry-run created the PID directory'
  done

  reset_fixture
  run_fixture 0 "$FIXTURE_ROOT/start_app.sh" docker
  assert_order "$CALL_LOG" 'docker <compose> <config> <--quiet>' 'docker <compose> <up> <--detach> <--build>'
  assert_contains "$CALL_LOG" 'docker <compose> <up> <--detach> <--build>'
  assert_not_contains "$CALL_LOG" 'docker <compose> <down>'
  assert_contains "$CALL_LOG" 'curl <--fail> <--silent> <--show-error> <--connect-timeout>'
  assert_contains "$CALL_LOG" '<--max-time>'

  reset_fixture
  run_fixture 2 "$FIXTURE_ROOT/start_app.sh" mystery
  assert_contains "$OUTPUT_FILE" 'Usage:'
}

test_dry_run_tolerates_occupied_application_ports() {
  reset_fixture
  create_vite_stub

  run_fixture 0 \
    BRAINDAILY_DRY_RUN=1 \
    FAKE_LISTENER_PIDS='41001 41002' \
    "$FIXTURE_ROOT/start_app.sh" dev

  assert_contains "$OUTPUT_FILE" 'DRY RUN: Vite port 5173 is occupied; no listener will be stopped.'
  assert_contains "$OUTPUT_FILE" 'DRY RUN: Uvicorn port 8000 is occupied; no listener will be stopped.'
  assert_contains "$OUTPUT_FILE" 'Local persistent development mode'
  [ ! -e "$TEST_DIR/logs" ] || fail 'occupied-port dry-run created the log directory'
  [ ! -e "$TEST_DIR/pids" ] || fail 'occupied-port dry-run created the PID directory'
}

test_stop_and_restart_modes() {
  reset_fixture
  run_fixture 0 BRAINDAILY_DRY_RUN=1 "$FIXTURE_ROOT/stop_app.sh"
  assert_contains "$OUTPUT_FILE" 'Stopping BrainDaily local development services'
  assert_not_contains "$CALL_LOG" 'docker <compose> <down>'

  reset_fixture
  run_fixture 0 "$FIXTURE_ROOT/stop_app.sh" docker
  assert_contains "$CALL_LOG" 'docker <compose> <down> <--remove-orphans>'
  assert_not_contains "$CALL_LOG" '<-v>'
  assert_not_contains "$CALL_LOG" '<--volumes>'

  reset_fixture
  create_vite_stub
  run_fixture 0 BRAINDAILY_DRY_RUN=1 "$FIXTURE_ROOT/restart_app.sh" dev
  assert_contains "$OUTPUT_FILE" 'Local persistent development mode'
  assert_not_contains "$CALL_LOG" 'docker <compose>'

  reset_fixture
  run_fixture 0 "$FIXTURE_ROOT/restart_app.sh" docker
  assert_order "$CALL_LOG" 'docker <compose> <down> <--remove-orphans>' 'docker <compose> <up> <--detach> <--build>'

  reset_fixture
  run_fixture 0 "$FIXTURE_ROOT/stop_app.sh" local
  assert_contains "$OUTPUT_FILE" 'Stopping BrainDaily local development services'
}

test_default_stop_detects_and_stops_running_compose_stack() {
  reset_fixture

  run_fixture 0 \
    FAKE_DOCKER_RUNNING_SERVICES='brain-backend-1' \
    "$FIXTURE_ROOT/stop_app.sh"

  assert_contains "$OUTPUT_FILE" 'Detected running BrainDaily Docker services; stopping them before local cleanup.'
  assert_order \
    "$CALL_LOG" \
    'docker <compose> <ps> <--status> <running> <--quiet>' \
    'docker <compose> <down> <--remove-orphans>'
  assert_contains "$CALL_LOG" 'docker <compose> <down> <--remove-orphans>'
  assert_not_contains "$CALL_LOG" '<-v>'
  assert_not_contains "$CALL_LOG" '<--volumes>'
}

test_local_persistent_boot_and_dependencies() {
  reset_fixture
  run_fixture 0 FAKE_BACKEND_DEPS_FAIL_ONCE=1 "$FIXTURE_ROOT/start_app.sh" dev

  assert_contains "$OUTPUT_FILE" 'BRAINDAILY_STORE_BACKEND=persistent'
  assert_contains "$OUTPUT_FILE" 'mysql+pymysql://braindaily:***@127.0.0.1:3306/braindaily'
  assert_contains "$OUTPUT_FILE" 'BRAINDAILY_MYSQL_APP_USER_HOST=127.0.0.1'
  assert_contains "$CALL_LOG" 'importlib.metadata'
  assert_contains "$CALL_LOG" 'distribution(parent.name)'
  assert_contains "$CALL_LOG" '<python> <-m> <pip> <install> <-r>'
  assert_contains "$CALL_LOG" 'npm <ci>'
  assert_contains "$CALL_LOG" '<python> <-m> <alembic> <-c> <alembic.ini> <upgrade> <head>'
  assert_contains "$CALL_LOG" '<python> <-m> <scripts.seed_mysql>'
  assert_contains "$CALL_LOG" '<python> <-m> <scripts.init_mongo>'
  assert_contains "$CALL_LOG" '<python> <-m> <uvicorn> <app.main:create_app> <--factory>'
  assert_contains "$CALL_LOG" 'curl <--fail> <--silent> <--show-error> <--connect-timeout>'
  assert_order "$CALL_LOG" '<python> <-m> <alembic>' '<python> <-m> <scripts.seed_mysql>'
  assert_order "$CALL_LOG" '<python> <-m> <scripts.seed_mysql>' '<python> <-m> <scripts.init_mongo>'
  assert_order "$CALL_LOG" '<python> <-m> <scripts.init_mongo>' '<python> <-m> <uvicorn>'
  assert_not_contains "$CALL_LOG" 'mysql+pymysql://braindaily:braindaily@127.0.0.1'
  assert_not_contains "$CALL_LOG" 'mongodb://127.0.0.1:27017'
  assert_occurrences "$OUTPUT_FILE" 'Stopping BrainDaily local development services...' 1

  reset_fixture
  cat > "$FIXTURE_ROOT/.env" <<'EOF'
BRAINDAILY_STORE_BACKEND=memory
EOF
  run_fixture 1 BRAINDAILY_DRY_RUN=1 "$FIXTURE_ROOT/start_app.sh" dev
  assert_contains "$OUTPUT_FILE" 'Refusing memory fallback'
}

test_dependency_tree_checks_avoid_unconditional_installs() {
  reset_fixture
  create_vite_stub
  run_fixture 0 BRAINDAILY_DRY_RUN=1 "$FIXTURE_ROOT/start_app.sh" dev
  assert_contains "$CALL_LOG" 'importlib.metadata'
  assert_contains "$CALL_LOG" 'distribution(parent.name)'
  assert_contains "$CALL_LOG" 'npm <ls> <--depth=0>'
  assert_not_contains "$CALL_LOG" '<pip> <install>'
  assert_not_contains "$CALL_LOG" 'npm <ci>'

  reset_fixture
  create_vite_stub
  run_fixture 0 FAKE_NPM_LS_FAIL_ONCE=1 "$FIXTURE_ROOT/start_app.sh" dev
  assert_order "$CALL_LOG" 'npm <ls> <--depth=0>' 'npm <ci>'

}

test_dependency_tree_validates_repeated_extra_edge_specifiers() {
  local fake_site="$TEST_DIR/fake-site"
  local real_conda="$BIN_DIR/real-conda"

  reset_fixture
  create_vite_stub
  mkdir -p \
    "$fake_site/braindaily_root_conflict-1.0.dist-info" \
    "$fake_site/braindaily_root_compatible-1.0.dist-info" \
    "$fake_site/braindaily_shared_edge-1.0.dist-info"

  cat > "$fake_site/braindaily_root_conflict-1.0.dist-info/METADATA" <<'EOF'
Metadata-Version: 2.1
Name: braindaily-root-conflict
Version: 1.0
Requires-Dist: braindaily-shared-edge[feature]<1
EOF
  cat > "$fake_site/braindaily_root_compatible-1.0.dist-info/METADATA" <<'EOF'
Metadata-Version: 2.1
Name: braindaily-root-compatible
Version: 1.0
Requires-Dist: braindaily-shared-edge[feature]>=1
EOF
  cat > "$fake_site/braindaily_shared_edge-1.0.dist-info/METADATA" <<'EOF'
Metadata-Version: 2.1
Name: braindaily-shared-edge
Version: 1.0
Provides-Extra: feature
EOF
  cat > "$FIXTURE_ROOT/backend/requirements.txt" <<'EOF'
braindaily-root-conflict==1.0
braindaily-root-compatible==1.0
EOF
  cat > "$real_conda" <<'EOF'
#!/usr/bin/env bash
exec /Users/yunjinqi/opt/anaconda3/bin/conda "$@"
EOF
  chmod +x "$real_conda"

  run_fixture 0 \
    BRAINDAILY_DRY_RUN=1 \
    BRAINDAILY_CONDA_BIN="$real_conda" \
    PYTHONPATH="$fake_site" \
    "$FIXTURE_ROOT/start_app.sh" dev

  assert_contains "$OUTPUT_FILE" 'Backend dependencies are missing, version-drifted, or inconsistent'
  assert_contains "$OUTPUT_FILE" 'python -m pip install -r'
}

test_database_urls_are_environment_only_and_redacted() {
  reset_fixture
  cat > "$FIXTURE_ROOT/.env" <<'EOF'
BRAINDAILY_STORE_BACKEND=persistent
BRAINDAILY_MYSQL_URL=mysql+pymysql://app_user:super-secret@127.0.0.1:3306/braindaily
BRAINDAILY_MONGODB_URL=mongodb://mongo_user:another-secret@127.0.0.1:27017/braindaily
BRAINDAILY_MYSQL_ADMIN_URL=mysql+pymysql://root:admin-secret@127.0.0.1:3306/mysql
EOF

  run_fixture 0 FAKE_MYSQL_APP_FAIL_ONCE=1 "$FIXTURE_ROOT/start_app.sh" dev
  assert_not_contains "$OUTPUT_FILE" 'super-secret'
  assert_not_contains "$OUTPUT_FILE" 'another-secret'
  assert_not_contains "$OUTPUT_FILE" 'admin-secret'
  assert_not_contains "$CALL_LOG" 'super-secret'
  assert_not_contains "$CALL_LOG" 'another-secret'
  assert_not_contains "$CALL_LOG" 'admin-secret'
  assert_not_contains "$CALL_LOG" 'mysql+pymysql://app_user'
  assert_not_contains "$CALL_LOG" 'mongodb://mongo_user'
  assert_contains "$OUTPUT_FILE" 'app_user:***@127.0.0.1:3306'
  assert_contains "$OUTPUT_FILE" 'mongo_user:***@127.0.0.1:27017'
  assert_contains "$OUTPUT_FILE" 'attempting safe bootstrap with BRAINDAILY_MYSQL_ADMIN_URL'
}

test_mysql_admin_failure_is_actionable() {
  reset_fixture
  run_fixture 1 FAKE_MYSQL_CONNECTION_FAIL=1 "$FIXTURE_ROOT/start_app.sh" dev
  assert_contains "$OUTPUT_FILE" 'BRAINDAILY_MYSQL_ADMIN_URL'
  assert_contains "$OUTPUT_FILE" 'No database credentials were reset'
  assert_not_contains "$CALL_LOG" '<python> <-m> <alembic>'
}

test_mysql_bootstrap_uses_limited_database_privileges() {
  reset_fixture

  run_fixture 0 FAKE_MYSQL_APP_FAIL_ONCE=1 "$FIXTURE_ROOT/start_app.sh" dev

  assert_contains "$CALL_LOG" 'GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES '
  assert_not_contains "$CALL_LOG" 'GRANT ALL PRIVILEGES'
}

test_health_failures_cleanup_started_services() {
  local real_lsof vite_port backend_port

  real_lsof="$(command -v lsof || true)"
  [ -n "$real_lsof" ] || fail 'lsof is required for startup-failure cleanup test'

  reset_fixture
  run_fixture 1 FAKE_CURL_STATUS=1 "$FIXTURE_ROOT/start_app.sh" docker
  assert_order "$CALL_LOG" 'docker <compose> <up> <--detach> <--build>' 'docker <compose> <down> <--remove-orphans>'
  assert_not_contains "$CALL_LOG" '<-v>'
  assert_contains "$CALL_LOG" 'curl <--fail> <--silent> <--show-error> <--connect-timeout>'

  reset_fixture
  vite_port="$(find_free_port $((45000 + ($$ % 500))))"
  backend_port="$(find_free_port $((vite_port + 1)))"
  run_fixture 1 \
    FAKE_CURL_STATUS=1 \
    FAKE_LONG_LIVED_SERVICES=1 \
    REAL_LSOF_BIN="$real_lsof" \
    BRAINDAILY_VITE_PORT="$vite_port" \
    BRAINDAILY_BACKEND_PORT="$backend_port" \
    "$FIXTURE_ROOT/start_app.sh" dev
  assert_occurrences "$OUTPUT_FILE" 'Stopping BrainDaily local development services...' 2
  assert_contains "$CALL_LOG" 'curl <--fail> <--silent> <--show-error> <--connect-timeout>'
  [ ! -e "$TEST_DIR/pids/frontend.pid" ] || fail 'failure trap left the frontend PID file behind'
  [ ! -e "$TEST_DIR/pids/backend.pid" ] || fail 'failure trap left the backend PID file behind'
}

test_restart_launches_services_in_independent_process_groups() {
  local description pid actual_pgid real_lsof vite_port backend_port

  real_lsof="$(command -v lsof || true)"
  [ -n "$real_lsof" ] || fail 'lsof is required for process-group launch test'
  reset_fixture
  vite_port="$(find_free_port $((45500 + ($$ % 500))))"
  backend_port="$(find_free_port $((vite_port + 1)))"

  run_fixture 0 \
    FAKE_LONG_LIVED_SERVICES=1 \
    REAL_LSOF_BIN="$real_lsof" \
    BRAINDAILY_VITE_PORT="$vite_port" \
    BRAINDAILY_BACKEND_PORT="$backend_port" \
    "$FIXTURE_ROOT/start_app.sh" dev

  for description in frontend backend; do
    pid="$(pid_from_file "$TEST_DIR/pids/$description.pid")"
    FOREIGN_PIDS+=("$pid")
    actual_pgid="$(ps -o pgid= -p "$pid" | tr -d '[:space:]')"
    [ "$actual_pgid" = "$pid" ] \
      || fail "$description service PID $pid is in shared process group $actual_pgid"
  done

  run_fixture 0 \
    FAKE_LONG_LIVED_SERVICES=1 \
    REAL_LSOF_BIN="$real_lsof" \
    BRAINDAILY_VITE_PORT="$vite_port" \
    BRAINDAILY_BACKEND_PORT="$backend_port" \
    "$FIXTURE_ROOT/stop_dev.sh"
  [ ! -e "$TEST_DIR/pids/frontend.pid" ] || fail 'owned frontend group PID file was not removed'
  [ ! -e "$TEST_DIR/pids/backend.pid" ] || fail 'owned backend group PID file was not removed'
}

test_stop_dev_terminates_orphaned_owned_process_group() {
  local backend_port frontend_port launcher_pid group_pid child_pid
  local actual_status=0 attempt=1 state lsof_bin

  lsof_bin="$(command -v lsof || true)"
  [ -n "$lsof_bin" ] || fail 'lsof is required for owned process-tree test'
  reset_fixture
  backend_port="$(find_free_port $((44000 + ($$ % 1000))))"
  frontend_port="$(find_free_port $((backend_port + 1)))"
  mkdir -p "$TEST_DIR/pids"

  (
    cd "$FIXTURE_ROOT/backend"
    BRAINDAILY_GROUP_PID_FILE="$TEST_DIR/pids/backend.pid" \
      BRAINDAILY_CHILD_PID_FILE="$TEST_DIR/owned-child.pid" \
      BRAINDAILY_TEST_PORT="$backend_port" \
      /Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -c '
import os
import signal
import socket
import time
from pathlib import Path

os.setsid()
group_pid = os.getpid()
Path(os.environ["BRAINDAILY_GROUP_PID_FILE"]).write_text(f"pgid:{group_pid}\n")
child_pid = os.fork()
if child_pid:
    Path(os.environ["BRAINDAILY_CHILD_PID_FILE"]).write_text(f"{child_pid}\n")
    os._exit(0)

signal.signal(signal.SIGTERM, signal.SIG_IGN)
listener = socket.socket()
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", int(os.environ["BRAINDAILY_TEST_PORT"])))
listener.listen()
while True:
    time.sleep(1)
' >"$TEST_DIR/owned-tree.log" 2>&1
  ) &
  launcher_pid=$!
  FOREIGN_PIDS+=("$launcher_pid")

  while [ ! -s "$TEST_DIR/pids/backend.pid" ] \
    || [ ! -s "$TEST_DIR/owned-child.pid" ] \
    || ! "$lsof_bin" -tiTCP:"$backend_port" -sTCP:LISTEN >/dev/null 2>&1; do
    if (( attempt >= 300 )); then
      fail 'owned process-tree fixture did not start'
    fi
    sleep 0.1
    ((attempt += 1))
  done
  group_pid="$(pid_from_file "$TEST_DIR/pids/backend.pid")"
  child_pid="$(cat "$TEST_DIR/owned-child.pid")"
  PROCESS_GROUPS+=("$group_pid")

  attempt=1
  while kill -0 "$group_pid" 2>/dev/null; do
    if (( attempt >= 100 )); then
      fail 'owned process-tree leader did not exit'
    fi
    sleep 0.1
    ((attempt += 1))
  done

  env \
    PATH="/usr/bin:/bin:/usr/sbin:/sbin" \
    BRAINDAILY_VITE_PORT="$frontend_port" \
    BRAINDAILY_BACKEND_PORT="$backend_port" \
    BRAINDAILY_PID_DIR="$TEST_DIR/pids" \
    BRAINDAILY_STOP_WAIT_ATTEMPTS=2 \
    BRAINDAILY_STOP_WAIT_DELAY_SECONDS=0.05 \
    "$FIXTURE_ROOT/stop_dev.sh" >"$OUTPUT_FILE" 2>&1 || actual_status=$?

  [ "$actual_status" -eq 0 ] \
    || fail "stop_dev failed to terminate orphaned owned process group $group_pid"
  [ ! -e "$TEST_DIR/pids/backend.pid" ] \
    || fail 'owned backend PID file was removed before its listener stopped'
  if "$lsof_bin" -tiTCP:"$backend_port" -sTCP:LISTEN >/dev/null 2>&1; then
    fail 'owned process-tree listener survived stop_dev'
  fi
  state="$(ps -o state= -p "$child_pid" 2>/dev/null | tr -d '[:space:]' || true)"
  [[ -z "$state" || "$state" == Z* ]] \
    || fail "owned process-tree child $child_pid is still active with state $state"
}

test_stop_dev_preserves_foreign_listener() {
  local port listener_pid actual_status=0 attempt=1
  local lsof_bin nc_bin

  lsof_bin="$(command -v lsof || true)"
  nc_bin="$(command -v nc || true)"
  [ -n "$lsof_bin" ] || fail 'lsof is required for foreign-listener test'
  [ -n "$nc_bin" ] || fail 'nc is required for foreign-listener test'

  port=$((43000 + ($$ % 1000)))
  while "$lsof_bin" -tiTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; do
    ((port += 1))
  done

  "$nc_bin" -l 127.0.0.1 "$port" >"$TEST_DIR/foreign-listener.log" 2>&1 &
  listener_pid=$!
  FOREIGN_PIDS+=("$listener_pid")
  while ! "$lsof_bin" -tiTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; do
    if (( attempt >= 30 )); then
      fail 'foreign listener did not start'
    fi
    sleep 0.1
    ((attempt += 1))
  done

  reset_fixture
  env \
    PATH="/usr/bin:/bin:/usr/sbin:/sbin" \
    BRAINDAILY_VITE_PORT="$port" \
    BRAINDAILY_BACKEND_PORT=65534 \
    BRAINDAILY_PID_DIR="$TEST_DIR/foreign-pids" \
    "$FIXTURE_ROOT/stop_dev.sh" >"$OUTPUT_FILE" 2>&1 || actual_status=$?
  [ "$actual_status" -ne 0 ] || fail 'stop_dev accepted a foreign listener'
  kill -0 "$listener_pid" 2>/dev/null || fail 'stop_dev killed the foreign listener'
  "$lsof_bin" -tiTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1 \
    || fail 'foreign listener no longer owns its port'
  assert_contains "$OUTPUT_FILE" 'Refusing to kill'
}

test_compose_persistent_contract_and_custom_credentials() {
  local rendered="$TEST_DIR/compose.json"
  local docker_bin

  docker_bin="$(command -v docker || true)"
  [ -n "$docker_bin" ] || fail 'docker CLI is required for Compose contract test'
  (cd "$PROJECT_ROOT" && "$docker_bin" compose config --format json) > "$rendered"

  /Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -c '
import json, pathlib, sys
config = json.loads(pathlib.Path(sys.argv[1]).read_text())
services = config["services"]
backend = services["backend"]
environment = backend["environment"]
command = backend["command"][-1]
assert services["mongodb"]["image"] == "mongo:8.0"
assert environment["BRAINDAILY_STORE_BACKEND"] == "persistent"
assert environment["MYSQL_USER"] == "braindaily"
assert environment["MYSQL_PASSWORD"] == "braindaily"
assert environment["MYSQL_DATABASE"] == "braindaily"
assert environment["BRAINDAILY_DOCKER_MYSQL_URL"] == ""
assert "BRAINDAILY_MYSQL_URL" not in environment
assert environment["BRAINDAILY_MONGODB_URL"].startswith("mongodb://mongodb:27017")
assert "URL.create" in command
assert "render_as_string(hide_password=False)" in command
assert "environment[\"BRAINDAILY_MYSQL_URL\"]" in command
assert "app.main:create_app" in command and "--factory" in command
assert command.index("alembic") < command.index("scripts.seed_mysql") < command.index("scripts.init_mongo") < command.index("uvicorn")
for service_name in ("mysql", "mongodb", "backend", "frontend"):
    assert services[service_name]["ports"][0]["host_ip"] == "127.0.0.1", service_name
volumes = config["volumes"]
assert "mysql-data" in volumes and "mongo-data" in volumes
' "$rendered" || fail 'default Compose configuration violates the persistent-storage contract'

  MYSQL_USER='user@name' MYSQL_PASSWORD='p@ss:/?#[]%' MYSQL_DATABASE=custom_db \
    "$docker_bin" compose -f "$PROJECT_ROOT/docker-compose.yml" config --format json > "$rendered"
  /Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -c '
import json, pathlib, sys
config = json.loads(pathlib.Path(sys.argv[1]).read_text())
mysql = config["services"]["mysql"]["environment"]
backend = config["services"]["backend"]["environment"]
assert mysql["MYSQL_USER"] == "user@name"
assert mysql["MYSQL_PASSWORD"] == "p@ss:/?#[]%"
assert mysql["MYSQL_DATABASE"] == "custom_db"
assert backend["MYSQL_USER"] == mysql["MYSQL_USER"]
assert backend["MYSQL_PASSWORD"] == mysql["MYSQL_PASSWORD"]
assert backend["MYSQL_DATABASE"] == mysql["MYSQL_DATABASE"]
assert backend["BRAINDAILY_DOCKER_MYSQL_URL"] == ""
' "$rendered" || fail 'special-character MySQL credentials are not synchronized safely'

  /Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -c '
import json, os, pathlib, subprocess, sys

config = json.loads(pathlib.Path(sys.argv[1]).read_text())
backend = config["services"]["backend"]
captured_urls = []

def fake_run(command, *, check, env):
    assert check is True
    captured_urls.append(env["BRAINDAILY_MYSQL_URL"])
    return subprocess.CompletedProcess(command, 0)

def fake_execvpe(file, args, env):
    assert file == "python"
    assert "uvicorn" in args
    captured_urls.append(env["BRAINDAILY_MYSQL_URL"])

subprocess.run = fake_run
os.execvpe = fake_execvpe
os.environ.clear()
os.environ.update(backend["environment"])
exec(compile(backend["command"][-1], "compose-backend-command", "exec"), {})

expected = "mysql+pymysql://user%40name:p%40ss%3A%2F%3F%23%5B%5D%25@mysql:3306/custom_db"
assert captured_urls == [expected, expected, expected, expected], captured_urls
assert "user@name:p@ss:/?#[]%" not in expected
' "$rendered" || fail 'Compose backend command did not URL-encode special credentials safely'

  MYSQL_USER=custom_user MYSQL_PASSWORD=custom_pass MYSQL_DATABASE=custom_db \
    BRAINDAILY_DOCKER_MYSQL_URL='mysql+pymysql://override:encoded%40pass@mysql:3306/override' \
    "$docker_bin" compose -f "$PROJECT_ROOT/docker-compose.yml" config --format json > "$rendered"
  /Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -c '
import json, pathlib, sys
env = json.loads(pathlib.Path(sys.argv[1]).read_text())["services"]["backend"]["environment"]
assert env["BRAINDAILY_DOCKER_MYSQL_URL"] == "mysql+pymysql://override:encoded%40pass@mysql:3306/override"
' "$rendered" || fail 'BRAINDAILY_DOCKER_MYSQL_URL did not override the derived URL'
}

test_documented_persistence_check_and_account_host() {
  assert_contains "$PROJECT_ROOT/.env.example" 'BRAINDAILY_MYSQL_APP_USER_HOST=127.0.0.1'
  assert_contains "$PROJECT_ROOT/.env.example" 'URL-encoded at container startup'
  assert_contains "$PROJECT_ROOT/README.md" 'Persistence verification'
  assert_contains "$PROJECT_ROOT/README.md" './restart_app.sh'
  assert_contains "$PROJECT_ROOT/README.md" './stop_app.sh docker'
  assert_contains "$PROJECT_ROOT/README.md" 'calendar'
  assert_contains "$PROJECT_ROOT/README.md" 'SELECT, INSERT, UPDATE, DELETE,'
  assert_contains "$PROJECT_ROOT/README.md" 'CREATE, ALTER, DROP, INDEX, and REFERENCES'
}

run_test() {
  local test_name="$1"

  if [ -n "$SELECTED_TEST" ] && [ "$SELECTED_TEST" != "$test_name" ]; then
    return 0
  fi
  "$test_name"
}

write_fakes
run_test test_start_mode_dispatch_and_dry_run
run_test test_dry_run_tolerates_occupied_application_ports
run_test test_stop_and_restart_modes
run_test test_default_stop_detects_and_stops_running_compose_stack
run_test test_local_persistent_boot_and_dependencies
run_test test_dependency_tree_checks_avoid_unconditional_installs
run_test test_dependency_tree_validates_repeated_extra_edge_specifiers
run_test test_database_urls_are_environment_only_and_redacted
run_test test_mysql_admin_failure_is_actionable
run_test test_mysql_bootstrap_uses_limited_database_privileges
run_test test_health_failures_cleanup_started_services
run_test test_restart_launches_services_in_independent_process_groups
run_test test_stop_dev_terminates_orphaned_owned_process_group
run_test test_stop_dev_preserves_foreign_listener
run_test test_compose_persistent_contract_and_custom_credentials
run_test test_documented_persistence_check_and_account_host

printf 'App lifecycle script checks passed.\n'
