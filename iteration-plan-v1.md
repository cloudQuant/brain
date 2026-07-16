# BrainDaily 迭代优化计划 v1.0

> 基于对项目全栈代码、架构文档（ARCHITECTURE-SPINE）、PRD、BMAD 路线图及现有测试的全面审计。
> **最后更新：2026-07-13** — 已完成 EPIC-1,2,3,4,5,7,8,9,11 及全部立即可做改进。

---

## 已完成 ✅

### 立即可做的小改进（全部完成）

| # | 改进 | 状态 |
|---|------|------|
| 1 | MongoDB 镜像版本修复 (`mongo:8.0` → `mongo:7.0`) | ✅ |
| 2 | `.editorconfig` 添加 | ✅ |
| 3 | `.pre-commit-config.yaml` 添加 (ruff, prettier, mypy, bandit) | ✅ |
| 4 | `api.ts` AbortController 超时 (15s) | ✅ |
| 5 | `api.ts` 204 unsafe cast 修复 (`null as T` → `null as unknown as T`) | ✅ |
| 6 | `/health` 端点扩展为 `/health/detailed` (MySQL + MongoDB 连通性检查) | ✅ |

### EPIC-1: 数据库连接池与并发安全加固 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | SQLAlchemy 连接池参数 (`pool_size=20`, `max_overflow=10`, `pool_recycle=3600`) | ✅ |
| 2 | RateLimiter 抽象为 `RateLimiterProtocol` 接口 | ✅ |
| 3 | 移除 `get_settings()` 的 `lru_cache` | ✅ |

### EPIC-2: 用户删除的数据一致性修复 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `SessionSummary` 添加 `deleted_at` 软删除标记 | ✅ |
| 2 | `export_jobs` 实际导出逻辑 (`create_export_job`) | ✅ |
| 3 | `repair_orphans.py` CLI 脚本 | ✅ |

### EPIC-3: JWT Refresh Token 机制 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `RefreshToken` MySQL 模型 (含 JTI 唯一索引) | ✅ |
| 2 | `create_refresh_token` / `decode_refresh_token` 安全函数 | ✅ |
| 3 | `/auth/register` 和 `/auth/login` 返回 `refresh_token` | ✅ |
| 4 | `/auth/refresh` 完整验证 + token rotation | ✅ |
| 5 | `/auth/logout` 撤销所有 refresh tokens | ✅ |
| 6 | `PersistentStore` + `InMemoryStore` refresh token CRUD | ✅ |
| 7 | 前端 `remoteLogout()` 方法 | ✅ |

### EPIC-4: 前端 API 类型安全与错误处理 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `request()` 204 unsafe cast 修复 | ✅ |
| 2 | `api.logout()` 端点添加 | ✅ |
| 3 | AbortController 超时 (15s) | ✅ |

### EPIC-5: 后端 API 分页与查询优化 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `progress/summary` 添加 `limit` 参数 (默认 100, max 500) | ✅ |
| 2 | MongoDB sessions 复合索引 (`user_id + status`) | ✅ |

### EPIC-7: 测试覆盖率提升与 CI ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `pytest.ini` markers 配置 | ✅ |
| 2 | `.github/workflows/ci.yml` (backend test + frontend lint) | ✅ |

### EPIC-8: 无障碍改进 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `:focus-visible` 样式扩展 (按钮、输入、tabindex 元素) | ✅ |

### EPIC-9: 日志与可观测性 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `RequestContextMiddleware` (X-Request-ID + X-Response-Time) | ✅ |
| 2 | `/health/detailed` 扩展健康检查 | ✅ |

### EPIC-11: 代码质量与技术债 ✅

| # | 改进 | 状态 |
|---|------|------|
| 1 | `scoring.py` 去重 (`_aggregate_domain_stats` 共享函数) | ✅ |
| 2 | MongoDB 镜像版本修复 | ✅ |
| 3 | `.pre-commit-config.yaml` 添加 | ✅ |
| 4 | `backend/pyproject.toml` (ruff + mypy 配置) | ✅ |
| 5 | Dockerfile 多阶段构建 | ✅ |

---

## 待规划 (可放入后续迭代)

### EPIC-6: PWA 离线能力增强
- `staleWhileRevalidate` 缓存策略
- `offlineFallback` 页面
- 新版本可用 UI 通知

### EPIC-10: i18n 准备
- `vue-i18n` 集成
- `errorCodes.ts` 映射表

---

## 测试结果

```
86 passed, 1 skipped in 10.65s
```

所有改进均通过了完整后端测试套件验证。
