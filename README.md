# BrainDaily

BrainDaily 是一个开源大脑锻炼 Web/PWA 项目，目标是把工作记忆、注意控制、处理速度和延迟回忆训练压缩成每天 10-15 分钟的低负担习惯。产品坚持谨慎表述：它支持个人脑健康习惯和趋势跟踪，不提供诊断、治疗或疾病风险判断。

## Stack

- Backend: FastAPI, SQLAlchemy, Alembic
- Frontend: Vue 3, Vite, Pinia, Vitest
- Databases: MySQL for relational business data, MongoDB for training telemetry

## Local Tests

```bash
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m pytest
cd frontend && npm test && npm run build
```

## Local Development (Default)

```bash
cp .env.example .env
./start_app.sh
```

`./start_app.sh`, `./start_app.sh dev`, and `./start_app.sh local` all start the
local development stack. Docker is never selected implicitly. Local startup
requires:

- the Anaconda installation at `/Users/yunjinqi/opt/anaconda3/bin/conda` with a
  `base` environment;
- Node.js/npm;
- local MySQL on `127.0.0.1:3306`;
- local MongoDB on `127.0.0.1:27017`.

The script loads the project-root `.env`, requires
`BRAINDAILY_STORE_BACKEND=persistent`, verifies every pinned backend requirement
and its project dependency closure, verifies Vite plus `npm ls --depth=0`,
installs only when a check fails, and checks both databases. Unrelated package
conflicts elsewhere in the shared Anaconda environment do not block startup. If
a Homebrew MySQL or MongoDB formula
is installed but its port is down, the script starts that service without
running a Homebrew update. It never resets MySQL root credentials and never
falls back to the in-memory store.

On first use, create the `braindaily` MySQL database and application account.
If the application login fails, startup first uses an explicitly configured
administrator URL:

```dotenv
BRAINDAILY_MYSQL_ADMIN_URL=mysql+pymysql://root:YOUR_PASSWORD@127.0.0.1:3306/mysql
```

Without that variable it only tries the local `root` account with no password.
The bootstrap is limited to `CREATE DATABASE IF NOT EXISTS`, `CREATE USER IF
NOT EXISTS`, and database-level `GRANT` for SELECT, INSERT, UPDATE, DELETE,
CREATE, ALTER, DROP, INDEX, and REFERENCES. It does not grant `ALL PRIVILEGES`.
If neither administrator login works, the script exits with instructions so
you can create the database/account manually; it does not modify or reset root.
`BRAINDAILY_MYSQL_APP_USER_HOST` defaults to `127.0.0.1` so it also works when
MySQL uses `skip_name_resolve`; change it only if the existing MySQL account
uses a different host part.

After database checks pass, startup runs Alembic migrations, seeds MySQL,
creates MongoDB indexes, then launches Vite and the Uvicorn application factory
`app.main:create_app --factory`. Host-side Python is always invoked as
`/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python`. Each local service
runs in its own checkout-owned process group, so stop, restart, and failed-start
cleanup terminate wrapper and reload descendants together.

`stop_app.sh` without a mode stops any running Docker services belonging to this
checkout, then stops locally managed development processes. Use an explicit mode
when only one runtime should be stopped:

```bash
./stop_app.sh             # stop this checkout's active Docker/local services
./stop_app.sh dev         # local process groups only
./stop_app.sh docker      # Docker Compose services only
./restart_app.sh          # same as: ./restart_app.sh dev
```

For command-flow inspection, use `BRAINDAILY_DRY_RUN=1 ./start_app.sh dev`.
Dry-run still performs read-only dependency checks, but it does not start or
stop services, mutate databases, or create PID/log directories. Normal startup
never skips database validation. Existing listeners on ports 5173 or 8000 are
reported during dry-run but do not make it fail and are never terminated.

## Docker Development (Explicit)

Docker mode is opt-in and also uses persistent MySQL and MongoDB stores:

```bash
cp .env.example .env
./start_app.sh docker
```

Compose forces `BRAINDAILY_STORE_BACKEND=persistent`. Container connections use
the `mysql:3306` and `mongodb:27017` service names, so host-local URLs in `.env`
cannot leak into containers. The default backend MySQL URL is derived from
`MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE` at container startup with
SQLAlchemy's URL builder, which percent-encodes reserved username/password
characters; an already URL-encoded `BRAINDAILY_DOCKER_MYSQL_URL` takes
precedence. `./start_app.sh docker` validates the rendered Compose model before
starting it. The backend runs migrations, MySQL seeding, MongoDB index creation,
and then Uvicorn.

Use explicit modes to restart or stop Docker:

```bash
./restart_app.sh docker
./stop_app.sh docker
```

The ordinary Docker stop runs `docker compose down --remove-orphans` without
`-v`, preserving the `mysql-data` and `mongo-data` named volumes. Published
ports are bound to `127.0.0.1` only.

Services:

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000/api/v1/health
- OpenAPI: http://localhost:8000/docs
- MySQL: localhost:3307
- MongoDB: localhost:27018

### Persistence verification

Use this check after changing lifecycle or database configuration:

1. Start BrainDaily, register or sign in, complete a training session, and note
   that the result appears in the progress calendar.
2. For local mode run `./restart_app.sh`; sign in again and confirm the training
   result and calendar entry are still present.
3. For Docker mode run `./stop_app.sh docker`, then `./start_app.sh docker`;
   sign in again and confirm the same training result and calendar entry remain.

Both restart paths reuse the existing MySQL and MongoDB data. Do not add `-v`
to Compose down unless permanent data deletion is explicitly intended.

## Manual Backend Commands

```bash
cd backend
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m alembic -c alembic.ini upgrade head
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m scripts.seed_mysql
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m scripts.init_mongo
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m uvicorn app.main:create_app --factory --reload
```

## Planning Artifacts

BMAD planning documents are under `_bmad-output/planning-artifacts/`, with the index in `docs/planning-index.md`.
