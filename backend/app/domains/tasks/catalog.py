from __future__ import annotations

from dataclasses import dataclass, field


SUPPORTED_DOMAINS = {
    "working_memory",
    "attention_control",
    "processing_speed",
    "delayed_recall",
    "wellbeing_reflection",
}


@dataclass(frozen=True)
class TaskMetadata:
    slug: str
    name: str
    version: str
    domain: str
    status: str
    default_minutes: int
    input_modes: tuple[str, ...]
    accessibility: dict[str, bool | str]
    scoring_version: str
    telemetry_schema: str
    description: str


@dataclass(frozen=True)
class TaskCatalogValidation:
    is_valid: bool
    errors: list[str] = field(default_factory=list)


CORE_TASKS: tuple[TaskMetadata, ...] = (
    TaskMetadata(
        slug="visual-n-back",
        name="Visual N-Back",
        version="1.0.0",
        domain="working_memory",
        status="stable",
        default_minutes=3,
        input_modes=("keyboard", "touch"),
        accessibility={
            "large_targets": True,
            "reduced_motion_safe": True,
            "audio_optional": True,
        },
        scoring_version="nback-score-v1",
        telemetry_schema="trial.reaction.v1",
        description="位置匹配工作记忆训练，支持 n=1 到 n=3。",
    ),
    TaskMetadata(
        slug="stroop",
        name="Stroop",
        version="1.0.0",
        domain="attention_control",
        status="stable",
        default_minutes=2,
        input_modes=("keyboard", "touch"),
        accessibility={
            "large_targets": True,
            "reduced_motion_safe": True,
            "color_blind_mode": True,
        },
        scoring_version="stroop-score-v1",
        telemetry_schema="trial.reaction.v1",
        description="颜色-文字冲突判断任务，训练抑制控制。",
    ),
    TaskMetadata(
        slug="schulte-table",
        name="Schulte Table",
        version="1.0.0",
        domain="attention_control",
        status="stable",
        default_minutes=2,
        input_modes=("touch", "keyboard"),
        accessibility={
            "large_targets": True,
            "reduced_motion_safe": True,
            "color_blind_mode": True,
        },
        scoring_version="schulte-score-v1",
        telemetry_schema="trial.sequence.v1",
        description="按顺序寻找数字，训练视觉搜索和注意稳定性。",
    ),
    TaskMetadata(
        slug="visual-search",
        name="Visual Search",
        version="1.0.0",
        domain="processing_speed",
        status="stable",
        default_minutes=3,
        input_modes=("keyboard", "touch"),
        accessibility={
            "large_targets": True,
            "reduced_motion_safe": True,
            "audio_optional": True,
        },
        scoring_version="speed-score-v1",
        telemetry_schema="trial.reaction.v1",
        description="开源视觉搜索任务，训练处理速度和周边注意。",
    ),
    TaskMetadata(
        slug="delayed-recall",
        name="Delayed Recall",
        version="1.0.0",
        domain="delayed_recall",
        status="stable",
        default_minutes=3,
        input_modes=("keyboard", "touch", "voice_optional"),
        accessibility={
            "large_targets": True,
            "reduced_motion_safe": True,
            "audio_optional": True,
        },
        scoring_version="recall-score-v1",
        telemetry_schema="trial.recall.v1",
        description="短词或短句延迟回忆，支持会话内 3-8 分钟后召回。",
    ),
)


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
        if not task.input_modes:
            errors.append(f"{task.slug}: input_modes required")
        if not task.scoring_version:
            errors.append(f"{task.slug}: scoring_version required")
        if not task.telemetry_schema:
            errors.append(f"{task.slug}: telemetry_schema required")
        if "large_targets" not in task.accessibility:
            errors.append(f"{task.slug}: accessibility.large_targets required")

    return TaskCatalogValidation(is_valid=not errors, errors=errors)
