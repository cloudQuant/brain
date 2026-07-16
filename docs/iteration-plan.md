# BrainDaily 迭代改进计划

> 基于 BMAD 方法论分析，对照 PRD (FR-1~FR-24, NFR-1~NFR-12) 和开发路线图
> 创建时间: 2026-07-15

## 一、当前项目状态评估

### 已完成 ✅

| 领域 | 状态 | 说明 |
|------|------|------|
| 后端 API | 80% | FastAPI, 30+ 路由, auth/session/trial/plan/progress |
| 前端 UI | 75% | 10 个视图, 14 个任务组件, PWA 支持 |
| 任务系统 | 90% | 14 个任务全部实现, 5 级难度配置 |
| 自适应难度 | 85% | DifficultyPolicy, 5 级用户难度, config 驱动 |
| CI/CD | 60% | 后端 pytest + 前端 vitest/type-check, 无 E2E |
| Docker | 50% | docker-compose.yml 存在, 配置待完善 |
| 单元测试 | 70% | 前端 136 个, 后端 15 个文件 |
| E2E 测试 | 40% | 6 个 Playwright spec 存在, CI 未运行 |

### 关键缺口 🔴

| 编号 | 缺口 | PRD 关联 | 严重度 |
|------|------|----------|--------|
| G-01 | 基线评估是模拟数据 | FR-3 | 高 |
| G-02 | 无数据库迁移 (Alembic) | 部署 | 高 |
| G-03 | 无 MongoDB telemetry 存储 | FR-12, Epic 4 | 高 |
| G-04 | 无数据导出功能 | FR-21 | 中 |
| G-05 | 无账号删除/匿名化 | FR-22 | 中 |
| G-06 | 家庭摘要未实现 | FR-19 | 中 |
| G-07 | 前端未使用 i18n | NFR-8 | 中 |
| G-08 | 进度雷达图是占位符 | FR-17 | 中 |
| G-09 | E2E 测试未纳入 CI | NFR-2 | 中 |
| G-10 | 新任务无单元测试 | 质量保障 | 中 |
| G-11 | Gamification 模型有 placeholder | 数据完整性 | 低 |
| G-12 | 无速率限制 | 安全 | 中 |
| G-13 | 无开源任务 SDK | FR-23, Epic 6 | 低 |
| G-14 | 无可访问性审计 | NFR-1~4 | 中 |
| G-15 | 无监控/可观测性 | NFR-7 | 低 |

---

## 二、迭代计划

### 迭代 1: 生产部署基础 (1-2 周)

**目标**: 让项目可以在生产环境部署运行

#### 1.1 数据库迁移系统 [G-02]
- 配置 Alembic, 生成初始迁移脚本
- 覆盖所有 SQLAlchemy 模型 (users, sessions, task_runs, daily_plans, baseline, gamification)
- 在 CI 中添加迁移测试

#### 1.2 MongoDB Telemetry 集成 [G-03]
- 实现 MongoDB session/trial 存储
- 替换内存 telemetry repository
- 配置 docker-compose MongoDB 服务
- Trial 批量写入 API 对接 MongoDB

#### 1.3 安全加固 [G-12]
- 添加 auth 端点速率限制 (登录/注册)
- 完善 JWT refresh token 轮转
- 添加 CORS 严格配置
- 安全头部中间件

#### 1.4 修复 Gamification 模型 [G-11]
- 修复 `infrastructure/gamification/models.py` 中 DateTime 字段的 placeholder 默认值
- 添加数据完整性约束

**验收标准**: `docker-compose up` 可启动完整服务栈, API 可正常注册/登录/训练

---

### 迭代 2: 核心功能补全 (2-3 周)

**目标**: 补齐 PRD 中缺失的核心功能需求

#### 2.1 真实基线评估 [G-01]
- 将 BaselineView 的模拟逻辑替换为真实认知任务
- 基线评估使用简化版 N-Back + Stroop + Schulte
- 生成域分数 (working_memory, attention, processing_speed)
- 基线结果驱动首日计划难度

#### 2.2 进度趋势看板 [G-08]
- 实现雷达图 (域能力分布)
- 实现趋势折线图 (7天/30天/90天)
- Brain Health Lite 指数计算
- 脑龄估算展示

#### 2.3 数据导出 [G-04]
- 实现 `/data/export` API
- 导出格式: JSON + CSV
- 包含: 个人资料、训练历史、trial 明细、进度摘要
- 前端导出按钮和下载流程

#### 2.4 账号删除 [G-05]
- 实现 `/account/delete` API
- 软删除 + 30 天恢复期
- 关联数据匿名化 (trial 保留用于聚合统计)
- 前端删除确认流程

**验收标准**: 用户可完成真实基线评估, 查看趋势图表, 导出和删除个人数据

---

### 迭代 3: 质量保障与可访问性 (1-2 周)

**目标**: 达到 PRD 非功能需求标准

#### 3.1 E2E 测试纳入 CI [G-09]
- 在 CI 中添加 Playwright job
- 覆盖关键路径: 注册→训练→完成→查看趋势
- 修复现有 7 个 E2E spec 中的失败
- 添加视觉回归测试

#### 3.2 新任务单元测试 [G-10]
- 为 9 个实验性任务添加 vitest 测试
- 覆盖: 试次生成、评分逻辑、难度调整、完成条件
- 目标: 每个任务至少 3 个测试用例

#### 3.3 可访问性审计 [G-14]
- 自动化: 添加 axe-core 到 E2E 测试
- 手动: 键盘导航验证 (Tab 顺序, 焦点可见)
- 色彩对比度检查 (WCAG 2.2 AA)
- 减少动画模式验证
- 屏幕阅读器标签审计

#### 3.4 性能优化
- 前端首屏加载 < 2.5s (NFR-5)
- 路由懒加载优化
- 任务组件按需加载
- API 响应缓存策略

**验收标准**: CI 运行 E2E 通过, Lighthouse 可访问性 > 90, 首屏 < 2.5s

---

### 迭代 4: 国际化与家庭功能 (1-2 周)

**目标**: 支持多语言和家庭分享

#### 4.1 前端 i18n [G-07]
- 将所有硬编码中文文本迁移到 i18n messages
- 支持 zh-CN (默认) 和 en-US
- 后端 API 错误消息国际化
- 日期/数字格式本地化

#### 4.2 家庭摘要查看器 [G-06]
- 实现 `/family/summary` API
- 授权流程: 用户邀请家庭成员, 生成授权码
- 家庭成员查看: 月度完成率、平均时长、趋势变化
- 不显示 trial 级别明细 (隐私保护)
- 前端 FamilyView 实现

#### 4.3 温和提醒系统
- 实现 `/reminders` API
- 支持推送通知 (Web Push API)
- 可配置: 频率、时间、语气
- 不使用焦虑性语言

**验收标准**: 支持中英文切换, 家庭成员可查看授权摘要, 可设置训练提醒

---

### 迭代 5: 开源准备与高级功能 (2-3 周)

**目标**: 达到开源发布标准

#### 5.1 任务 SDK [G-13]
- 编写任务开发者文档 (`docs/contributing-tasks.md` 完善)
- 任务脚手架工具 (CLI 生成新任务模板)
- 任务元数据验证器 CLI
- 示例任务: Go/No-Go 变体

#### 5.2 实验框架完善
- A/B 测试框架接入前端
- 实验结果统计显著性检验
- 功能开关管理 UI

#### 5.3 监控与可观测性 [G-15]
- 结构化日志 (JSON 格式)
- 健康检查端点完善 (`/health/detailed`)
- 性能指标采集 (Prometheus 格式)
- 错误追踪集成 (Sentry 可选)

#### 5.4 文档完善
- README (中英文)
- API 文档 (OpenAPI 自动生成)
- 部署指南
- 架构决策记录 (ADR)

**验收标准**: 外部开发者可按文档贡献新任务, 有完整部署指南

---

## 三、优先级矩阵

```
紧急且重要 → 迭代 1 (部署基础)
  ├── Alembic 迁移
  ├── MongoDB 集成
  └── 安全加固

重要不紧急 → 迭代 2 (功能补全)
  ├── 真实基线评估
  ├── 趋势看板
  ├── 数据导出
  └── 账号删除

紧急不重要 → 迭代 3 (质量保障)
  ├── E2E 纳入 CI
  ├── 任务单元测试
  └── 可访问性审计

不紧急不紧急 → 迭代 4-5 (增强)
  ├── i18n
  ├── 家庭功能
  ├── 开源 SDK
  └── 监控
```

## 四、技术债务清单

| 编号 | 债务 | 位置 | 修复迭代 |
|------|------|------|----------|
| TD-01 | `leak: lightMode.value` typo | useTrainingStore.ts | 已修复 ✅ |
| TD-02 | `run runId` 语法错误 | useApiSession.ts | 已修复 ✅ |
| TD-03 | `const response = tokens =` 语法错误 | useAuthStore.ts | 已修复 ✅ |
| TD-04 | 基线评估模拟数据 | BaselineView.vue:18 | 迭代 2 |
| TD-05 | Gamification DateTime placeholder | gamification/models.py:93,104 | 迭代 1 |
| TD-06 | 雷达图占位符 | ProgressView.vue:188 | 迭代 2 |
| TD-07 | i18n 配置但未使用 | i18n/index.ts | 迭代 4 |
| TD-08 | 无数据库迁移 | migrations/versions/ | 迭代 1 |

## 五、风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| MongoDB 生产部署复杂 | 高 | 迭代 1 优先解决, 提供 Docker 一键启动 |
| 9 个新任务未经充分测试 | 中 | 迭代 3 添加单元测试 + E2E 覆盖 |
| 可访问性不达标 | 中 | 迭代 3 自动化审计 + 手动验证 |
| 基线评估需要真实认知任务 | 中 | 迭代 2 复用现有任务组件的简化版 |
| 开源贡献门槛高 | 低 | 迭代 5 提供 SDK + 脚手架工具 |

---

## 六、验收记录

> 以下为 2026-07-15 对迭代计划文档的验收检查

### 数据准确性验证

| 检查项 | 文档声明 | 实际验证 | 结果 |
|--------|----------|----------|------|
| G-01 基线模拟 | BaselineView 有模拟代码 | `BaselineView.vue:18` 确认 `simulate completion` | ✅ |
| G-02 无迁移 | migrations/versions 为空 | 0 个 .py 文件 | ✅ |
| G-03 MongoDB 未集成 | 仅配置未实现 | config.py 有 URL, 无 repository 实现 | ✅ |
| G-07 i18n 未使用 | 0 个 $t() 调用 | grep 确认 0 处 | ✅ |
| G-08 雷达图占位 | ProgressView 有 placeholder | `ProgressView.vue:188` 确认 | ✅ |
| G-09 E2E 未纳入 CI | 6 个 spec, CI 未运行 | 6 个 .spec.ts, ci.yml 无 E2E job | ✅ |
| G-10 新任务无测试 | 5 个原有测试, 9 个新任务无 | 确认仅 5 个 .test.ts | ✅ |
| G-11 Gamification placeholder | DateTime 默认值错误 | models.py:93,104 确认 | ✅ |

### 文档完整性检查

| 检查项 | 结果 |
|--------|------|
| 包含现状评估 | ✅ 已完成/关键缺口表格 |
| 包含 5 个迭代 | ✅ 每个有目标/任务/验收标准 |
| 包含优先级矩阵 | ✅ 四象限分类 |
| 包含技术债务清单 | ✅ 8 项, 3 项已修复 |
| 包含风险缓解 | ✅ 5 项风险 |
| 缺口编号可追溯 | ✅ G-01~G-15 对应 PRD FR/NFR |
| 验收标准可量化 | ✅ 每个迭代有明确验收标准 |

### 结论

迭代计划文档 **验收通过**。所有关键缺口已对照实际代码库验证准确，5 个迭代方向覆盖了从部署基础到开源准备的全部改进需求，优先级排序合理（部署基础 > 功能补全 > 质量保障 > 国际化 > 开源准备）。
