from __future__ import annotations

from dataclasses import dataclass, field


SUPPORTED_DOMAINS = {
    "working_memory",
    "attention_control",
    "processing_speed",
    "delayed_recall",
    "wellbeing_reflection",
    "language",
    "visual_spatial",
    "executive_function",
}


@dataclass(frozen=True)
class TaskMetadata:
    slug: str
    name: str
    version: str
    domain: str
    status: str
    default_minutes: int
    default_difficulty: int = 2
    input_modes: tuple[str, ...] = ()
    accessibility: dict[str, object] = field(default_factory=dict)
    scoring_version: str = ""
    telemetry_schema: str = ""
    description: str = ""


@dataclass(frozen=True)
class TaskCatalogValidation:
    is_valid: bool
    errors: list[str] = field(default_factory=list)


CORE_TASKS: tuple[TaskMetadata, ...] = (
    TaskMetadata(
        slug="visual-n-back", name="Visual N-Back", version="1.0.0",
        domain="working_memory", status="stable", default_minutes=3, default_difficulty=2,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "reduced_motion_safe": True, "audio_optional": True},
        scoring_version="nback-score-v1", telemetry_schema="trial.reaction.v1",
        description="位置匹配工作记忆训练，支持 n=1 到 n=3。",
    ),
    TaskMetadata(
        slug="stroop", name="Stroop", version="1.0.0",
        domain="attention_control", status="stable", default_minutes=2, default_difficulty=1,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "reduced_motion_safe": True, "color_blind_mode": True},
        scoring_version="stroop-score-v1", telemetry_schema="trial.reaction.v1",
        description="颜色-文字冲突判断任务，训练抑制控制。",
    ),
    TaskMetadata(
        slug="schulte-table", name="Schulte Table", version="1.0.0",
        domain="attention_control", status="stable", default_minutes=2, default_difficulty=1,
        input_modes=("touch", "keyboard"),
        accessibility={"large_targets": True, "reduced_motion_safe": True, "color_blind_mode": True},
        scoring_version="schulte-score-v1", telemetry_schema="trial.sequence.v1",
        description="按顺序寻找数字，训练视觉搜索和注意稳定性。",
    ),
    TaskMetadata(
        slug="visual-search", name="Visual Search", version="1.0.0",
        domain="processing_speed", status="stable", default_minutes=3, default_difficulty=2,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "reduced_motion_safe": True, "audio_optional": True},
        scoring_version="speed-score-v1", telemetry_schema="trial.reaction.v1",
        description="开源视觉搜索任务，训练处理速度和周边注意。",
    ),
    TaskMetadata(
        slug="delayed-recall", name="Delayed Recall", version="1.0.0",
        domain="delayed_recall", status="stable", default_minutes=3, default_difficulty=3,
        input_modes=("keyboard", "touch", "voice_optional"),
        accessibility={"large_targets": True, "reduced_motion_safe": True, "audio_optional": True},
        scoring_version="recall-score-v1", telemetry_schema="trial.recall.v1",
        description="短词或短句延迟回忆，支持会话内 3-8 分钟后召回。",
    ),
)

EXTENDED_TASKS: tuple[TaskMetadata, ...] = (
    TaskMetadata(
        slug="digit-span", name="数字跨度", version="1.0.0",
        domain="working_memory", status="experimental", default_minutes=3, default_difficulty=2,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "audio_optional": True},
        scoring_version="digitspan-score-v1", telemetry_schema="trial.sequence.v1",
        description="记忆并按顺序/倒序输入数字序列，训练工作记忆广度。",
    ),
    TaskMetadata(
        slug="dual-task", name="双任务训练", version="1.0.0",
        domain="attention_control", status="experimental", default_minutes=5, default_difficulty=3,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "reduced_motion_safe": True},
        scoring_version="dualtask-score-v1", telemetry_schema="trial.multi.v1",
        description="同时进行记忆和反应时任务，训练多任务处理能力。",
    ),
    TaskMetadata(
        slug="word-fluency", name="词流生成", version="1.0.0",
        domain="language", status="experimental", default_minutes=3, default_difficulty=2,
        input_modes=("keyboard", "voice_optional"),
        accessibility={"large_targets": True},
        scoring_version="wordfluency-score-v1", telemetry_schema="trial.recall.v1",
        description="在限定时间内说出尽可能多的特定类别词汇。",
    ),
    TaskMetadata(
        slug="face-recognition", name="面孔识别", version="1.0.0",
        domain="visual_spatial", status="experimental", default_minutes=3, default_difficulty=2,
        input_modes=("touch",),
        accessibility={"large_targets": True},
        scoring_version="facerecog-score-v1", telemetry_schema="trial.match.v1",
        description="记住面孔并在后续测试中匹配，训练视觉记忆。",
    ),
    TaskMetadata(
        slug="precision-reaction", name="精确反应时", version="1.0.0",
        domain="processing_speed", status="experimental", default_minutes=2, default_difficulty=3,
        input_modes=("keyboard", "touch"),
        accessibility={"large_targets": True, "reduced_motion_safe": True},
        scoring_version="reaction-score-v1", telemetry_schema="trial.reaction.v1",
        description="毫秒级反应精度训练，要求精确在指定时刻按键。",
    ),
    TaskMetadata(
        slug="auditory-memory", name="听觉工作记忆", version="1.0.0",
        domain="working_memory", status="experimental", default_minutes=3, default_difficulty=3,
        input_modes=("keyboard", "touch", "audio_required"),
        accessibility={"large_targets": True, "audio_required": True},
        scoring_version="audiomem-score-v1", telemetry_schema="trial.auditory.v1",
        description="听序列后按正确顺序重现，训练听觉工作记忆。",
    ),
    TaskMetadata(
        slug="decision-making", name="决策任务", version="1.0.0",
        domain="executive_function", status="experimental", default_minutes=4, default_difficulty=4,
        input_modes=("touch",),
        accessibility={"large_targets": True},
        scoring_version="decision-score-v1", telemetry_schema="trial.choice.v1",
        description="在风险和不确定条件下做出决策，训练执行功能。",
    ),
    TaskMetadata(
        slug="mindful-breathing", name="正念呼吸", version="1.0.0",
        domain="wellbeing_reflection", status="experimental", default_minutes=5, default_difficulty=1,
        input_modes=("touch",),
        accessibility={"large_targets": True, "reduced_motion_safe": True},
        scoring_version="breathing-score-v1", telemetry_schema="trial.mindfulness.v1",
        description="跟随引导进行正念呼吸练习，训练专注力和放松能力。",
    ),
    TaskMetadata(
        slug="body-scan", name="身体扫描", version="1.0.0",
        domain="wellbeing_reflection", status="experimental", default_minutes=5, default_difficulty=1,
        input_modes=("touch",),
        accessibility={"large_targets": True, "reduced_motion_safe": True},
        scoring_version="bodyscan-score-v1", telemetry_schema="trial.mindfulness.v1",
        description="逐步关注身体各部位的感受，提升身体觉察能力。",
    ),
)

ALL_TASKS: tuple[TaskMetadata, ...] = CORE_TASKS + EXTENDED_TASKS


def validate_task_metadata(task_catalog: tuple[TaskMetadata, ...]) -> TaskCatalogValidation:
    errors: list[str] = []
    slugs: set[str] = set()

    for task in task_catalog:
        if task.slug in slugs:
            errors.append(f"duplicate task slug: {task.slug}")
        slugs.add(task.slug)

        if task.domain not in SUPPORTED_DOMAINS:
            errors.append(f"{task.slug}: unsupported domain {task.domain}")
        if task.status not in {"stable", "experimental", "retired"}:
            errors.append(f"{task.slug}: invalid status {task.status}")
        if not 1 <= task.default_minutes <= 5:
            errors.append(f"{task.slug}: default_minutes must be 1-5")
        if not 1 <= task.default_difficulty <= 5:
            errors.append(f"{task.slug}: default_difficulty must be 1-5")
        if not task.input_modes:
            errors.append(f"{task.slug}: input_modes required")
        if not task.scoring_version:
            errors.append(f"{task.slug}: scoring_version required")
        if not task.telemetry_schema:
            errors.append(f"{task.slug}: telemetry_schema required")
        if "large_targets" not in task.accessibility:
            errors.append(f"{task.slug}: accessibility.large_targets required")

    return TaskCatalogValidation(is_valid=not errors, errors=errors)
