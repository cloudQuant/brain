---
title: BrainDaily v3 implementation plan - selectable daily training, calendar, local-first persistence
status: implemented-pending-user-acceptance
date: 2026-07-16
completed: 2026-07-16
source_change_proposal: sprint-change-proposal-2026-07-16.md
---

# Implementation Plan

## Global constraints

- Preserve all 14 registered task slugs and their working components.
- A day never has a `failed` outcome because tasks were unselected or unfinished.
- The default recommendation is 3-4 tasks in standard mode and 2-3 in light mode.
- A user may select any non-empty subset before starting; only that subset defines session completion.
- Calendar activity is derived from actual task completion timestamps.
- Guest and authenticated calendar dates follow the user's local date.
- `start_app.sh` defaults to local development; Docker is an explicit mode.
- `start_app.sh dev` and Docker both set the persistent store and must not silently fall back to memory.
- Runtime schema changes use Alembic. Existing business tables must never be dropped during upgrade.
- Python commands use `/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python ...`.
- Existing uncommitted user changes must be preserved; no broad rewrites, resets, or commits.

## Task 1 - Daily rotation and user-selected plan

Files:

- `backend/tests/unit/test_daily_plan_policy.py`
- `backend/tests/api/test_training_api.py`
- `backend/app/domains/training/policies.py`
- `backend/app/api/v1/_shared.py`
- `backend/app/api/v1/endpoints/tasks.py`
- `frontend/src/task-runtime/session-plan.test.ts`
- `frontend/src/features/today/plan.ts`
- `frontend/src/task-runtime/types.ts`

Red tests:

1. Assert the catalog still contains exactly 14 tasks.
2. Assert a standard default plan contains 3-4 tasks, totals the item minutes, and is deterministic for the same date.
3. Assert a 14-day window recommends every catalog task at least once.
4. Assert light mode contains 2-3 tasks and is shorter.
5. Assert `PUT /daily-plans/today` accepts a distinct non-empty subset, rejects unknown/duplicate/empty slugs, and cannot replace a started plan.
6. Assert local and API plan selection have matching task order and totals.

Implementation:

- Add a policy version and deterministic date rotation over the complete catalog.
- Add optional selected slugs to plan generation.
- Add `DailyPlanSelectionRequest` and `PUT /daily-plans/today`.
- Replace the old cache-length test with a policy-version check.
- Keep `estimated_minutes` equal to the selected item sum.

## Task 2 - Frontend 14-task selector and subset completion

Files:

- `frontend/src/shared/api.test.ts`
- `frontend/src/shared/api.ts`
- `frontend/src/shared/useApiSession.test.ts`
- `frontend/src/shared/useApiSession.ts`
- `frontend/src/shared/useTrainingStore.test.ts`
- `frontend/src/shared/useTrainingStore.ts`
- `frontend/src/features/today/TodayView.test.ts`
- `frontend/src/features/today/TodayView.vue`
- `frontend/src/features/session/SessionView.test.ts`
- `frontend/src/features/session/SessionView.vue`

Red tests:

1. Today view shows all 14 selectable tasks and marks the default recommendation.
2. Start is disabled for an empty selection.
3. Selecting two tasks replaces the local/API plan with exactly those tasks.
4. Completing the selected subset ends the session without entering the other 12 tasks.
5. Completing one task records activity even if the remaining selected task is paused.
6. Duplicate completion callbacks remain idempotent.

Implementation:

- Keep a pre-session selection in Today view, initialized from the current plan.
- Add local `selectPlanTasks()` and API `updatePlanSelection()` operations.
- Render all 14 tasks with recommended/experimental labels and selection controls.
- Keep Session view driven only by the selected plan items.
- Replace all-14 wording with selected-task wording.

## Task 3 - Calendar domain, API, and persistence boundary

Files:

- `backend/tests/unit/test_scoring.py`
- `backend/tests/api/test_training_api.py`
- `backend/tests/integration/test_persistent_store.py`
- `backend/app/domains/training/scoring.py`
- `backend/app/domains/training/store.py`
- `backend/app/domains/training/telemetry.py`
- `backend/app/infrastructure/memory/repositories.py`
- `backend/app/infrastructure/telemetry/mongo.py`
- `backend/app/infrastructure/persistent.py`
- `backend/app/api/v1/endpoints/progress.py`

Red tests:

1. Group completed task runs by local date and deduplicate task slugs.
2. Include completed runs from interrupted sessions; exclude unfinished runs.
3. Handle UTC offset and month boundaries correctly.
4. `GET /progress/calendar` validates month and offset and returns deterministic day ordering.
5. Memory and persistent stores expose all user sessions consistently.

Implementation:

- Add `sessions_for_user()` to Store/Telemetry boundaries.
- Aggregate only task runs whose `completed_at` is set.
- Return `{month, days:[{date, completed_task_slugs, completed_count}]}`.

## Task 4 - Monthly training calendar UI

Files:

- `frontend/src/features/progress/calendar.test.ts`
- `frontend/src/features/progress/calendar.ts`
- `frontend/src/features/progress/MonthlyTrainingCalendar.test.ts`
- `frontend/src/features/progress/MonthlyTrainingCalendar.vue`
- `frontend/src/features/progress/ProgressView.test.ts`
- `frontend/src/features/progress/ProgressView.vue`
- `frontend/src/shared/api.ts`
- `frontend/src/styles.css`

Red tests:

1. Build correct month grids for leading/trailing days and leap years.
2. Aggregate guest score history by local date.
3. Render completed counts, empty days, month navigation, and selected-day task names.
4. Authenticated mode calls the calendar API with the browser UTC offset.

Implementation:

- Keep calendar math in pure functions.
- Use guest score history locally and the calendar endpoint when authenticated.
- Add accessible month controls, weekday labels, status text, and selected-day details.

## Task 5 - Explicit persistent store and migration safety

Files:

- `backend/tests/unit/test_store_selection.py`
- `backend/tests/unit/test_migration_safety.py`
- `backend/app/core/config.py`
- `backend/app/main.py`
- `backend/app/infrastructure/mysql/relational.py`
- `backend/app/infrastructure/persistent.py`
- `backend/alembic/versions/202607130001_add_v2_features_tables.py`
- `backend/alembic/versions/202607160001_add_refresh_tokens.py`

Red tests:

1. `memory` selects `InMemoryStore`; `persistent` invokes the persistent-store factory independent of environment name.
2. Invalid store values fail settings validation.
3. The v2 upgrade contains no business-table drop operation.
4. Alembic metadata includes a forward migration for `refresh_tokens`.
5. Normal `for_url()` does not call `create_all`; schema creation is test-only and explicit.

Implementation:

- Add `store_backend` setting.
- Select stores explicitly in `_default_store`.
- Alias domain and ORM baseline models correctly.
- Remove destructive migration setup and add the missing forward migration.
- Keep an explicit `create_schema=True` escape hatch only for isolated tests.

## Task 6 - Local-first startup and Docker persistence

Files:

- `tests/scripts/test_startup_scripts.sh`
- `start_app.sh`
- `restart_dev.sh`
- `.env.example`
- `docker-compose.yml`
- `README.md`

Red checks:

1. Shell syntax passes.
2. The no-argument and `dev` paths do not require Docker.
3. Dev exports `BRAINDAILY_STORE_BACKEND=persistent`, uses loopback database hosts, and runs Alembic/seed/index initialization before Uvicorn.
4. Docker exports the persistent store and uses Compose service hostnames.
5. Compose renders valid configuration and keeps named database volumes.

Implementation:

- Dispatch `start_app.sh` by `dev|docker`, defaulting to `dev`.
- Probe local MySQL/MongoDB and attempt Homebrew service start when installed but stopped.
- Install missing frontend/backend project dependencies locally before startup.
- Run migration and initialization commands through the Anaconda environment.
- Separate local `.env` URLs from Docker-internal URLs.
- Update README with local-first setup and persistence verification.

## Task 7 - Integrated verification and review

Commands:

```bash
cd backend
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m pytest tests -q

cd ../frontend
npm test
npm run build
npm run test:e2e

cd ..
bash -n start_app.sh restart_dev.sh stop_app.sh stop_dev.sh
docker compose config
./start_app.sh dev
```

Acceptance scenarios:

1. The Today page lists 14 tasks and starts with a 3-4 task recommendation.
2. Select two arbitrary tasks, complete them, and verify the session ends without entering the other tasks.
3. Complete one task and pause; verify the calendar shows that task for the local date.
4. Restart the local backend and verify the authenticated calendar record remains.
5. Start Docker explicitly, create another record, restart the backend/container set without deleting volumes, and verify persistence.
6. Run an independent final code review against this plan and resolve all critical/important findings.

## Implementation acceptance snapshot - 2026-07-16

Implemented scope:

- The catalog and task library contain all 14 tasks. A deterministic standard recommendation selects 3-4 tasks, a light recommendation selects 2-3, and the user may replace either recommendation with any non-empty subset before starting.
- Every task now has a normal, scored completion path. The fixed 14-task browser matrix selects, enters, completes, and persists each task through its real component. “Pause and return” no longer records a false completion.
- The server enforces the selected daily-plan boundary, rejects zero-trial task completion, and only completes a session after every selected task has a completed run. Completed runs from interrupted sessions still enter the calendar, task history, and domain trend facts.
- The monthly calendar uses the user's local date and supports both guest history and authenticated persistent history.
- `start_app.sh` defaults to local persistent development; Docker is explicit. Both modes require real MySQL and MongoDB. Local service processes use isolated process groups, and Docker uses persistent named volumes.
- Alembic safely adopts empty, legacy, partial, and already-stamped v2 schemas. A real MySQL test builds historical v2, inserts business data, upgrades to head twice, and verifies preservation.
- The unvalidated brain-age surface was removed from the frontend and public API.

Acceptance evidence:

| Check | Result |
| --- | --- |
| Backend pytest | 186/186 passed, including real MySQL/MongoDB and historical-v2 migration tests |
| Frontend Vitest | 39 files, 215/215 passed |
| Frontend production build | Passed |
| All-task browser matrix | 14/14 passed through normal task protocols |
| Full browser suite on latest Docker images | 24/24 passed |
| Lifecycle script checks | 15/15 passed; Shell syntax and Compose rendering passed |
| Docker persistence | Named volumes retained; pre-existing authenticated Stroop calendar record survived repeated rebuild/restart |
| Runtime database state | Alembic `202607160002`; task catalog 14 rows |
| Local-first dry run | Passed while Docker occupied 5173/8000, without stopping foreign listeners |
| Independent reviews | Persistence, operations, and integrated reviews all passed; Spec PASS / Quality APPROVED, with no remaining findings |

Operational note:

- This machine's local MySQL service is running, but no working local application/admin credentials are present in a `.env` file. A real `start_app.sh dev` attempt therefore fails safely with instructions for `BRAINDAILY_MYSQL_ADMIN_URL`; it does not reset credentials, invoke Docker, or fall back to memory. Once valid local credentials are supplied, the scripted path performs migration, seed, Mongo indexes, and local server startup in that order.
