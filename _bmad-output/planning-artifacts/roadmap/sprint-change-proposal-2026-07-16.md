---
title: BrainDaily Sprint Change Proposal - 14-task rotation, training calendar, and local-first persistence
status: approved
date: 2026-07-16
scope: moderate
approval_source: user-message-2026-07-16
---

# BrainDaily Sprint Change Proposal

## 1. Issue Summary

The v3 draft proposed limiting the daily product to five stable tasks and keeping nine experimental tasks outside the normal daily plan. The user corrected that direction:

- all 14 existing training tasks must remain part of the product;
- a user should train only several selected tasks on a given day, not finish all 14;
- a calendar must show actual daily training activity;
- local installation and development must be attempted first;
- `start_app.sh dev` must use local MySQL and MongoDB;
- Docker must also use persistent MySQL and MongoDB rather than `InMemoryStore`.

Current evidence supports the change. Both local and authenticated daily plans currently contain all 14 tasks, producing an unrealistic 46-minute plan. The frontend only considers the day complete after all plan items finish. Docker starts database containers but the application selects `InMemoryStore` because Compose uses the `development` environment. There is no monthly training calendar.

## 2. Impact Analysis

### Epic impact

- **V3-E1 Daily plan:** redefine the plan as a small daily selection drawn from a 14-task catalog. Add a pre-session selection step and eliminate all-14 daily completion semantics.
- **V3-E3 Persistence:** make store selection explicit. Local dev and Docker both select the persistent store and run migrations before application startup.
- **V3-E4 Progress:** add a monthly activity contract based on completed task runs, not an inferred score or completed-all-tasks flag.
- **V3-E5 Task quality:** retain all 14 tasks. `experimental` remains a maturity label, not a reason to remove a playable task.
- **V3-E7 Release gates:** add local-database startup, migration, persistence-restart, plan-rotation, and calendar tests.

No existing epic becomes obsolete. E1, E3, E4, and E7 move ahead of baseline and peripheral feature work because they form the daily product's usable foundation.

### Artifact changes

- PRD/UX: distinguish the complete task catalog, recommended daily selection, user-selected session, and actual completed activity.
- Architecture: use an explicit `memory|persistent` store setting; treat Alembic as the runtime schema authority; expose a calendar aggregation contract.
- Frontend: show all 14 tasks, default-select the rotating recommendation, allow selection changes before session start, and render a monthly calendar.
- Backend: generate a deterministic rotating recommendation, persist a selected plan, aggregate completed task runs by local date, and expose `/progress/calendar`.
- Operations: make local dev the default `start_app.sh` mode; reserve Docker for explicit `start_app.sh docker`.

## 3. Options Considered

### Option 1 - Direct adjustment (selected)

Keep the existing catalog, session, and score architecture. Change the daily plan to a small rotating subset, allow a user to replace that subset before starting, and add a read-only calendar aggregation. Add explicit persistent-store configuration to both runtime paths.

- Effort: medium
- Risk: medium
- Benefit: directly satisfies the corrected product model without rewriting all task components.

### Option 2 - Keep all 14 in every daily plan

This preserves current code shape but continues to imply that all items belong to one session. Frontend-only hiding would leave backend completion and persistence semantics ambiguous.

- Effort: low
- Risk: high
- Decision: rejected.

### Option 3 - Reduce the catalog to five stable tasks

This was the previous v3 proposal and conflicts with the explicit requirement that all 14 tasks remain in the product.

- Effort: low
- Risk: product-direction conflict
- Decision: rejected.

## 4. Approved Product Contract

1. `/tasks` and the local registry contain exactly 14 playable tasks.
2. The default daily recommendation contains 3-4 tasks in standard mode or 2-3 in light mode.
3. A deterministic date rotation covers all 14 tasks over time.
4. Before starting, the user may select any non-empty subset of the 14 tasks.
5. The session completion boundary is the selected subset, not the full catalog.
6. Completing any task creates daily activity. Unselected or unfinished tasks are not failures.
7. The calendar shows completed task count and task names for each local calendar day.
8. Guest calendar data comes from local score history. Authenticated calendar data comes from persisted task-run completion timestamps.
9. `start_app.sh` defaults to local development. `start_app.sh dev` requires persistent local MySQL and MongoDB.
10. `start_app.sh docker` explicitly selects the persistent store and keeps database volumes.

## 5. Detailed Change Proposals

### Daily plan

**Old:** all stable and experimental tasks are appended to the same daily plan; the displayed total is capped independently of item minutes.

**New:** the policy rotates through the complete catalog and emits a default 3-4 task recommendation whose total equals its item sum. A selection endpoint replaces the not-yet-started plan with the user's chosen non-empty subset.

### Session outcome

**Old:** frontend completion requires all daily plan tasks, which currently means all 14.

**New:** only tasks selected into the current daily plan are required. A user may pause after a completed task; that completed task still appears in calendar activity. There is no `failed` daily outcome.

### Progress calendar

**Old:** progress contains score rows but no day-level activity view.

**New:** `GET /api/v1/progress/calendar?month=YYYY-MM&utc_offset_minutes=N` returns days with deduplicated completed task slugs and counts. The frontend renders a month grid and selected-day details.

### Store selection and startup

**Old:** production alone selects `PersistentStore`; Docker defaults to development and therefore uses memory. Root `.env` also contains container-only hostnames.

**New:** `BRAINDAILY_STORE_BACKEND` explicitly selects `memory` or `persistent`. Tests remain memory-backed unless a store is injected. Local and Docker scripts set `persistent`; local URLs use `127.0.0.1`, while Compose uses service DNS names.

### Schema management

**Old:** `SqlAlchemyRelational.for_url()` invokes `create_all`, the v2 upgrade drops existing tables, and no Alembic revision creates `refresh_tokens`.

**New:** normal runtime relies on Alembic, destructive upgrade logic is removed, and a forward migration creates the missing refresh-token schema. Test-only schema creation remains explicit.

## 6. Implementation Handoff

Scope classification: **Moderate**.

- Product/developer responsibility: maintain the corrected v3 plan and acceptance criteria.
- Developer responsibility: implement plan selection, calendar aggregation/UI, persistent-store configuration, migrations, and startup scripts using TDD.
- Reviewer responsibility: verify product semantics, persistence after restart, and absence of all-14 daily completion assumptions.

Success criteria:

- 14 tasks remain listed and implemented;
- default daily recommendation is small, deterministic, and rotates across all tasks;
- a user can choose a non-empty subset and finish only that subset;
- partial-day task completions appear in the calendar without a failure label;
- local and Docker detailed health checks report real database connectivity;
- restart preserves registered users and training history;
- relevant unit, integration, build, and E2E checks pass.

## 7. Checklist and Approval Record

- [x] Trigger and evidence documented.
- [x] Epic and artifact impact assessed.
- [x] Direct adjustment, rollback, and MVP redefinition considered.
- [x] Direct adjustment selected.
- [x] PRD/architecture/UX changes specified.
- [x] Implementation and review handoff defined.
- [x] User approval recorded: the 2026-07-16 message explicitly requested these corrections and instructed development to proceed.
