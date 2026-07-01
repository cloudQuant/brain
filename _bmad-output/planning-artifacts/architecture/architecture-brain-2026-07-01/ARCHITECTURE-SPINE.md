---
name: BrainDaily
type: architecture-spine
purpose: build-substrate
altitude: feature
paradigm: modular-monolith + hexagonal-boundaries
scope: BrainDaily MVP
status: draft
created: 2026-07-01
updated: 2026-07-01
binds:
  - FR-1..FR-24
sources:
  - ../../prds/prd-brain-2026-07-01/prd.md
  - ../../ux-designs/ux-brain-2026-07-01/EXPERIENCE.md
companions:
  - solution-design.md
---

# Architecture Spine：BrainDaily

## Design Paradigm

BrainDaily 采用模块化单体，内部使用 Hexagonal Architecture。FastAPI 后端按 Domain 分模块，每个模块包含 API router、application service、domain policy、repository adapter。Vue 3 前端按 feature module 组织，训练任务以 Task Plugin 方式注册。

```mermaid
flowchart LR
  UI["Vue 3 PWA"] --> API["FastAPI /api/v1"]
  API --> APP["Application Services"]
  APP --> DOMAIN["Domain Policies"]
  APP --> MYSQL["MySQL repositories"]
  APP --> MONGO["MongoDB repositories"]
  APP --> JOBS["Background jobs"]
  JOBS --> MYSQL
  JOBS --> MONGO
```

## Invariants & Rules

### AD-1 — MySQL owns relational business truth

- **Binds:** users, auth, plans, task catalog, consent, family sharing, billing flags, aggregate snapshots.
- **Prevents:** user identity or authorization being reconstructed from telemetry.
- **Rule:** 如果数据需要强一致关系、唯一约束、权限判断或管理后台编辑，它属于 MySQL。

### AD-2 — MongoDB owns high-volume training telemetry

- **Binds:** Session, TaskRun, Trial, difficulty adjustment events, client timing diagnostics.
- **Prevents:** MySQL schema being distorted by flexible per-task trial payloads.
- **Rule:** 试次级数据和任务私有 payload 存 MongoDB；MySQL 只保存可查询汇总和索引引用。

### AD-3 — No cross-database distributed transaction

- **Binds:** all write paths touching both MySQL and MongoDB.
- **Prevents:** fragile two-phase commit or hidden consistency assumptions.
- **Rule:** 跨库写入采用 application outbox + repair job。用户可见结果以 Session local result 为先，服务端汇总最终一致。

### AD-4 — Task plugins are declarative at the boundary

- **Binds:** all cognitive tasks.
- **Prevents:** each task inventing incompatible metadata, scoring, and telemetry.
- **Rule:** 每个 Task 必须提供 metadata、schema version、scoring policy、difficulty policy、accessibility profile 和 simulator fixtures。

### AD-5 — Timing-critical interaction is client-measured

- **Binds:** Trial reaction time and stimulus presentation.
- **Prevents:** network latency corrupting cognitive task metrics.
- **Rule:** 前端用 monotonic clock 记录 reaction_ms，服务端只校验范围、签名和异常值，不重新计算反应时。

### AD-6 — API response envelope is uniform

- **Binds:** all REST endpoints.
- **Prevents:** frontend feature modules parsing incompatible success/error shapes.
- **Rule:** 成功返回 `{ "data": ... }`，分页返回 `{ "data": [], "meta": ..., "links": ... }`，错误返回 `{ "error": { "code", "message", "details" } }`。

### AD-7 — Product claims are controlled content

- **Binds:** reports, result pages, content library, marketing copy.
- **Prevents:** medical overclaim or inconsistent disclaimers.
- **Rule:** 所有脑健康解释来自 versioned content table；训练模块不得在代码里硬编码医疗化结论。

### AD-8 — Open-source core must run without paid services

- **Binds:** MVP deployment and contribution model.
- **Prevents:** future premium features making open-source MVP unusable.
- **Rule:** 核心训练、个人趋势、导出和基础自部署不得依赖闭源服务；高级功能通过 feature flag 和 optional service adapter 接入。

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| IDs | Public IDs use UUIDv7 or ULID-like sortable IDs; MongoDB internal `_id` is not exposed directly. |
| Dates | API uses ISO 8601 UTC timestamps. User locale formatting only in frontend. |
| URLs | REST resources use plural kebab-case under `/api/v1`. |
| Errors | Use machine-readable `error.code`; frontend maps codes to localized copy. |
| Domain names | Use glossary terms: DailyPlan, Session, Task, Trial, Domain, DifficultyPolicy. |
| Auth | Bearer access token + refresh token; service dependencies receive `current_user`. |
| Config | Runtime config via environment variables; feature flags stored in MySQL. |
| Logging | Structured JSON logs with request_id, user_id when available, no raw Trial payload in app logs. |

## Stack

| Name | Version / Baseline |
| --- | --- |
| Python | 3.12+ |
| FastAPI | 0.138.2 |
| Pydantic | v2 line |
| SQLAlchemy | 2.0.51 |
| Alembic | 1.18.5 |
| MySQL | 8.4 LTS |
| MongoDB | 8.0 production baseline; 8.2 compatible after validation |
| Motor | 3.7.1 |
| Vue | 3.5.39 |
| Vite | 8.1.2 |
| Pinia | 3.0.4 |
| Vue Router | 5.1.0 |
| Test stack | pytest, httpx, Playwright, Vitest |

## Structural Seed

```text
brain/
  backend/
    app/
      main.py
      api/v1/
      core/
      domains/
        users/
        training/
        tasks/
        progress/
        family/
      infrastructure/
        mysql/
        mongodb/
        jobs/
      tests/
  frontend/
    src/
      app/
      features/
        today/
        session/
        progress/
        tasks/
        settings/
        family/
      shared/
      task-runtime/
      tests/
  docs/
  _bmad-output/
```

## Data Ownership

```mermaid
erDiagram
  USER ||--o{ DAILY_PLAN : has
  USER ||--o{ SESSION_SUMMARY : has
  USER ||--o{ CONSENT_GRANT : grants
  TASK_CATALOG ||--o{ DAILY_PLAN_ITEM : schedules
  DAILY_PLAN ||--o{ DAILY_PLAN_ITEM : contains
  SESSION_SUMMARY ||--|| MONGO_SESSION : references
```

MySQL tables:

- users
- user_profiles
- task_catalog
- daily_plans
- daily_plan_items
- session_summaries
- difficulty_snapshots
- consent_grants
- family_viewers
- feature_flags
- content_claims
- export_jobs
- audit_logs

MongoDB collections:

- sessions
- task_runs
- trials
- difficulty_events
- client_events
- raw_imports

## API Surface Seed

```text
POST   /api/v1/auth/register
POST   /api/v1/auth/login
POST   /api/v1/auth/refresh
GET    /api/v1/me
PATCH  /api/v1/me/preferences
POST   /api/v1/baseline-assessments
GET    /api/v1/daily-plans/today
POST   /api/v1/sessions
PATCH  /api/v1/sessions/{session_id}
POST   /api/v1/sessions/{session_id}/task-runs
POST   /api/v1/sessions/{session_id}/task-runs/{task_run_id}/trials:batch
POST   /api/v1/sessions/{session_id}/complete
GET    /api/v1/progress/summary
GET    /api/v1/tasks
POST   /api/v1/export-jobs
DELETE /api/v1/me
```

## Capability → Architecture Map

| Capability | Lives in | Governed by |
| --- | --- | --- |
| Onboarding and baseline | `domains/users`, `features/settings` | AD-1, AD-6 |
| Daily Plan | `domains/training`, `features/today` | AD-1, AD-3 |
| Task runtime | `task-runtime`, `domains/tasks` | AD-4, AD-5 |
| Session telemetry | `domains/training`, MongoDB adapters | AD-2, AD-3 |
| Progress dashboard | `domains/progress`, `features/progress` | AD-1, AD-2 |
| Family sharing | `domains/family`, `features/family` | AD-1, AD-7 |
| Open-source task SDK | `task-runtime`, `docs` | AD-4, AD-8 |

## Deferred

- Redis cache and queue choice: defer until first implementation because MVP can start with DB-backed jobs.
- Native mobile apps: defer until PWA retention proves value.
- Payment/subscription service: defer until open-source MVP stabilizes.
- Clinical/research mode: defer; requires separate consent, ethics, and data governance.
