# 贡献新的训练任务

BrainDaily 采用任务插件架构（架构不变量 AD-4）：每个认知任务在边界上声明式地描述自己的元数据、评分、难度策略、无障碍配置和 telemetry schema，任务运行时据此统一呈现刺激、计时、评分和上报。本文帮助外部贡献者安全地新增一个训练任务。

## 1. 何时可以新增任务

- 覆盖 PRD 中已有的认知域（working_memory / attention_control / processing_speed / delayed_recall），或提出经讨论的新域。
- 不直接复制商业专有训练内容（NFR-15）。
- 默认以 `experimental` 状态进入，不进入稳定日课，直到通过评审。

## 2. 任务元数据契约

每个任务是一个 `TaskMetadata`（`backend/app/domains/tasks/catalog.py`）。必填字段：

| 字段 | 说明 |
| --- | --- |
| `slug` | 唯一 kebab-case 标识，如 `go-no-go`。 |
| `version` | 语义化版本；schema 变更必须升版本（FR-12）。 |
| `domain` | 认知域，必须在 `SUPPORTED_DOMAINS` 内。 |
| `status` | `stable` / `experimental` / `retired`。 |
| `default_minutes` | 1-5 分钟。 |
| `input_modes` | `keyboard` / `touch` / `voice_optional`，至少一项。 |
| `accessibility` | 必须含 `large_targets`；按需 `reduced_motion_safe`、`color_blind_mode`、`audio_optional`。 |
| `scoring_version` | 评分函数版本，如 `gonogo-score-v1`。 |
| `telemetry_schema` | Trial 的 telemetry 契约，如 `trial.reaction.v1` / `trial.sequence.v1` / `trial.recall.v1`。 |
| `description` | 面向用户的中文说明，不得含医疗化结论。 |

后端入口 `validate_task_metadata(catalog)` 会在校验失败时返回具体错误列表；本地与 CI 都应运行该校验。缺少元数据或校验失败的任务**不能进入 Daily Plan**（FR-12）。

## 3. Telemetry schema

Trial 通过 `POST /sessions/{id}/task-runs/{run_id}/trials:batch` 上报，字段：`trial_index`、`stimulus`、`response`、`correct`、`reaction_ms`。

- `trial.reaction.v1`：必须提供 `reaction_ms`（前端用单调时钟测量，NFR-6）。
- `trial.sequence.v1`：序列类任务（如 Schulte），`stimulus` 含位置/序号，`reaction_ms` 可选。
- `trial.recall.v1`：回忆类任务，`stimulus` 含呈现项，`response` 含召回项。

新增 schema 需在 `backend/app/domains/tasks/validation.py` 增加对应校验，并提升任务 `version`。

## 4. 前端任务组件

参考 `frontend/src/features/tasks/StroopTask.vue` 与 `SchulteTask.vue`：

- 纯逻辑放在 `frontend/src/task-runtime/tasks/<slug>.ts`（可注入 RNG/时钟，便于测试）。
- 组件接收 `config`（来自计划的 camelCase 配置），emit `trial: TrialRecord` 与 `complete: TrialRecord[]`。
- 反应时用 `task-runtime/timing.ts` 的单调时钟，**不要**硬编码假数据（NFR-6）。
- 颜色不得作为唯一信息通道（NFR-3），提供符号/文字替代。
- 在 `frontend/src/task-runtime/task-components.ts` 注册组件，否则会渲染占位符。

## 5. 提交前自检

- [ ] `validate_task_metadata` 通过。
- [ ] 纯逻辑有单元测试（确定性 RNG/时钟）。
- [ ] 组件在键盘和触控下都可完成（NFR-2）。
- [ ] 至少一次完整 Session 的端到端验证。
- [ ] 文案不含医疗诊断或疗效承诺。
- [ ] 附带许可证声明（项目主仓为 MIT，NFR-15/16）。

## 6. 开源与商业边界

核心训练、个人趋势、导出与自部署保持开源可用（AD-8）。高级功能通过 feature flag 接入，不得破坏开源 MVP 的可运行性。GPL/AGPL 参考项目不得直接复制进主仓，需隔离或调整协议（NFR-15）。
