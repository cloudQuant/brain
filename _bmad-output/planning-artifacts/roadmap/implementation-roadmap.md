---
title: BrainDaily Roadmap and Epic Draft
status: draft
created: 2026-07-01
updated: 2026-07-01
---

# BrainDaily 开发路线与 Epic 草案

该文件不是正式 `bmad-create-epics-and-stories` 输出，而是根据当前 PRD 和架构整理的后续开发输入。正式进入实现前，可用 BMAD 的 epics/stories 流程拆成可执行故事。

## Phase 0: Repository Foundation

- 建立 `backend/`、`frontend/`、`docs/`、`tasks/` 目录。
- 配置 Docker Compose：FastAPI、Vue dev server、MySQL、MongoDB。
- 配置 lint、format、pytest、Vitest、Playwright。
- 输出 OpenAPI 初版和 README。

## Epic 1: User, Preferences, and Baseline

**Goal:** 用户可以试用、注册、设置可访问性偏好并完成基线评估。

- Story 1.1: FastAPI auth and user profile。
- Story 1.2: Vue onboarding and preference setup。
- Story 1.3: Baseline assessment API and UI。
- Story 1.4: Guest mode local storage import。

## Epic 2: Task Runtime and Core Tasks

**Goal:** 前端能稳定运行训练任务并记录标准 Trial。

- Story 2.1: Task plugin metadata contract。
- Story 2.2: Session Shell and monotonic timer。
- Story 2.3: Visual N-Back。
- Story 2.4: Stroop。
- Story 2.5: Schulte Table。
- Story 2.6: Processing Speed visual search。
- Story 2.7: Delayed Recall。

## Epic 3: Daily Plan and Adaptive Difficulty

**Goal:** 系统每天自动生成 10-15 分钟训练计划并调整难度。

- Story 3.1: DailyPlan MySQL model and API。
- Story 3.2: DifficultyPolicy v1。
- Story 3.3: Daily Plan frontend。
- Story 3.4: Session interruption and resume。
- Story 3.5: Low-frustration guardrails。

## Epic 4: Telemetry and Progress

**Goal:** 用户能看到个人趋势，系统能可靠保存高频训练数据。

- Story 4.1: MongoDB session/task/trial schema。
- Story 4.2: Trial batch ingestion。
- Story 4.3: Session aggregation worker。
- Story 4.4: Progress summary API。
- Story 4.5: Domain trend dashboard。

## Epic 5: Privacy, Export, and Family Summary

**Goal:** 用户掌控自己的数据，并可选择性分享摘要。

- Story 5.1: Data export job。
- Story 5.2: Account deletion and anonymization。
- Story 5.3: Consent grants。
- Story 5.4: Family Viewer dashboard。
- Story 5.5: Audit logging。

## Epic 6: Open Source Contribution System

**Goal:** 外部贡献者能安全新增训练任务。

- Story 6.1: Task authoring guide。
- Story 6.2: Task simulator fixtures。
- Story 6.3: Metadata validator。
- Story 6.4: Accessibility checklist in CI。
- Story 6.5: License and attribution scanner。

## Release Gates

- **MVP Alpha:** 账号、偏好、2 个任务、Session 保存、今日训练入口。
- **MVP Beta:** 5 个任务、自适应、趋势、导出、基础可访问性审查。
- **Open Source Launch:** README、贡献指南、任务 SDK、Docker Compose、CI。
- **Product Launch Candidate:** 家庭摘要、隐私删除、免责声明、性能和安全基线。

## Initial Test Matrix

| Area | Test Type | Minimum Coverage |
| --- | --- | --- |
| Auth | API + unit | register/login/refresh/delete |
| Task runtime | unit + E2E | timer, trial shape, keyboard input |
| N-Back | unit | scoring and difficulty transitions |
| Session ingest | API + integration | batch write and aggregation |
| Progress | unit + E2E | insufficient data, trend display |
| Accessibility | automated + manual | keyboard, focus, contrast, reduced motion |

