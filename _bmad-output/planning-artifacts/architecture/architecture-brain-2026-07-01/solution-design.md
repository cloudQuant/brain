---
title: BrainDaily 技术设计文档
status: draft
created: 2026-07-01
updated: 2026-07-01
---

# 技术设计文档：BrainDaily MVP

## 1. 系统上下文

BrainDaily 是 Web/PWA 应用。浏览器承担训练任务呈现和反应时采集，FastAPI 提供账号、计划、任务目录、训练提交、进度汇总、导出和家庭授权 API。MySQL 保存关系型业务事实，MongoDB 保存高频训练事件。

```mermaid
flowchart TB
  User["User / Family Viewer"] --> Web["Vue 3 PWA"]
  Web --> API["FastAPI API"]
  API --> MySQL["MySQL 8.4 LTS"]
  API --> Mongo["MongoDB 8.x"]
  API --> Worker["Background Worker"]
  Worker --> MySQL
  Worker --> Mongo
  API --> Export["Export File Store"]
```

## 2. 后端分层

- **api/v1:** 请求解析、鉴权、响应 envelope。
- **application services:** 编排 use case，不直接写 SQL/Mongo 查询。
- **domain policies:** DailyPlanPolicy、DifficultyPolicy、ScoringPolicy、ClaimPolicy。
- **repositories:** MySQLRepository、MongoTelemetryRepository。
- **jobs:** session aggregation、export generation、repair jobs。

FastAPI 使用依赖注入管理数据库 session、当前用户、request_id。所有 list API 必须分页。

## 3. 前端分层

- **features/today:** 今日计划和入口。
- **features/session:** 训练执行壳和任务调度。
- **features/progress:** 趋势看板。
- **task-runtime:** Task plugin registry、timer、input adapters、trial batching。
- **shared:** API client、error mapping、accessibility utilities、design tokens。

前端状态：

- Server state 使用 TanStack Query 或等价 query 层。
- UI state 使用 Pinia。
- Training runtime state 保持在 Session Shell 内，结束后批量提交。

## 4. 数据模型摘要

MySQL 示例核心表：

```text
users(id, email, password_hash, status, created_at)
user_profiles(user_id, birth_year, preferences_json, baseline_status)
task_catalog(id, slug, version, domain, status, metadata_json)
daily_plans(id, user_id, plan_date, status, estimated_minutes)
daily_plan_items(id, plan_id, task_slug, task_version, sequence, config_json)
session_summaries(id, user_id, mongo_session_id, started_at, completed_at, status, total_minutes)
difficulty_snapshots(id, user_id, task_slug, level, policy_version, updated_at)
consent_grants(id, user_id, viewer_user_id, scope, status)
export_jobs(id, user_id, status, file_url, expires_at)
```

MongoDB 示例文档：

```json
{
  "_id": "session_id",
  "user_id": "uuid",
  "daily_plan_id": "uuid",
  "task_runs": [
    {
      "task_slug": "visual-n-back",
      "task_version": "1.0.0",
      "started_at": "2026-07-01T04:00:00Z",
      "trials": [
        {
          "trial_index": 1,
          "stimulus": {"position": 4},
          "response": {"key": "match"},
          "correct": true,
          "reaction_ms": 742
        }
      ]
    }
  ]
}
```

## 5. API 约定

成功响应：

```json
{"data": {"id": "01J..."}}
```

错误响应：

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "details": [{"field": "email", "message": "Invalid email"}]
  }
}
```

状态码按语义使用：201 创建，204 删除成功，401 未登录，403 无权限，404 不存在，409 冲突，422 验证失败，429 限流。

## 6. 自适应难度

MVP 使用规则系统，不使用黑盒模型。

输入：

- 最近 3-5 次同 Task 表现。
- 正确率。
- 中位反应时。
- 完成率和中断。
- 用户疲劳反馈。

输出：

- next_level。
- reason_code。
- explanation_copy_key。

所有调整事件写入 MongoDB `difficulty_events`，当前快照写入 MySQL `difficulty_snapshots`。

## 7. 安全与隐私

- 密码使用 Argon2id 或 bcrypt。
- Token 使用短期 access token + refresh token rotation。
- Login、export、delete、trial batch API 限速。
- Trial 原始数据不进入普通应用日志。
- 家庭成员只访问授权摘要。
- 账号删除必须清理 MySQL 和 MongoDB 可识别数据。

## 8. 测试策略

- 后端：pytest，覆盖 service policy、repository contract、API schema。
- 前端：Vitest，覆盖 Task runtime、scoring、accessibility utilities。
- E2E：Playwright，覆盖 First Try、Daily Routine、Session Resume、Data Export。
- Contract：OpenAPI schema 作为前后端契约。
- 数据：MongoDB trial fixtures 和 MySQL migration smoke tests。

## 9. 部署建议

开发环境使用 Docker Compose：backend、frontend、mysql、mongodb。生产初期可用单体 API + worker 进程 + 托管 MySQL/MongoDB。静态前端由 CDN 或 Nginx 托管。

## 10. 关键实现顺序

1. Monorepo scaffold。
2. FastAPI health/auth/users。
3. Vue shell + design tokens。
4. Task runtime + 2 个任务。
5. Session telemetry 写入 MongoDB。
6. Daily Plan 和自适应规则。
7. Progress dashboard。
8. Export/delete/family summary。

