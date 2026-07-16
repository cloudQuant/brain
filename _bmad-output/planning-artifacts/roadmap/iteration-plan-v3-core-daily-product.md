---
title: BrainDaily v3 核心日课产品化迭代计划
status: approved-in-implementation
created: 2026-07-16
updated: 2026-07-16
owner: open-source
scope: product-correction-and-hardening
authorizes_code_changes: true
---

# BrainDaily v3 核心日课产品化迭代计划（已确认）

> 用户已于 2026-07-16 确认修订方向并授权开发：保留全部 14 项训练，日计划每天只推荐若干项且不要求当天全部完成；新增训练日历；默认本地安装与启动，本地和 Docker 运行都使用真实 MySQL + MongoDB。

## 1. 结论与迭代方向

BrainDaily 已经具备 FastAPI、Vue 3、MySQL、MongoDB、PWA、14 个训练组件及较多测试，属于“功能面较宽的可运行原型”。但它还没有达到“每日大脑训练产品”的基本可信门槛。

当前首要问题不是继续增加功能，而是核心承诺没有闭环：页面宣称每日 10-15 分钟，实际默认计划包含 14 个任务、任务分钟数合计 46 分钟；基线评估使用固定模拟成绩；Docker 默认使用内存存储；进度页契约不一致并展示未经验证的“脑龄”；浏览器关键路径仅 5/10 通过。

因此 v3 的方向是：

1. 冻结功能扩张，收窄到“今日、训练、趋势、设置”四个核心表面。
2. 保留 14 项完整训练库，先把“每日选做若干项、完成即记录”的真实日课做对，再扩展外围功能。
3. 将“有代码”与“产品可用”分开：只有满足端到端验收和数据持久化的能力才标记为完成。
4. 保持非医疗定位，只报告训练内表现、坚持情况和带数据充足度的个人趋势。

## 2. 产品北极星与边界

### 2.1 核心用户承诺

用户打开产品后，一次点击即可开始当天推荐；14 项训练始终保留并可从训练库自由进入，标准推荐每天轮换 3-4 项，轻量推荐 2-3 项。推荐项不是当日必做清单：完成任意一项即算当天有训练，未完成其余推荐不判失败。中断后当天可恢复，月历能看到每天完成的项目和数量，且账号或服务重启不会丢失记录。

### 2.2 核心闭环

```mermaid
flowchart LR
  A["首次进入或返回"] --> B["可选设置与真实基线"]
  B --> C["14 项训练库中的 2-4 项今日推荐"]
  C --> D["练习轮与正式训练"]
  D --> E["暂停、跳过或完成"]
  E --> F["按已完成项目记录到日历"]
  F --> G["次日轮换推荐与温和召回"]
  G --> C
```

### 2.3 科学与产品表述边界

- 可以表述：任务内表现、个人历史趋势、训练完成情况、难度调整原因。
- 不应表述：脑龄、智商、疾病风险、认知诊断、预防或治疗效果、无依据的跨任务综合能力排名。
- 在没有经过验证的常模、模型版本、置信区间和样本量前，不发布单一“认知年龄”或“综合脑健康分”。
- 研究资料显示，认知训练对已训练任务或相近领域的改善证据相对更强，迁移到日常能力或远距离认知领域的证据有限；产品指标应以坚持和个人任务内趋势为主。

### 2.4 本迭代明确冻结

- 不再新增第 15 项训练；现有 14 项全部保留、全部可训练，并进入跨日轮换覆盖。`stable` / `experimental` 只表示协议成熟度和提示，不再决定是否能进入每日推荐。
- 不推进临床模式、儿童模式、排行榜、强社交、语音训练或付费能力。
- 不把规则系统包装成“AI 教练”或“强化学习”。
- 不上线脑龄。
- 不把只缓存静态资源的 PWA 宣称为“完整离线训练”；离线队列与同步放到核心闭环稳定之后。
- 完整 i18n 不进入本轮 P0；语言切换真正覆盖界面前，先隐藏无效的语言选择器。
- 家庭、正念、情绪、成就、提醒等现有外围能力保留代码，但在通过各自端到端验收前不作为主导航一级能力。

## 3. 当前状态审计

### 3.1 已有基础

| 领域 | 已有能力 | 判断 |
| --- | --- | --- |
| 产品文档 | Brief、PRD、UX、Architecture Spine、路线草案 | 结构完整，但仍为 draft，且已与代码漂移 |
| 核心任务 | N-Back、Stroop、Schulte、Visual Search、Delayed Recall | 有组件、纯逻辑和单测，可作为稳定任务候选 |
| 会话 | 登录用户支持 task-level / trial-level resume | 局部可用，缺少服务端完成状态约束 |
| 数据层 | SQLAlchemy、Alembic、MongoTelemetry | 基础存在，但默认运行路径绕过持久化，新增模型有运行时缺陷 |
| 前端质量 | 35 个 Vitest 文件、163 个测试，生产构建成功 | 单元层较好，未覆盖跨层契约和真实产品闭环 |
| 浏览器测试 | 10 个 Playwright 用例 | 当前仅 5 个通过，尚不能作为发布门禁 |
| 安全基础 | 密码哈希、access/refresh token、认证限流、统一错误结构 | 前端未使用 refresh token，默认密钥校验不完整 |

### 3.2 关键缺口与证据

| ID | 优先级 | 缺口 | 当前证据 | 产品影响 |
| --- | --- | --- | --- | --- |
| V3-G01 | P0 | 每日计划预算失真 | `frontend/src/features/today/plan.ts:13-33` 默认选全部 stable + experimental；后端 `tasks.py:41-60` 同样包含全部任务。实测标准计划 14 项、明细 46 分钟、页面显示 15 分钟；轻量计划 13 项、26 分钟 | 直接破坏“每日 10-15 分钟”核心承诺 |
| V3-G02 | P0 | 基线评估不可用 | `App.vue:22-32` 没有基线入口；`BaselineView.vue:15-27` 提交固定模拟成绩；`baseline/policy.py:25` 读取不存在的 `result.correct`，直接抛出异常 | 无法真实个性化，且会制造虚假认知画像 |
| V3-G03 | P0 | 默认云端数据不持久 | `app/main.py:14-23` 仅 production 使用持久化 Store；`.env.example` 和 Compose 默认 development，因此注册、训练、成就等重启即丢 | “云同步”和长期趋势不可信 |
| V3-G04 | P0 | 数据模型与迁移不安全 | `relational.py` 混用同名 domain/ORM `BaselineProfile` 且引用未定义 `BaselineProfileModel`；v2 migration 的 upgrade 会先 DROP 已有表；运行时又调用 `Base.metadata.create_all` | 持久化路径可能崩溃或丢数据，不能发布 |
| V3-G05 | P0 | 进度 API 契约断裂 | 前端 `api.ts:403-424` 与后端 `scoring.py:178-308` 的 brain age、radar、trend 结构不一致；雷达数据重复 attention domain | 登录用户趋势页可能出现空值或运行时错误 |
| V3-G06 | P0 | 进度指标缺少可信定义 | Brain Health Lite 使用任意公式；趋势实际是“历史前半 vs 后半”，并非 7/30/90 天；脑龄用固定年份和未经验证公式估算 | 容易误导用户，与 PRD/UX 的谨慎表述冲突 |
| V3-G07 | P0 | 会话完整性只靠前端 | 服务端允许不属于计划的任务运行、零试次 task run 完成、未完成计划直接 complete；“提前结束”也会记为任务完成 | 成绩、连胜、完成率和自适应数据会被污染 |
| V3-G08 | P1 | 游客与登录用户形成两套产品 | 两套计划生成器、两套进度算法；游客注册后没有本地历史导入；登录首页仍显示本地进度 | 登录前后体验和数据不连续，逻辑持续漂移 |
| V3-G09 | P1 | 信息架构偏离核心闭环 | 一级导航有 9 项，训练时仍显示完整导航；没有真正使用 Vue Router；手机端把 9 项挤进顶部 | 用户注意力被外围功能分散，刷新后上下文丢失 |
| V3-G10 | P1 | 难度语义不合适 | 难度被标成“小学/中学/高中/大学/研究生”，且手动等级与自适应等级叠加 | 暗示学历或能力评价，增加挫败和解释成本 |
| V3-G11 | P1 | 任务协议尚未产品化 | N-Back 热身试次也计分；Delayed Recall 让用户原地等待且可立即跳过；提前结束按完成处理；服务端只做非空字段校验 | 任务成绩不可稳定比较，日课节奏不自然 |
| V3-G12 | P1 | 提醒、离线、成就等只有表面完成 | 提醒仅保存偏好，无投递；关闭提醒时保存按钮反而禁用；offline sync 只写审计不存 trial；开发模式 streak 永远为 0 | 功能标签与真实能力不符，损害信任 |
| V3-G13 | P1 | i18n 选择器无实际效果 | 设置只写 localStorage，没有更新 i18n locale；大部分界面仍硬编码中文；翻译 JSON 存在重复 key | 英文选项是伪功能 |
| V3-G14 | P0 | 验收门禁失效 | 2026-07-16 实测：后端 105 passed / 1 failed / 1 skipped；E2E 5 passed / 5 failed；Ruff 230 条诊断；Mypy 49 个错误 | “16/16 完成”报告不能代表当前可发布状态 |
| V3-G15 | P1 | 文档和实现无单一事实源 | 前后端各维护任务目录与 DTO；v2 报告称全部完成，后续计划又列大量缺口；规划索引仍停留在 scaffold 阶段 | 后续迭代会继续重复修复和状态争议 |

### 3.3 当前验证基线（2026-07-16）

| 检查 | 结果 | 备注 |
| --- | --- | --- |
| Frontend Vitest | 163/163 通过 | 35 个测试文件 |
| Frontend type-check + build | 通过 | 生产 JS 约 283.52 kB，gzip 约 99.19 kB |
| Backend pytest | 105 通过，1 失败，1 跳过 | 疲劳指数测试依赖硬编码日期；真实 MySQL/Mongo 测试因服务未启动被跳过 |
| Playwright | 5/10 通过 | 日课、云同步、家庭关键路径失败；直接观察到 14 任务和 46 分钟 |
| Ruff | 230 条诊断 | 包含大量配置噪音，也包含未定义 ORM 名称等真实缺陷；需先校准规则再设门禁 |
| Mypy | 49 个错误 / 15 个文件 | 持久化、baseline、telemetry、adaptive policy 集中 |
| 生产依赖审计 | 未得出结论 | npm registry audit endpoint 本次不可用，不能据此宣称无漏洞 |

## 4. 迭代范围与执行顺序

预计按 4 个阶段推进；单人开发约 4-6 周。阶段之间设硬门禁，前一阶段没有全部验收，不进入下一阶段。

### 阶段 A（P0）：可信日课闭环

#### EPIC V3-E1：统一每日计划与核心信息架构

**目标：** 用户每天可从 14 项训练中完成适量项目，并通过日历形成连续、无压力的训练记录。

工作项：

1. 建立唯一 `PlanPolicy` 契约，游客和登录用户共享任务选择、时间预算、轻量模式和难度输入规则。
2. 标准日推荐从全部 14 项中确定性轮换 3-4 项并覆盖至少 2 个认知域；轻量推荐 2-3 项。连续日期的轮换最终覆盖全部训练项。
3. 训练库始终展示全部 14 项，用户可以不受今日推荐限制地单独开始任意一项。
4. 今日推荐不是完成门槛：完成任意一项就记录训练日；剩余项目只显示“未训练”，不显示失败、逾期或断档。
5. `estimated_minutes` 必须等于推荐项分钟之和；任务 trial 数和计时必须经过实测校准。
6. 在趋势页增加月历，按用户本地日期展示训练项目数和项目明细；游客读取本地历史，登录用户读取服务端持久化历史。
7. 主导航收敛为“今日、趋势、设置”，训练进入专注模式；任务库作为今日页次级入口，不占主导航。
8. 接入 Vue Router，支持 `/today`、`/session/:id`、`/progress`、`/settings`，刷新和返回键不丢状态。
9. 难度文案改为“轻松 / 标准 / 挑战”或默认自动调节，不再使用学历层级。

验收标准：

- 全部 14 项均可训练；标准推荐始终为 3-4 项，明细分钟和页面总分钟完全一致且位于 10-15。
- 轻量计划始终为 2-3 项，目标 6-10 分钟，页面不再声称错误时长。
- 前后端对同一日期生成相同轮换范围，连续轮换可覆盖全部 14 项。
- 完成任意一项即在当天日历留下记录；不要求完成全部推荐项，页面不出现当日失败状态。
- 320px 宽度下核心导航无需两行九宫格；训练过程中不显示分散注意力的全量导航。
- Playwright 覆盖游客和登录用户的标准/轻量计划预算，全部通过。

#### EPIC V3-E2：真实且可跳过的首次体验与基线

**目标：** 新用户可在低压力条件下开始，基线只由真实任务产生。

工作项：

1. 设计首次体验：游客可“直接试一次”，也可选择 5-8 分钟基线；不强制注册。
2. 基线复用稳定任务的短版 protocol，而不是提交固定常量。
3. 修复 Baseline domain model、policy、API、ORM 模型命名和持久化链路。
4. 基线结果只设置起始难度，显示任务、版本、样本量和数据不足状态。
5. 用户可跳过、暂停或重新评估；基线不显示医学或年龄结论。
6. 游客完成首次日课后再提供注册与本地历史导入，不在训练前制造账号阻力。

验收标准：

- 代码中不存在用于生产流程的固定 baseline accuracy/reaction time。
- 基线时间目标与 PRD 一致为 5-8 分钟，并覆盖至少 3 个 domain。
- baseline API 使用真实 DTO，InMemory 与 PersistentStore 契约测试一致。
- 用户跳过基线后仍可用保守难度完成日课。
- 端到端覆盖“游客直接训练”和“注册用户完成真实基线”两条路径。

### 阶段 B（P0）：数据、契约与反馈可信

#### EPIC V3-E3：持久化、迁移和会话状态机

**目标：** 训练记录在真实数据库中可恢复、可校验、可删除。

工作项：

1. 用显式配置选择 `memory` 或 `persistent` store；test 默认 memory，`start_app.sh dev` 与 Docker 默认 MySQL + MongoDB，production 禁止静默回退。
2. 合并重复 ORM 模型和 SQLAlchemy Base；domain dataclass 与 ORM model 使用明确命名，消除同名覆盖。
3. 修复 v2 migration：upgrade 不得删除已有业务表；建立从前一 revision 升级、空库创建、重复启动、downgrade/restore 的测试。
4. production 不再依赖 `Base.metadata.create_all` 绕过 Alembic。
5. 把 Session / TaskRun 状态定义为显式状态机：ready、active、interrupted、completed、skipped、abandoned。
6. 服务端验证 task 属于 daily plan、trial 数满足 protocol、所有必需 task run 已结束后才能完成 session。
7. trial batch 使用幂等键或 `(task_run_id, trial_index)` 唯一约束；离线同步未实现前隐藏入口，不再返回虚假的 accepted。
8. 前端接入 refresh token rotation、401 单次刷新重放和真正的 server logout；游客注册时可幂等导入本地历史。
9. 增加跨库 repair/outbox 最小实现，至少能检测 Mongo session 已完成但 MySQL summary 缺失。
10. 非开发环境拒绝所有已知示例密钥，明确可信代理和真实客户端 IP 规则，避免限流被反向代理地址绕过或误伤。

验收标准：

- 本机 `start_app.sh dev` 必须先探测/尝试启动本地 MySQL 与 MongoDB，执行迁移与初始化后再启动应用；不以 Docker 作为默认安装前提。
- 本地或 Docker 中注册并完成训练后，重启 backend、frontend、MySQL、MongoDB，重新登录仍能看到同一记录。
- `docker compose down`（不带 `-v`）后重启，数据仍保留。
- migration 测试证明 upgrade 不含业务表 `DROP TABLE`，重复部署不会丢数据。
- 零试次、计划外任务、部分完成 session、重复 trial 均被服务端拒绝并返回稳定 error code。
- access token 过期后用户无需重新登录；refresh token 撤销后不能继续刷新。
- 删除账号后 MySQL 与 MongoDB 可识别数据均删除，审计日志不保留敏感 payload。
- production 使用示例密钥时启动失败；限流键在代理部署下仍能区分真实客户端。

#### EPIC V3-E4：单一契约与可信进度

**目标：** 页面展示的数据与后端实际返回完全一致，并且用户理解数据限制。

工作项：

1. 以 FastAPI OpenAPI 为接口事实源，生成或校验 TypeScript DTO；CI 加入 contract drift gate。
2. 任务目录只保留一个事实源，通过 API/构建产物供前端消费；slug、版本、状态、scoring schema 不再双写。
3. 删除 brain age API、DTO、页面和翻译；在经过独立验证前不保留隐藏入口。
4. 将 Brain Health Lite 拆为可解释分项：日课完成、任务内表现、近期一致性；若保留综合分，必须有公式版本、0-100 边界、缺失值规则和说明，不混入未经同意的 wellbeing 数据。
5. 趋势按真实 7/30/90 日窗口计算，并区分“数据不足、稳定、上升、波动”；至少 3 次有效 session 才显示方向。
6. 任务成绩按 `task_slug + task_version + config/difficulty` 比较；不同任务的 raw accuracy 不直接合成能力排名。
7. 修复 domain 去重、分页、时区和 locale；展示样本量、版本和最近更新时间。

验收标准：

- 前端 DTO 与 OpenAPI schema 自动比较为零差异。
- progress/radar/trend 在空数据、1 次、3 次、跨版本和跨时区数据下都有契约测试。
- 页面不出现 brain age、同龄排名、疾病风险或没有依据的“改善/下降”。
- 每一个趋势值都能追溯到 session、task version、样本量和时间窗口。
- 登录与游客使用同一组指标定义；仅数据来源不同。

### 阶段 C（P1）：训练质量与坚持机制

#### EPIC V3-E5：十四项训练的 protocol 产品化

**目标：** 14 项训练全部可用，并按成熟度逐项达到成绩可重复、可解释、可访问。

工作项：

1. 为全部 14 项建立统一 protocol：练习轮、正式轮、刺激时序、输入、完成条件、跳过条件、评分版本和无障碍替代；先修复高频任务，但不删除或冻结其余项目。
2. N-Back 热身阶段不计入正确率；记录 target / non-target 比例和漏报/误报，而不只记录总体 accuracy。
3. Stroop 分开 congruent / incongruent 指标；不得把符号答案直接暴露为无认知冲突的捷径。
4. Schulte 区分正确点击、错误点击和完成时长，保证手机格子可用且键盘顺序明确。
5. Visual Search 校准 display duration、distractor 数量和超时；记录设备/可见性异常，后台切换不计为有效反应时。
6. Delayed Recall 拆成“学习”和“召回”两个 Session phase，中间穿插其他任务，不让用户原地等待 3 分钟；评分使用命中、漏记、误选，而不是全有或全无。
7. “提前结束”记录为 partial/skipped，不计作完整任务，也不触发正向 streak 或升难度。
8. 服务端对可重算任务重新计算 correct/score；不能重算的任务至少严格验证 schema、范围和 protocol version。
9. 9 个 experimental 任务建立晋级清单：protocol、单测、键盘/触控、a11y、计时、E2E、产品评审全部通过后才可标记 stable；在此之前仍可训练，但显示“实验任务”提示且不与成熟任务直接比较。

验收标准：

- 每个 stable 任务至少覆盖练习、正常完成、错误、超时、跳过、暂停恢复和 reduced-motion。
- 所有正式 reaction time 使用 monotonic clock；页面隐藏或恢复有明确处理。
- 相同 seed/config 的刺激与评分可复现。
- 任务版本或评分版本变化时，历史趋势不错误拼接。
- 14 项均可从训练库启动；每项至少有完成路径测试，成熟任务另需任务级 E2E 和键盘路径全部通过。

#### EPIC V3-E6：温和坚持闭环与真实提醒

**目标：** 帮助用户次日回来，但不制造焦虑或虚假奖励。

工作项：

1. 完成页只展示三件事：今日完成、训练域、明日调整及原因。
2. streak 按用户时区计算，允许展示“本周完成 X/7”，不使用威胁性断连文案。
3. 修复开发/持久化两种 Store 的 streak 一致性，成就必须由真实完成事件触发。
4. 提醒设置必须能真正启用和关闭；没有有效 Web Push subscription 时明确显示“仅保存偏好，尚未开启系统通知”。
5. 若实现 Web Push，加入显式授权、时区、每日最多一次、连续忽略 7 天降频、退订和投递状态。
6. 建立最小产品事件：plan_viewed、plan_started、task_started、task_skipped、plan_completed、plan_resumed、reminder_opt_in；不记录原始刺激或敏感自评文本。
7. 先建立真实基线，再评估 D1、D7、D30 和任务流失点；不以增加训练时长作为成功指标。

验收标准：

- 关闭提醒后偏好立即保存，且不会再投递。
- 每个用户每自然日最多一条提醒，跨时区和夏令时有测试。
- streak 在 memory/persistent 环境结果一致，重启不归零。
- 完成页能回答“今天练了什么”和“明天为何变化”，不展示未经验证的能力结论。
- 产品事件可计算开始率、完成率、恢复率和各任务流失率，并通过隐私清单审查。

### 阶段 D（P1）：发布门禁与开源可维护性

#### EPIC V3-E7：测试、可访问性、性能与文档

**目标：** 把当前“测试很多”升级成“发布风险真正受控”。

工作项：

1. 修复日期依赖测试，向 fatigue/trend/streak policy 注入 clock；测试不得随自然日期失效。
2. CI 增加 Ruff、Mypy、migration、MySQL/Mongo integration、Playwright 和 OpenAPI contract job。
3. 先校准 Ruff 规则：对中文文案和 FastAPI `Depends` 等合法模式配置例外，再要求高信号规则零错误。
4. release profile 中真实 MySQL/Mongo 测试不得 skip；测试数据使用独立数据库并自动清理。
5. 用 axe-core 覆盖关键页面，手工验证键盘、焦点、屏幕阅读器、200% 缩放、320px reflow、色觉替代、减少动画和限时任务低压力模式。
6. 以真实移动设备或浏览器性能数据验证首屏可交互目标；路由和非核心视图懒加载。
7. 修复 README 中 pytest 工作目录，统一 Anaconda 命令；补齐部署、备份恢复、数据模型、任务 protocol 和产品声明规范。
8. 更新 BMAD PRD、UX、Architecture、epics/stories 和 readiness report，使 v3 成为新的事实源。

验收标准：

- Backend pytest 0 failed；release profile 的真实持久化测试 0 skipped。
- Frontend Vitest、type-check、build 全绿；Playwright 关键路径 100% 通过且无 flaky retry 才通过的用例。
- Ruff/Mypy/contract/migration/a11y 均成为必需 CI gate。
- WCAG 2.2 AA 自动检查无严重问题，并完成手工验收清单。
- 新环境按 README 从零启动、迁移、训练、重启、导出、删除均成功。

## 5. 优先级与依赖

| 顺序 | Epic | 依赖 | 允许并行 | 阶段出口 |
| --- | --- | --- | --- | --- |
| 1 | V3-E1 统一日课 | 无 | 可与 E2 的 UX 设计并行 | 计划预算和导航 E2E 全绿 |
| 2 | V3-E2 真实基线 | E1 的 task protocol 边界 | 可与 E3 的模型清理部分并行 | 真实 baseline E2E 全绿 |
| 3 | V3-E3 持久化与状态机 | E1 计划契约 | 不与 migration 大改并行发布 | 重启恢复与数据安全门禁全绿 |
| 4 | V3-E4 契约与趋势 | E3 的事实源稳定 | 可与 E5 的纯任务逻辑并行 | OpenAPI/趋势契约全绿 |
| 5 | V3-E5 稳定任务 | E1、E3 | 五个任务可分批并行 | 五个任务 promotion checklist 全绿 |
| 6 | V3-E6 坚持机制 | E3、E4 | 提醒与事件可并行 | 可真实计算核心漏斗 |
| 7 | V3-E7 发布门禁 | 贯穿所有 Epic | 持续进行，最终收口 | 所有 release gate 全绿 |

## 6. 总体验收门禁

只有以下门禁全部满足，v3 才能标记完成：

### Gate A：核心产品

- 14 项训练全部保留并可单独开始；标准日推荐 3-4 项、10-15 分钟，轻量日推荐 2-3 项、6-10 分钟。
- 首次进入、游客训练、注册导入、暂停恢复、完成反馈均可用。
- 推荐项无需当天全部完成；完成任意项目即记录到月历，不产生“未完成日课”的失败标签。

### Gate B：数据可信

- `start_app.sh dev` 本地优先并使用本机真实 MySQL + MongoDB；Docker 模式也使用真实 MySQL + MongoDB，重启和容器重建不丢数据。
- session 完整性由服务端保证，跳过/中断/完成语义可区分。
- migration 无破坏性 upgrade，导出和删除可验证。

### Gate C：反馈安全

- 不显示脑龄、疾病风险、智商或同龄排名。
- 趋势带时间窗口、任务/评分版本、样本量和数据不足状态。
- 难度调整可解释、可回放，不使用学历标签。

### Gate D：工程质量

- Backend、Frontend、E2E、contract、migration、persistent integration、a11y 全绿。
- 不允许用“单元测试通过”代替端到端验收。
- 不允许 release profile 跳过真实数据库测试。

### Gate E：产品可测量

- 能计算 plan start rate、plan completion rate、median completion time、resume rate、task drop-off、D1/D7/D30。
- 在样本量不足前只建立基线，不用任意百分比宣称改进。
- PRD 原有 D7 > 35%、D30 > 18% 保留为产品假设目标，而不是当前工程完成条件。

## 7. 建议验收命令与场景

```bash
# Backend（必须从 backend 目录运行）
cd backend
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m pytest tests -q

# Frontend
cd frontend
npm ci
npm test
npm run build
npm run test:e2e

# 默认本地持久化验收
./start_app.sh dev

# 显式 Docker 持久化验收
./start_app.sh docker
# 注册 -> 完成训练 -> 重启 backend -> 重新登录 -> 查看同一历史
docker compose restart backend
```

还必须执行以下人工场景：

1. 320px 手机宽度、200% 缩放、键盘-only、reduced-motion。
2. 网络中断发生在 task trial 提交前、提交中和提交后。
3. access token 过期、refresh rotation、logout、账号删除。
4. 服务重启、数据库短暂不可用、Mongo summary repair。
5. 本地游客完成一部分后注册并导入，重复操作不产生双份成绩。

## 8. PRD / Architecture 追踪

| Gap | 需求 / 规则 | 对应 Epic |
| --- | --- | --- |
| V3-G01、G08、G09 | FR-1、FR-4、FR-5、FR-16；UX Daily Routine | E1、E2 |
| V3-G02 | FR-3 | E2 |
| V3-G03、G04、G07 | FR-6、FR-20、FR-22；AD-1、AD-2、AD-3 | E3 |
| V3-G05、G06、G15 | FR-14、FR-17；AD-6、AD-7 | E4、E7 |
| V3-G10、G11 | FR-7..FR-13、FR-15；AD-4、AD-5 | E5 |
| V3-G12 | FR-18；PWA/open-source boundary | E6 |
| V3-G13 | NFR locale/error-copy conventions | E7 或后续专门 i18n 迭代 |
| V3-G14 | NFR-1..NFR-16、Release Gates | E7 |

## 9. BMAD 当前阶段与实施流程

根据本地 `_bmad/_config/bmad-help.csv` 和现有产物：

- `[CB] Create Brief`（`bmad-product-brief`）：已有 draft。
- `[PRD] Create/Edit/Review PRD`（`bmad-prd`）：已有 draft，但需要按 v3 校正。
- `[CU] Create UX`（`bmad-ux`）：已有 draft，但需要收敛信息架构和核心流。
- `[CA] Architecture`（`bmad-architecture`）：已有 draft，但需修正持久化、契约和迁移事实。
- `[CE] Create Epics and Stories`（`bmad-create-epics-and-stories`）：正式产物缺失，属于下一 required step。
- `[IR] Check Implementation Readiness`（`bmad-check-implementation-readiness`）：缺失，必须在开发前完成。

用户已确认本次课程校正。当前批次直接实现“14 项轮换日推荐 + 训练日历 + 本地优先真实数据库”切片；其余 v3 范围继续按以下 BMAD 顺序拆分：

1. 已完成：`[CC] Correct Course` — `bmad-correct-course`，变更提案见同目录 `sprint-change-proposal-2026-07-16.md`。
2. 必需：`[CE] Create Epics and Stories` — `bmad-create-epics-and-stories`，把 V3-E1..E7 拆成可开发故事。
3. 必需：`[IR] Check Implementation Readiness` — `bmad-check-implementation-readiness`，验证 PRD、UX、Architecture、Stories 对齐。
4. 必需：`[SP] Sprint Planning` — `bmad-sprint-planning`，生成实施顺序后才开始改代码。

## 10. 参考依据

### 项目内依据

- `_bmad-output/planning-artifacts/briefs/brief-brain-2026-07-01/brief.md`
- `_bmad-output/planning-artifacts/prds/prd-brain-2026-07-01/prd.md`
- `_bmad-output/planning-artifacts/ux-designs/ux-brain-2026-07-01/EXPERIENCE.md`
- `_bmad-output/planning-artifacts/architecture/architecture-brain-2026-07-01/ARCHITECTURE-SPINE.md`
- `iteration-plan-v2.md` 与 `iteration-plan-v2-implementation-report.md`
- `docs/iteration-plan.md`

### 外部依据

- WHO, *Risk reduction of cognitive decline and dementia: guidelines, second edition* (2026): https://www.who.int/publications/i/item/9789240123557
- AHRQ/NCBI, *Interventions to Prevent Age-Related Cognitive Decline...*：训练域内改善证据强于跨域和日常能力迁移：https://www.ncbi.nlm.nih.gov/books/NBK442425/
- Simons et al., *Do “Brain-Training” Programs Work?*：https://pubmed.ncbi.nlm.nih.gov/27697851/
- W3C, WCAG 2.2：https://www.w3.org/TR/WCAG22/

## 11. 用户确认记录

2026-07-16 用户明确要求并授权：

1. 14 项训练全部保留并需要做成可训练产品，不采用“只做 5 项、冻结 9 项”的方案。
2. 增加训练日历；每天训练几项即可，不要求一天完成全部项目。
3. 默认先尝试本地安装；`start_app.sh dev` 使用本地真实数据库，Docker 模式也使用真实数据库。
4. 按上述修订直接进入开发；本批范围和验收步骤见 `implementation-plan-v3-calendar-local-first.md`。
