from __future__ import annotations

from app.domains.gamification.seed import ACHIEVEMENT_DEFINITIONS
from app.domains.tasks.catalog import ALL_TASKS


def task_seed_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for task in ALL_TASKS:
        rows.append(
            {
                "id": f"task_{task.slug.replace('-', '_')}_{task.version.replace('.', '_')}",
                "slug": task.slug,
                "version": task.version,
                "domain": task.domain,
                "status": task.status,
                "metadata_json": {
                    "name": task.name,
                    "default_minutes": task.default_minutes,
                    "input_modes": list(task.input_modes),
                    "accessibility": task.accessibility,
                    "scoring_version": task.scoring_version,
                    "telemetry_schema": task.telemetry_schema,
                    "description": task.description,
                    "disclaimer": "该任务用于个人训练和趋势跟踪，不用于医疗诊断或治疗。",  # noqa: RUF001
                },
            }
        )
    return rows


def achievement_seed_rows() -> list[dict[str, object]]:
    return [
        {
            "id": definition.id,
            "title": definition.title,
            "description": definition.description,
            "category": definition.category,
            "icon": definition.icon,
            "criteria_json": dict(definition.criteria),
            "sort_order": definition.sort_order,
        }
        for definition in ACHIEVEMENT_DEFINITIONS
    ]


def feature_flag_seed_rows() -> list[dict[str, object]]:
    return [
        {
            "key": "family_summary",
            "enabled": True,
            "description": "授权家庭成员查看非医疗化月度摘要。",
            "config_json": {"scope": "monthly_summary"},
        },
        {
            "key": "premium_coaching",
            "enabled": False,
            "description": "未来高级功能：一对一教练和个性化计划。",  # noqa: RUF001
            "config_json": {"open_source_core_required": True},
        },
        {
            "key": "research_mode",
            "enabled": False,
            "description": "未来研究模式，需独立同意和数据治理。",  # noqa: RUF001
            "config_json": {"requires_explicit_consent": True},
        },
    ]


def content_claim_seed_rows() -> list[dict[str, object]]:
    disclaimer = "仅用于个人趋势跟踪，不用于诊断、治疗或疾病风险判断。"  # noqa: RUF001
    return [
        {
            "id": "claim_brain_health_lite_disclaimer_v1_zh_cn",
            "claim_key": "brain_health_lite_disclaimer",
            "version": "1.0.0",
            "locale": "zh-CN",
            "body": "Brain Health Lite 汇总训练完成率、任务表现趋势和简单自评。",
            "disclaimer": disclaimer,
            "status": "active",
        },
        {
            "id": "claim_daily_training_v1_zh_cn",
            "claim_key": "daily_training_habit",
            "version": "1.0.0",
            "locale": "zh-CN",
            "body": "每天 10-15 分钟训练可帮助用户建立持续用脑习惯。",
            "disclaimer": disclaimer,
            "status": "active",
        },
    ]
