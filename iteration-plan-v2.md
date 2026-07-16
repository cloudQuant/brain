# BrainDaily 功能迭代计划 v2.0

> 基于竞品调研（Lumosity / Peak / Elevate / CogniFit / BrainHQ / Happify / Ten Percent Happier 等），为 BrainDaily 规划的 16 项新功能详细设计方案。所有设计严格遵循现有架构原则：
> - **AD-1**: MySQL 拥有关系型业务事实（用户、计划、摘要、难度快照）
> - **AD-2**: MongoDB 拥有高容量遥测数据（会话、任务运行、试验）
> - **AD-3**: 禁止跨库分布式事务
> - **Hexagonal Architecture**: 所有新功能通过 Store/Telemetry 协议边界接入
> - **Modular Monolith**: 新功能作为独立 domain 模块注册

---

## EPIC-1: 认知能力基线评估 (Baseline Assessment)

**来源**: Lumosity（Fit Test）、CogniFit（CAB 认知评估）、Peak（初始目标设定）

### 问题陈述
当前用户首次登录直接进入训练，没有对其认知能力的初步评估。竞品均提供初始基线测试，用于生成个性化训练计划和后续对比。

### 设计方案

#### 1.1 领域模型扩展

```
# backend/app/domains/baseline/models.py
@dataclass(frozen=True)
class BaselineTaskResult:
    task_slug: str
    accuracy: float          # 0.0 - 1.0
    median_reaction_ms: int | None
    total_trials: int
    completed: bool

@dataclass(frozen=True)
class BaselineProfile:
    user_id: str
    assessed_at: datetime
    domain_scores: dict[str, float]  # domain -> composite score 0-100
    baseline_status: str  # "complete" | "partial" | "expired"
    recommended_level: dict[str, int]  # task_slug -> recommended starting level
    self_report: dict[str, object]
    disclaimer: str = "这不是医疗诊断，仅用于个性化起始难度。"
```

#### 1.2 协议扩展（Store + Telemetry）

```python
# backend/app/domains/training/store.py — 追加方法
def run_baseline_assessment(
    self, *, user_id: str, results: list[BaselineTaskResult]
) -> BaselineProfile: ...

def get_baseline_profile(self, user_id: str) -> BaselineProfile | None: ...

# backend/app/domains/training/telemetry.py — 追加方法
def record_baseline_event(
    self, *, user_id: str, task_slug: str, accuracy: float, reaction_ms: int | None
) -> None: ...
```

#### 1.3 数据存储

| 存储 | 表/集合 | 用途 |
|------|---------|------|
| MySQL `user_profiles` | `baseline_status` 字段（已有） | 标记基线完成状态 |
| MySQL | 新建 `baseline_profiles` 表 | 存储基线结果快照 |
| MongoDB `sessions` | 新增 `event_type: "baseline_trial"` 文档 | 存储基线试验遥测 |

**新建 MySQL 表**:
```sql
CREATE TABLE baseline_profiles (
    id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL UNIQUE,
    assessed_at DATETIME(6) NOT NULL,
    domain_scores JSON NOT NULL,
    baseline_status VARCHAR(32) NOT NULL DEFAULT 'complete',
    recommended_level JSON NOT NULL DEFAULT '{}',
    self_report JSON NOT NULL DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_baseline_profiles_user (user_id)
);
```

#### 1.4 API 路由

```python
# backend/app/api/v1/routes.py — 新增端点
@router.post("/baseline/start", status_code=201)
def start_baseline(user: UserRecord = Depends(current_user)):
    """返回本次基线评估的任务列表和配置。"""

@router.post("/baseline/results")
def submit_baseline_results(
    payload: BaselineResultsRequest,
    user: UserRecord = Depends(current_user),
):
    """提交基线测试结果，生成 BaselineProfile。"""

@router.get("/baseline/profile")
def get_baseline_profile(user: UserRecord = Depends(current_user)):
    """获取用户的基线档案。"""
```

#### 1.5 前端组件

```
frontend/src/features/baseline/
├── BaselineOnboarding.vue      # 基线引导页（解释目的、免责声明）
├── BaselineTaskRunner.vue      # 通用基线任务执行器
├── BaselineProgress.vue        # 进度条 + 已完成任务计数
├── BaselineResults.vue         # 基线完成后的认知画像展示
└── useBaselineStore.ts         # Pinia store（状态管理）
```

#### 1.6 与现有架构集成点

- **DailyPlanPolicy**: `generate()` 方法读取 `recommended_level` 替代默认 level=2
- **DifficultyPolicy**: 基线完成后初始化所有任务的 difficulty snapshot
- **Alembic**: 新建 migration 文件创建 `baseline_profiles` 表

#### 1.7 验收标准

- [ ] 新用户首次登录后自动跳转基线引导页
- [ ] 基线包含 5-8 个短任务（每任务 5-10 分钟）
- [ ] 基线结果生成 domain_scores 和 recommended_level
- [ ] 后续 DailyPlanPolicy 使用基线推荐级别
- [ ] 基线结果可在进度页面查看
- [ ] 基线数据可随数据导出一起导出

---

## EPIC-2: 游戏化激励系统

**来源**: Peak（徽章/连胜/成就）、Lumosity（每日挑战）、Duolingo（连胜机制）

### 问题陈述
当前没有任何激励用户持续训练的机制。竞品普遍使用 Streak、徽章、成就来维持日活。

### 设计方案

#### 2.1 领域模型

```python
# backend/app/domains/gamification/models.py
@dataclass(frozen=True)
class AchievementDefinition:
    id: str                    # 如 "streak_7", "first_session"
    title: str                 # "连续 7 天"
    description: str           # "连续训练 7 天"
    category: str              # "streak" | "milestone" | "social" | "exploration"
    icon: str                  # emoji 或图标名
    criteria: dict[str, object] # 解锁条件
    sort_order: int

@dataclass(frozen=True)
class UserAchievement:
    user_id: str
    achievement_id: str
    unlocked_at: datetime
    metadata: dict[str, object] = field(default_factory=dict)

@dataclass(frozen=True)
class StreakInfo:
    user_id: str
    current_streak: int
    longest_streak: int
    last_training_date: str    # YYYY-MM-DD
    streak_freeze_count: int   # 冻结卡数量
```

#### 2.2 徽章定义（种子数据）

```python
# backend/app/infrastructure/mysql/seeds.py — 追加
ACHIEVEMENT_DEFINITIONS = (
    AchievementDefinition("first_session", "初次尝试", "完成第一次训练", "milestone", "🎯", {"sessions": 1}, 1),
    AchievementDefinition("streak_3", "三日连训", "连续训练 3 天", "streak", "🔥", {"streak_days": 3}, 2),
    AchievementDefinition("streak_7", "一周达人", "连续训练 7 天", "streak", "🏆", {"streak_days": 7}, 3),
    AchievementDefinition("streak_30", "月度冠军", "连续训练 30 天", "streak", "👑", {"streak_days": 30}, 4),
    AchievementDefinition("session_10", "十分耕耘", "累计完成 10 次训练", "milestone", "💪", {"sessions": 10}, 5),
    AchievementDefinition("session_100", "百分成就", "累计完成 100 次训练", "milestone", "⭐", {"sessions": 100}, 6),
    AchievementDefinition("all_domains", "全面发展", "完成所有认知域的训练", "exploration", "🌈", {"domains": 5}, 7),
    AchievementDefinition("perfect_score", "完美表现", "单次训练准确率 100%", "milestone", "✨", {"perfect_session": True}, 8),
    AchievementDefinition("early_bird", "晨练达人", "连续 5 天在 8 点前训练", "habit", "🌅", {"early_morning_streak": 5}, 9),
    AchievementDefinition("night_owl", "夜猫子", "在午夜后完成训练", "habit", "🦉", {"late_night_session": True}, 10),
)
```

#### 2.3 数据存储

| 存储 | 表 | 用途 |
|------|----|------|
| MySQL `achievement_definitions` | 徽章定义（只读种子） | 全局配置 |
| MySQL `user_achievements` | 用户已解锁徽章 | 用户进度 |
| MongoDB `events`（新集合） | Streak 事件 | 训练日期追踪 |

```sql
CREATE TABLE achievement_definitions (
    id VARCHAR(64) PRIMARY KEY,
    title VARCHAR(120) NOT NULL,
    description TEXT NOT NULL,
    category VARCHAR(32) NOT NULL,
    icon VARCHAR(16) NOT NULL,
    criteria JSON NOT NULL,
    sort_order INT NOT NULL
);

CREATE TABLE user_achievements (
    id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    achievement_id VARCHAR(64) NOT NULL,
    unlocked_at DATETIME(6) NOT NULL,
    metadata JSON NOT NULL DEFAULT '{}',
    UNIQUE KEY uq_user_achievement (user_id, achievement_id),
    INDEX ix_user_achievements_unlocked (user_id, unlocked_at)
);
```

#### 2.4 核心逻辑 — Streak 计算引擎

```python
# backend/app/domains/gamification/streak_engine.py
class StreakEngine:
    """计算和维护用户训练连胜。"""

    def __init__(self, telemetry: Telemetry):
        self._telemetry = telemetry

    def calculate_streak(self, user_id: str) -> StreakInfo:
        """从 MongoDB 会话记录计算当前连胜和最长期。"""
        sessions = self._telemetry.completed_sessions_for_user(user_id)
        if not sessions:
            return StreakInfo(user_id, 0, 0, "", 0)

        # 按日期分组
        dates = sorted(set(
            s.completed_at.date().isoformat()
            for s in sessions if s.completed_at
        ))
        if not dates:
            return StreakInfo(user_id, 0, 0, "", 0)

        # 计算连续天数
        current = self._compute_current_streak(dates)
        longest = self._compute_longest_streak(dates)
        return StreakInfo(
            user_id=user_id,
            current_streak=current,
            longest_streak=longest,
            last_training_date=dates[-1],
            streak_freeze_count=0,  # 预留
        )

    def check_and_unlock(self, user_id: str, streak: StreakInfo) -> list[AchievementDefinition]:
        """检查并解锁符合条件的徽章。"""
        unlocked = []
        for definition in ACHIEVEMENT_DEFINITIONS:
            if self._meets_criteria(definition, streak):
                unlocked.append(definition)
        return unlocked
```

#### 2.5 API 路由

```python
@router.get("/gamification/achievements")
def list_achievements(user: UserRecord = Depends(current_user)):
    """列出所有可用徽章及用户解锁状态。"""

@router.get("/gamification/streak")
def get_streak(user: UserRecord = Depends(current_user)):
    """获取用户当前连胜信息。"""

@router.get("/gamification/notifications")
def get_pending_notifications(user: UserRecord = Depends(current_user)):
    """获取待处理的解锁通知（新徽章/里程碑）。"""
```

#### 2.6 前端组件

```
frontend/src/features/gamification/
├── AchievementCard.vue       # 单个徽章卡片（已解锁/未解锁状态）
├── AchievementGrid.vue       # 徽章网格展示
├── StreakCounter.vue         # 连胜计数器（顶部导航栏嵌入）
├── UnlockNotification.vue    # 解锁通知弹窗
├── useGamificationStore.ts   # Pinia store
└── achievement-types.ts      # TypeScript 类型定义
```

#### 2.7 集成点

- **Session 完成回调**: `complete_session` 后触发 StreakEngine 重新计算
- **DailyPlanPolicy**: 连胜数据可作为用户活跃度信号
- **数据导出**: 徽章数据包含在 export 中

#### 2.8 验收标准

- [ ] 完成首次训练后解锁 "初次尝试" 徽章
- [ ] 连续训练自动递增 Streak 计数
- [ ] Streak 数据在首页顶部可见
- [ ] 解锁新徽章时有视觉通知
- [ ] 徽章页面展示所有徽章及进度
- [ ] 徽章数据可导出

---

## EPIC-3: 每日训练提醒与推送

**来源**: Lumosity（自定义提醒）、Peak（Daily Workout 推送）、Ten Percent Happier（冥想提醒）

### 设计方案

#### 3.1 后端 — 定时任务

```python
# backend/app/domains/reminders/models.py
@dataclass(frozen=True)
class ReminderPreference:
    user_id: str
    enabled: bool
    preferred_time: str          # "HH:MM" 24h format
    timezone: str                # IANA timezone, e.g. "Asia/Shanghai"
    days_of_week: list[int]      # 0=Monday .. 6=Sunday
    message_template: str        # 自定义提醒文案
    sound_enabled: bool = True

# backend/app/domains/reminders/service.py
class ReminderScheduler:
    """基于 APScheduler 的每日提醒调度器。"""

    def __init__(self, store: Store):
        self._store = store
        self._scheduler = AsyncIOScheduler()

    def start(self):
        """启动调度器，加载所有启用的提醒。"""
        self._scheduler.add_job(
            self._dispatch_reminders,
            trigger='cron', hour=0, minute=1  # 每分钟检查一次
        )
        self._scheduler.start()

    def _dispatch_reminders(self):
        """检查当前时间，向符合条件的用户发送提醒。"""
        now = datetime.now()
        # 获取所有当天需要提醒的用户
        users = self._store.list_users_with_reminder(now)
        for user in users:
            self._send_notification(user)
```

#### 3.2 推送通道

| 通道 | 实现方式 | 优先级 |
|------|---------|--------|
| 浏览器推送 | Web Push API + Service Worker | 主通道 |
| 邮件提醒 | SMTP 异步发送 | 备选 |
| 站内通知 | MongoDB `notifications` 集合 | 兜底 |

#### 3.3 数据存储

```sql
-- MySQL
CREATE TABLE reminder_preferences (
    user_id VARCHAR(64) PRIMARY KEY,
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    preferred_time TIME NOT NULL,
    timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
    days_of_week JSON NOT NULL DEFAULT '[1,2,3,4,5,6,7]',
    message_template VARCHAR(255) NOT NULL DEFAULT '该训练大脑啦！💪',
    sound_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
```

#### 3.4 API 路由

```python
@router.get("/reminders/preference")
def get_reminder_preference(user: UserRecord = Depends(current_user)): ...

@router.put("/reminders/preference")
def update_reminder_preference(
    payload: ReminderPreferenceRequest,
    user: UserRecord = Depends(current_user)
): ...

@router.post("/reminders/subscribe")
def subscribe_push_notifications(user: UserRecord = Depends(current_user)):
    """注册 Web Push 订阅。"""
```

#### 3.5 前端组件

```
frontend/src/features/reminders/
├── ReminderSettings.vue       # 提醒设置表单
├── PushSubscriptionManager.ts # Web Push 订阅管理
└── useReminderStore.ts        # Pinia store
```

#### 3.6 验收标准

- [ ] 用户可设置每日提醒时间和日期
- [ ] 到达提醒时间发送浏览器推送
- [ ] 点击推送直接跳转到训练页面
- [ ] 支持关闭提醒
- [ ] 邮件提醒作为降级方案

---

## EPIC-4: 可视化进度仪表盘增强

**来源**: Lumosity Insights、Peak 性能图表、Moadly Brain Age

### 设计方案

#### 4.1 新增指标

```python
# backend/app/domains/training/scoring.py — 新增函数

def compute_brain_age(
    sessions: list[SessionRecord],
    birth_year: int,
    catalog: tuple[TaskMetadata, ...],
) -> dict[str, object]:
    """
    基于表现推算认知年龄。
    原理：将用户综合得分映射到人口统计学基准曲线。
    返回 { "estimated_age": int, "actual_age": int, "difference": int }
    """
    # 简化算法：综合准确率 + 反应时 → 百分位 → 映射到年龄分布
    ...

def compute_radar_chart_data(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
) -> list[dict[str, object]]:
    """生成雷达图数据：每个认知域的最近 30 天平均分。"""
    ...

def compute_trend_analysis(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
) -> dict[str, object]:
    """
    趋势分析：周/月/季度的改善或下降趋势。
    返回 { "weekly_trend": "improving" | "declining" | "stable",
           "monthly_trend": ...,
           "best_domain": "...",
           "weakest_domain": "..." }
    """
    ...
```

#### 4.2 新增 API 端点

```python
@router.get("/progress/brain-age")
def get_brain_age(user: UserRecord = Depends(current_user)):
    """获取用户的认知年龄评估。"""

@router.get("/progress/radar")
def get_radar_data(user: UserRecord = Depends(current_user)):
    """获取雷达图数据。"""

@router.get("/progress/trends")
def get_trend_analysis(user: UserRecord = Depends(current_user)):
    """获取趋势分析。"""
```

#### 4.3 前端组件

```
frontend/src/features/dashboard/
├── ProgressDashboard.vue       # 仪表盘主容器
├── RadarChart.vue              # 雷达图（使用 Chart.js / ECharts）
├── BrainAgeDisplay.vue         # 认知年龄展示
├── TrendChart.vue              # 趋势折线图
├── PersonalBests.vue           # 个人最佳记录
├── useProgressStore.ts         # 聚合所有进度数据
└── progress-types.ts           # TypeScript 类型
```

#### 4.4 验收标准

- [ ] 雷达图展示 5 个认知域的最新得分
- [ ] Brain Age 指标准确反映认知表现
- [ ] 趋势图支持周/月/年切换
- [ ] 个人最佳记录可浏览
- [ ] 所有图表响应式适配

---

## EPIC-5: 离线模式支持

**来源**: Lumosity、NeuralSpark、大多数 PWA 脑力训练应用

### 设计方案

#### 5.1 Service Worker 扩展

```typescript
// frontend/src/pwa/offline-handler.ts
import { Workbox } from 'workbox-window';

export function registerOfflineHandler() {
  const wb = new Workbox('/sw.js');

  // 预缓存任务资源
  wb.addEventListener('installed', (event) => {
    // 预缓存当前可用的任务列表和 UI 资源
    caches.open('braindaily-offline-v1').then((cache) => {
      cache.addAll([
        '/api/v1/tasks',
        '/features/task-runtime/',
      ]);
    });
  });

  // 离线队列：训练数据暂存 IndexedDB，联网后同步
  wb.addEventListener('cached', (event) => {
    // 网络恢复后触发同步
    if ('sync' in registration) {
      registration.sync.register('sync-trial-data');
    }
  });

  wb.register();
}
```

#### 5.2 本地存储层

```typescript
// frontend/src/shared/offline-store.ts
interface OfflineTrial {
  id: string;
  session_id: string | null;  // null = 尚未分配
  task_slug: string;
  task_version: string;
  trials: TrialDto[];
  synced: boolean;
  created_at: string;
}

class OfflineStore {
  private db: IDBDatabase;

  async saveTrial(trial: OfflineTrial): Promise<void> {
    // 写入 IndexedDB
  }

  async getPendingTrials(): Promise<OfflineTrial[]> {
    // 获取未同步的试验数据
  }

  async markSynced(id: string): Promise<void> {
    // 标记为已同步
  }
}
```

#### 5.3 同步机制

```python
# backend — 新增端点用于批量同步离线数据
@router.post("/sessions/sync-offline")
def sync_offline_trials(
    payload: OfflineSyncRequest,
    user: UserRecord = Depends(current_user)
) -> dict[str, object]:
    """
    批量接收离线试验数据。
    payload: { session_id, task_runs: [{ task_slug, task_version, trials }] }
    """
    ...
```

#### 5.4 验收标准

- [ ] 无网络时可打开应用并执行已知任务
- [ ] 训练数据自动存入 IndexedDB
- [ ] 网络恢复后自动同步到服务器
- [ ] 同步冲突时以服务器为准（last-write-wins）
- [ ] 离线状态下 UI 显示离线标识

---

## EPIC-6: 社交与竞争功能

**来源**: Lumosity Community/Family Challenge、Brain Wars 实时对战、Peak 性能比较

### 设计方案

#### 6.1 领域模型

```python
# backend/app/domains/social/models.py
@dataclass(frozen=True)
class FriendConnection:
    requester_id: str
    receiver_id: str
    status: str  # "pending" | "accepted" | "blocked"
    created_at: datetime

@dataclass(frozen=True)
class WeeklyChallenge:
    id: str
    title: str
    description: str
    start_date: date
    end_date: date
    goal_type: str  # "sessions" | "minutes" | "accuracy"
    goal_value: int
    participants: list[str]  # user_ids
    results: dict[str, object]  # user_id -> stats

@dataclass(frozen=True)
class LeaderboardEntry:
    user_id: str
    display_name: str
    score: float  # 综合得分
    rank: int
    period: str  # "weekly" | "monthly" | "all_time"
```

#### 6.2 数据存储

```sql
CREATE TABLE friend_connections (
    id VARCHAR(64) PRIMARY KEY,
    requester_id VARCHAR(64) NOT NULL,
    receiver_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_friendship (requester_id, receiver_id)
);

CREATE TABLE weekly_challenges (
    id VARCHAR(64) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    goal_type VARCHAR(32) NOT NULL,
    goal_value INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE challenge_participants (
    challenge_id VARCHAR(64) NOT NULL,
    user_id VARCHAR(64) NOT NULL,
    progress INT NOT NULL DEFAULT 0,
    UNIQUE KEY uq_challenge_user (challenge_id, user_id)
);
```

#### 6.3 API 路由

```python
@router.post("/friends/invite")
def invite_friend(payload: FriendInviteRequest, user: UserRecord = ...): ...

@router.get("/friends/list")
def list_friends(user: UserRecord = ...): ...

@router.get("/leaderboard/weekly")
def get_weekly_leaderboard(user: UserRecord = ...): ...

@router.post("/challenges/join")
def join_challenge(payload: ChallengeJoinRequest, user: UserRecord = ...): ...
```

#### 6.4 隐私考虑

- 仅展示匿名化或用户选择公开的统计数据
- 必须双方同意后才能查看对方详情
- 遵循 GDPR/个人信息保护法

#### 6.5 验收标准

- [ ] 可通过邮箱邀请好友
- [ ] 好友申请需对方同意
- [ ] 周排行榜按综合得分排序
- [ ] 可加入每周挑战
- [ ] 隐私设置控制可见范围

---

## EPIC-7: 多样化认知任务扩展

**来源**: 各平台均提供 40-60+ 种任务

### 设计方案

#### 7.1 新增任务定义

```python
# backend/app/domains/tasks/catalog.py — 追加

EXTENDED_TASKS: tuple[TaskMetadata, ...] = (
    # Digit Span — 顺序/倒序记忆数字序列
    TaskMetadata(
        slug="digit-span",
        name="数字跨度",
        version="1.0.0",
        domain="working_memory",
        status="experimental",
        default_minutes=3,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "audio_optional": True},
        scoring_version="digitspan-score-v1",
        telemetry_schema="trial.sequence.v1",
        description="记忆并按顺序/倒序输入数字序列，训练工作记忆广度。",
    ),
    # Dual Task — 同时执行两项认知任务
    TaskMetadata(
        slug="dual-task",
        name="双任务训练",
        version="1.0.0",
        domain="attention_control",
        status="experimental",
        default_minutes=5,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "reduced_motion_safe": True},
        scoring_version="dualtask-score-v1",
        telemetry_schema="trial.multi.v1",
        description="同时进行记忆和反应时任务，训练多任务处理能力。",
    ),
    # Word Fluency — 限时词流生成
    TaskMetadata(
        slug="word-fluency",
        name="词流生成",
        version="1.0.0",
        domain="language",
        status="experimental",
        default_minutes=3,
        input_modes=("keyboard", "voice_optional"),
        accessibility={"large_targets": True},
        scoring_version="wordfluency-score-v1",
        telemetry_schema="trial.recall.v1",
        description="在限定时间内说出尽可能多的特定类别词汇。",
    ),
    # Face Recognition — 面孔识别
    TaskMetadata(
        slug="face-recognition",
        name="面孔识别",
        version="1.0.0",
        domain="visual_spatial",
        status="experimental",
        default_minutes=3,
        input_modes=("touch",),
        accessibility={"large_targets": True},
        scoring_version="facerecog-score-v1",
        telemetry_schema="trial.match.v1",
        description="记住面孔并在后续测试中匹配，训练视觉记忆。",
    ),
    # Precision Reaction Time
    TaskMetadata(
        slug="precision-reaction",
        name="精确反应时",
        version="1.0.0",
        domain="processing_speed",
        status="experimental",
        default_minutes=2,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "reduced_motion_safe": True},
        scoring_version="reaction-score-v1",
        telemetry_schema="trial.reaction.v1",
        description="毫秒级反应精度训练，要求精确在指定时刻按键。",
    ),
    # Auditory Working Memory
    TaskMetadata(
        slug="auditory-memory",
        name="听觉工作记忆",
        version="1.0.0",
        domain="working_memory",
        status="experimental",
        default_minutes=3,
        input_modes=("keyboard", "touch", "audio_required"),
        accessibility={"audio_required": True},
        scoring_version="audiomem-score-v1",
        telemetry_schema="trial.auditory.v1",
        description="听序列后按正确顺序重现，训练听觉工作记忆。",
    ),
    # Decision Making
    TaskMetadata(
        slug="decision-making",
        name="决策任务",
        version="1.0.0",
        domain="executive_function",
        status="experimental",
        default_minutes=4,
        input_modes=("touch",),
        accessibility={"large_targets": True},
        scoring_version="decision-score-v1",
        telemetry_schema="trial.choice.v1",
        description="在风险和不确定条件下做出决策，训练执行功能。",
    ),
)
```

#### 7.2 任务实现结构

```
frontend/src/features/tasks/
├── digit-span/
│   ├── DigitSpanGame.vue
│   └── digit-span-logic.ts
├── dual-task/
│   ├── DualTaskGame.vue
│   └── dual-task-logic.ts
├── word-fluency/
│   ├── WordFluencyGame.vue
│   └── word-fluency-logic.ts
├── face-recognition/
│   ├── FaceRecognitionGame.vue
│   └── face-recognition-logic.ts
├── precision-reaction/
│   ├── PrecisionReactionGame.vue
│   └── precision-reaction-logic.ts
├── auditory-memory/
│   ├── AuditoryMemoryGame.vue
│   └── auditory-memory-logic.ts
└── decision-making/
    ├── DecisionMakingGame.vue
    └── decision-making-logic.ts
```

#### 7.3 验收标准

- [ ] 新增 7 个任务均可在 catalog 中注册
- [ ] 每个任务有独立的 Vue 组件和逻辑模块
- [ ] 试验数据通过现有 Telemetry 协议正确上报
- [ ] 难度策略对新任务有效
- [ ] 任务可被 DailyPlanPolicy 自动选择

---

## EPIC-8: 个性化 AI 训练计划

**来源**: Lumosity 自适应计划、Elevate 个性化程序、NeuroNation AI 训练

### 设计方案

#### 8.1 强化学习策略引擎

```python
# backend/app/domains/training/ai_policy.py
class AdaptiveTrainingPolicy:
    """基于规则的自适应训练计划生成器（初期使用规则引擎，后期可替换为 RL）。"""

    def generate_plan(
        self,
        user_id: str,
        plan_date: date,
        catalog: tuple[TaskMetadata, ...],
        completed_sessions: list[SessionRecord],
        preferences: dict[str, object],
    ) -> DailyPlan:
        """
        生成个性化训练计划。
        策略：
        1. 识别用户最弱的 2 个认知域 → 优先安排这些域的训练
        2. 根据疲劳指数（最近训练频率 × 表现衰减）调整任务量
        3. 避免连续安排相同类型的任务
        4. 考虑用户偏好的训练时段（早/中/晚）
        """
        ...
```

#### 8.2 疲劳指数计算

```python
def compute_fatigue_index(
    sessions: list[SessionRecord],
    days_back: int = 7,
) -> float:
    """
    计算用户当前疲劳指数 (0-1)。
    0 = 完全恢复，1 = 高度疲劳。
    考虑因素：
    - 过去 N 天的训练频率
    - 最近表现是否下降
    - 连续训练天数
    """
    ...
```

#### 8.3 与现有架构集成

- 替换 `DailyPlanPolicy.generate()` 的内部逻辑
- 保持相同的 `DailyPlan` 返回类型
- 通过 FeatureFlag 控制开关

```python
# 在 routes.py 中
@router.get("/daily-plans/personalized")
def personalized_plan(user: UserRecord = Depends(current_user)):
    """使用 AI 策略生成个性化计划（FeatureFlag 控制）。"""
    if not feature_flag_enabled("adaptive_ai_plan"):
        raise AppError("feature_disabled", ...)
    ...
```

#### 8.4 验收标准

- [ ] 个性化计划优先安排薄弱认知域
- [ ] 疲劳指数影响任务量和类型
- [ ] FeatureFlag 可切换回默认策略
- [ ] 计划生成时间 < 200ms

---

## EPIC-9: 多语言支持 (i18n)

**来源**: Lumosity 多语言、Elevate 多语言界面

### 设计方案

#### 9.1 前端 i18n 架构

```typescript
// frontend/src/i18n/
├── index.ts              // vue-i18n 配置
├── locales/
│   ├── zh-CN.ts          // 简体中文
│   ├── en-US.ts          // 英语
│   ├── ja-JP.ts          // 日语（预留）
│   └── ko-KR.ts          // 韩语（预留）
├── tasks/
│   ├── zh-CN.ts          // 任务描述翻译
│   └── en-US.ts
└── composables/
    └── useI18n.ts        // 便捷 composable
```

#### 9.2 任务描述国际化

```python
# backend/app/infrastructure/mysql/models.py — 已有 ContentClaim 表
# 可扩展为任务描述的多语言存储
@router.get("/tasks/{slug}/description")
def get_task_description(
    slug: str,
    locale: str = Query(default="zh-CN"),
    user: UserRecord = Depends(current_user),
):
    """获取指定语言的 task 描述。"""
    ...
```

#### 9.3 用户语言偏好

```python
# UserProfile.preferences_json 追加
{
    "locale": "zh-CN",
    ...
}
```

#### 9.4 验收标准

- [ ] 前端 UI 文案支持中英文切换
- [ ] 用户可在设置中选择语言
- [ ] 任务描述支持多语言
- [ ] 切换语言无需重新登录

---

## EPIC-10: 睡眠与情绪追踪

**来源**: Happify（情绪健康）、Ten Percent Happier（正念与情绪）、SuperBetter（韧性建设）

### 设计方案

#### 10.1 领域模型

```python
# backend/app/domains/wellbeing/models.py
@dataclass(frozen=True)
class MoodEntry:
    user_id: str
    timestamp: datetime
    mood_score: int          # 1-5
    energy_level: int        # 1-5
    stress_level: int        # 1-5
    sleep_hours: float | None
    sleep_quality: int | None  # 1-5
    tags: list[str]          # ["anxious", "focused", "tired", ...]
    note: str | None

@dataclass(frozen=True)
class WellbeingCorrelation:
    """分析情绪/睡眠与认知表现的关联。"""
    user_id: str
    correlation_type: str    # "sleep_vs_accuracy" | "stress_vs_reaction"
    strength: float          # -1.0 to 1.0
    sample_size: int
    insight: str             # 自然语言洞察
```

#### 10.2 前端组件

```
frontend/src/features/wellbeing/
├── MoodCheckIn.vue         # 训练前情绪签到
├── SleepTracker.vue        # 睡眠快速记录
├── WellbeingInsights.vue   # 关联分析报告
└── useWellbeingStore.ts    # Pinia store
```

#### 10.3 API 路由

```python
@router.post("/wellbeing/mood")
def log_mood(payload: MoodEntryRequest, user: UserRecord = ...): ...

@router.get("/wellbeing/mood/history")
def get_mood_history(user: UserRecord = ...): ...

@router.get("/wellbeing/correlations")
def get_correlations(user: UserRecord = ...): ...
```

#### 10.4 验收标准

- [ ] 训练前可快速记录情绪和睡眠
- [ ] 历史记录以日历视图展示
- [ ] 可看到情绪/睡眠与表现的趋势关联
- [ ] 数据可导出

---

## EPIC-11: 正念与呼吸训练

**来源**: Ten Percent Happier、SuperBetter、Happify

### 设计方案

#### 11.1 任务扩展

```python
# 在 catalog.py 中追加 wellbeing_reflection 域的新任务
WELLBEING_TASKS: tuple[TaskMetadata, ...] = (
    TaskMetadata(
        slug="breathing-exercise",
        name="呼吸练习",
        version="1.0.0",
        domain="wellbeing_reflection",
        status="experimental",
        default_minutes=3,
        input_modes=("touch",),
        accessibility={"reduced_motion_safe": True},
        scoring_version="breathing-score-v1",
        telemetry_schema="trial.breathing.v1",
        description="引导式呼吸练习（4-7-8 法等），帮助放松和集中注意力。",
    ),
    TaskMetadata(
        slug="body-scan",
        name="身体扫描",
        version="1.0.0",
        domain="wellbeing_reflection",
        status="experimental",
        default_minutes=5,
        input_modes=("audio_required",),
        accessibility={"audio_required": True},
        scoring_version="bodyscan-score-v1",
        telemetry_schema="trial.mindfulness.v1",
        description="渐进式身体扫描冥想，提升身体感知和放松。",
    ),
    TaskMetadata(
        slug="gratitude-journal",
        name="感恩日记",
        version="1.0.0",
        domain="wellbeing_reflection",
        status="experimental",
        default_minutes=2,
        input_modes=("keyboard",),
        accessibility={"large_targets": True},
        scoring_version="gratitude-score-v1",
        telemetry_schema="trial.journal.v1",
        description="每天记录 3 件感恩的事，培养积极心态。",
    ),
)
```

#### 11.2 前端组件

```
frontend/src/features/wellbeing/
├── BreathingExercise.vue    # 呼吸练习可视化（圆圈扩张/收缩）
├── BodyScanGuide.vue        # 身体扫描引导
├── GratitudeJournal.vue     # 感恩日记
└── wellbeing-logic.ts       # 计时器和状态管理
```

#### 11.3 验收标准

- [ ] 呼吸练习有可视化引导（4-7-8 法）
- [ ] 身体扫描音频引导（可本地播放）
- [ ] 感恩日记支持文本输入
- [ ] 可作为训练前的热身或训练后的放松

---

## EPIC-12: 数据导出与隐私控制增强

**来源**: CogniFit 数据导出、GDPR 合规工具

### 设计方案

#### 12.1 现有基础
已有 `create_export_job` 和 `build_export`，但功能有限。

#### 12.2 增强方案

```python
# 新增导出格式和范围
@router.post("/data/export/full")
def export_full_data(
    payload: ExportFormatRequest,  # { format: "csv" | "json" | "pdf" }
    user: UserRecord = Depends(current_user)
):
    """
    完整数据导出，包含：
    - 用户基本信息
    - 所有训练会话和试验数据
    - 难度快照历史
    - 徽章解锁记录
    - 情绪/睡眠记录
    """
    ...

@router.post("/data/export/sharing-link")
def create_sharing_link(
    payload: SharingLinkRequest,  # { scope: "domains" | "trends" | "full" }
    user: UserRecord = Depends(current_user)
):
    """生成有时效性的数据分享链接（给家人/医生查看）。"""
    ...

@router.post("/data/retain-period")
def set_retention_period(
    payload: RetentionRequest,  # { days: int }
    user: UserRecord = Depends(current_user)
):
    """设置数据保留期限（30/90/365天）。"""
    ...

@router.post("/data/permanent-delete")
def permanent_delete_data(user: UserRecord = Depends(current_user)):
    """永久删除所有个人数据（GDPR Right to Erasure）。"""
    ...
```

#### 12.3 新增 MySQL 表

```sql
CREATE TABLE data_retention (
    user_id VARCHAR(64) PRIMARY KEY,
    retention_days INT NOT NULL DEFAULT 365,
    auto_delete_after DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE sharing_links (
    id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    token VARCHAR(128) NOT NULL UNIQUE,
    scope VARCHAR(32) NOT NULL,
    expires_at DATETIME(6) NOT NULL,
    view_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### 12.4 验收标准

- [ ] 支持 CSV/JSON/PDF 三种导出格式
- [ ] 完整导出包含所有训练数据
- [ ] 可创建有时效性的分享链接
- [ ] 可设置数据自动删除期限
- [ ] 支持一键永久删除
- [ ] 所有操作记录审计日志

---

## EPIC-13: 家庭共享与月度报告

**来源**: Lumosity Family Plan、Peak 家人比较

### 设计方案

#### 13.1 现有基础
已有 `ConsentGrant`、`FamilyViewer` 表和 `family_monthly_summary` 方法。

#### 13.2 增强方案

```python
# 扩展 family_monthly_summary 返回更丰富的数据
def build_family_summary_enhanced(
    user_id: str,
    sessions: list[SessionRecord],
    streak: StreakInfo,
    brain_age: dict[str, object] | None,
) -> dict[str, object]:
    """增强版家庭月度报告。"""
    return {
        "user_id": user_id,
        "display_name": "...",  # 脱敏
        "completed_sessions": len(sessions),
        "total_trials": ...,
        "overall_accuracy": ...,
        "streak": {
            "current": streak.current_streak,
            "longest": streak.longest_streak,
        },
        "brain_age": brain_age,
        "domain_breakdown": domain_trend_rows(sessions, catalog),
        "weekly_trend": [...],  # 最近 4 周的摘要
        "disclaimer": "...",
    }
```

#### 13.3 前端组件

```
frontend/src/features/family/
├── FamilyDashboard.vue     # 家人数据总览
├── ConsentManagement.vue   # 同意管理
├── MonthlyReport.vue       # 月度报告视图
└── useFamilyStore.ts       # Pinia store
```

#### 13.4 验收标准

- [ ] 家人可查看脱敏后的月度报告
- [ ] 报告包含训练次数、准确率、连胜
- [ ] 同意/撤销流程清晰
- [ ] 报告数据不包含原始试验数据

---

## EPIC-14: 离线模式（补充细节）

> 见 EPIC-5 设计方案

---

## EPIC-15: 实验框架 (A/B Testing)

**来源**: BrainHQ 科学研究、CogniFit 研究工具

### 设计方案

#### 15.1 领域模型

```python
# backend/app/domains/experiments/models.py
@dataclass(frozen=True)
class ExperimentConfig:
    id: str
    name: str
    description: str
    variants: list[str]  # ["control" | "variant_a" | "variant_b"]
    parameters: dict[str, object]
    start_date: date
    end_date: date | None
    status: str  # "draft" | "running" | "completed" | "archived"

@dataclass(frozen=True)
class ExperimentAssignment:
    user_id: str
    experiment_id: str
    variant: str
    assigned_at: datetime
    metadata: dict[str, object] = field(default_factory=dict)
```

#### 15.2 数据存储

```sql
CREATE TABLE experiment_configs (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    variants JSON NOT NULL,
    parameters JSON NOT NULL DEFAULT '{}',
    start_date DATE NOT NULL,
    end_date DATE,
    status VARCHAR(32) NOT NULL DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE experiment_assignments (
    id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    experiment_id VARCHAR(64) NOT NULL,
    variant VARCHAR(64) NOT NULL,
    assigned_at DATETIME(6) NOT NULL,
    metadata JSON NOT NULL DEFAULT '{}',
    UNIQUE KEY uq_experiment_user (experiment_id, user_id)
);
```

#### 15.3 实验中间件

```python
# backend/app/core/experiment_middleware.py
class ExperimentMiddleware:
    """为每个请求注入用户所属的实验变体。"""

    def get_variant(self, user_id: str, experiment_id: str) -> str | None:
        """获取用户在指定实验中的变体。"""
        ...
```

#### 15.4 验收标准

- [ ] 可创建 A/B 实验配置
- [ ] 用户自动分配到实验组
- [ ] 实验数据可独立分析
- [ ] 支持多实验并行

---

## EPIC-16: 专业/临床模式和儿童模式

**来源**: CogniFit Pro、HappyNeuron Pro、MentalUP

### 设计方案

#### 16.1 角色扩展

```python
# 在 User 模型中追加角色
# user.status 扩展: "active" | "suspended" | "professional" | "admin"

@router.post("/professional/activate")
def activate_professional_account(
    payload: ProfessionalRequest,
    user: UserRecord = Depends(current_user)
):
    """申请专业账号（需审核）。"""
    ...

@router.get("/professional/patient-management")
def patient_management(user: UserRecord = Depends(current_user)):
    """患者管理面板（仅专业账号可见）。"""
    ...
```

#### 16.2 儿童模式

```python
# 前端通过用户偏好切换
# preferences: { "mode": "adult" | "child" }

# 儿童模式 UI 变更：
# - 卡通化主题
# - 更大触控区域
# - 音效和动画增强
# - 家长控制面板
```

#### 16.3 验收标准

- [ ] 专业账号需审核流程
- [ ] 患者管理面板支持多用户
- [ ] 儿童模式 UI 明显区分
- [ ] 家长可查看儿童训练报告

---

## 实施路线图

### Phase 1（第 1-2 个月）— 基础体验增强
| 功能 | Epic | 依赖 |
|------|------|------|
| 认知基线评估 | EPIC-1 | 无 |
| 游戏化激励系统 | EPIC-2 | 无 |
| 每日训练提醒 | EPIC-3 | EPIC-2（Streak 数据） |
| 进度仪表盘增强 | EPIC-4 | EPIC-1（基线数据） |
| 离线模式 | EPIC-5 | 无 |

### Phase 2（第 3-4 个月）— 内容扩展
| 功能 | Epic | 依赖 |
|------|------|------|
| 新增认知任务 | EPIC-7 | 无 |
| AI 个性化计划 | EPIC-8 | EPIC-1, EPIC-4 |
| 多语言支持 | EPIC-9 | 无 |
| 睡眠与情绪追踪 | EPIC-10 | 无 |

### Phase 3（第 5-6 个月）— 社交与创新
| 功能 | Epic | 依赖 |
|------|------|------|
| 社交与竞争 | EPIC-6 | EPIC-2（Streak） |
| 正念与呼吸训练 | EPIC-11 | EPIC-7（新任务） |
| 数据导出增强 | EPIC-12 | 无 |

### Phase 4（第 7+ 个月）— 专业领域
| 功能 | Epic | 依赖 |
|------|------|------|
| 家庭共享增强 | EPIC-13 | EPIC-2, EPIC-4 |
| 实验框架 | EPIC-15 | 无 |
| 专业/临床模式 | EPIC-16 | EPIC-12（数据导出） |
| 儿童模式 | EPIC-16 | EPIC-9（i18n） |

---

## 技术风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 新任务开发耗时 | Phase 2 延期 | 优先开发 2-3 个高价值任务 |
| 社交功能隐私合规 | 法律风险 | 设计阶段纳入隐私评审 |
| AI 策略效果不佳 | 用户不满 | 规则引擎 + FeatureFlag 快速回滚 |
| 离线模式数据冲突 | 数据不一致 | 明确冲突解决策略（服务器优先） |
| Service Worker 兼容性 | 部分用户不可用 | 优雅降级为在线模式 |

---

## 与现有 iteration-plan-v1.md 的关系

本计划是 iteration-plan-v1.md 的延续和扩展：
- iteration-plan-v1.md 完成了 EPIC-1 至 EPIC-11（基础设施加固）
- 本计划聚焦于**用户-facing 功能扩展**
- 两者共同构成 BrainDaily 的完整产品路线图
