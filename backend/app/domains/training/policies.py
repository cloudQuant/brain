from __future__ import annotations

from datetime import date

from app.domains.tasks.catalog import TaskMetadata
from app.domains.training.models import DailyPlan, DailyPlanItem, DifficultyDecision, new_id


DAILY_PLAN_POLICY_VERSION = "daily-rotation-v1"
_ROTATION_EPOCH = date(1970, 1, 1)


class DailyPlanPolicy:
    """Builds a short, varied plan that can fit into a daily habit."""

    def generate(
        self,
        *,
        user_id: str,
        plan_date: date,
        task_catalog: tuple[TaskMetadata, ...],
        recent_domain_scores: dict[str, float],
        light_mode: bool,
        levels: dict[str, int] | None = None,
        include_experimental: bool = True,
        user_difficulty: int = 2,  # Default: middle school
        selected_task_slugs: list[str] | None = None,
    ) -> DailyPlan:
        selected = self._select_tasks(
            task_catalog=task_catalog,
            plan_date=plan_date,
            light_mode=light_mode,
            include_experimental=include_experimental,
            selected_task_slugs=selected_task_slugs,
        )

        items: list[DailyPlanItem] = []
        for sequence, task in enumerate(selected, start=1):
            minutes = min(task.default_minutes, 2) if light_mode else task.default_minutes
            # FR-13: feed the persisted per-task difficulty level back into the
            # plan config so the adaptive decision actually changes the stimulus.
            level = (levels.get(task.slug) if levels else None) or 2
            config = self._default_config(
                task, light_mode=light_mode, level=level, user_difficulty=user_difficulty,
            )
            config["plan_policy_version"] = DAILY_PLAN_POLICY_VERSION
            items.append(
                DailyPlanItem(
                    id=new_id("plan_item"),
                    sequence=sequence,
                    task_slug=task.slug,
                    task_version=task.version,
                    domain=task.domain,
                    estimated_minutes=minutes,
                    config=config,
                )
            )

        estimated_minutes = sum(item.estimated_minutes for item in items)

        return DailyPlan(
            id=new_id("plan"),
            user_id=user_id,
            plan_date=plan_date,
            status="ready",
            estimated_minutes=estimated_minutes,
            items=items,
        )

    @staticmethod
    def _select_tasks(
        *,
        task_catalog: tuple[TaskMetadata, ...],
        plan_date: date,
        light_mode: bool,
        include_experimental: bool,
        selected_task_slugs: list[str] | None,
    ) -> list[TaskMetadata]:
        candidates = (
            task_catalog
            if include_experimental
            else tuple(task for task in task_catalog if task.status == "stable")
        )
        if selected_task_slugs is not None:
            selected_slugs = set(selected_task_slugs)
            return [task for task in candidates if task.slug in selected_slugs]

        if not candidates:
            return []

        start = (plan_date - _ROTATION_EPOCH).days % len(candidates)
        rotated = [candidates[(start + offset) % len(candidates)] for offset in range(len(candidates))]
        count = 3
        selected = rotated[:count]
        if not light_mode:
            while len(selected) < 4 and sum(task.default_minutes for task in selected) < 10:
                selected.append(rotated[len(selected)])
        return selected

    def _default_config(
        self, task: TaskMetadata, *, light_mode: bool, level: int = 2, user_difficulty: int = 2
    ) -> dict[str, object]:
        # Combine user difficulty with adaptive level
        combined_level = max(1, min(5, user_difficulty + level - 3))
        if task.slug == "visual-n-back":
            return {"n": min(combined_level, 3), "trials": 12 if light_mode else 20}
        if task.slug == "stroop":
            trials = 12 if light_mode else 16 + (combined_level - 2) * 2
            return {"trials": trials, "color_blind_mode": True}
        if task.slug == "schulte-table":
            return {"grid_size": max(3, min(5, 2 + combined_level))}
        if task.slug == "visual-search":
            return {"display_ms": max(400, 900 - (combined_level - 2) * 100), "distractors": 4}
        if task.slug == "delayed-recall":
            return {"items": min(9, 5 + (combined_level - 1)), "delay_minutes": 3}
        if task.slug == "digit-span":
            return {"start_length": 1 + combined_level, "max_rounds": 2 + combined_level, "encoding_ms": max(1500, 3500 - combined_level * 400)}
        if task.slug == "dual-task":
            return {"walk_min": 0.2 + combined_level * 0.15, "walk_max": 0.5 + combined_level * 0.2, "target_window": max(6, 18 - combined_level * 2), "trials": 6 + combined_level * 2}
        if task.slug == "word-fluency":
            return {"time_limit": max(20, 50 - combined_level * 6), "min_words": 2 + combined_level, "rounds": 3 + combined_level // 2}
        if task.slug == "face-recognition":
            return {"study_count": 2 + combined_level, "study_ms": max(2000, 4500 - combined_level * 500), "test_trials": 6 + combined_level * 2}
        if task.slug == "precision-reaction":
            return {"target_ms": max(600, 1800 - combined_level * 250), "window_ms": max(200, 600 - combined_level * 80), "trials": 6 + combined_level * 2}
        if task.slug == "auditory-memory":
            return {"start_length": 1 + combined_level, "max_rounds": 3 + combined_level, "tone_ms": max(400, 900 - combined_level * 100)}
        if task.slug == "decision-making":
            return {"trials": 3 + combined_level, "time_limit_sec": max(0, 35 - combined_level * 5) if combined_level >= 3 else 0}
        if task.slug == "mindful-breathing":
            return {"guided_cycles": 3 + combined_level, "free_seconds": 30 + combined_level * 15}
        if task.slug == "body-scan":
            return {"parts_count": min(19, 8 + combined_level * 3), "seconds_per_part": max(8, 22 - combined_level * 3), "scan_rounds": 2 if combined_level >= 3 else 1}
        return {"level": combined_level}


class DifficultyPolicy:
    def adjust(
        self,
        *,
        current_level: int,
        recent_accuracy: float,
        median_reaction_ms: int,
        completion_rate: float,
        consecutive_low_scores: int,
    ) -> DifficultyDecision:
        if consecutive_low_scores >= 2 or recent_accuracy < 0.6 or completion_rate < 0.7:
            next_level = max(1, current_level - 1)
            return DifficultyDecision(
                next_level=next_level,
                reason_code="low_frustration_guardrail",
                explanation="最近表现压力偏高，明天会降低难度或缩短任务。",
            )

        if recent_accuracy >= 0.88 and median_reaction_ms <= 900 and completion_rate >= 0.9:
            return DifficultyDecision(
                next_level=min(5, current_level + 1),
                reason_code="stable_high_accuracy",
                explanation="正确率和完成率稳定，明天小幅增加挑战。",
            )

        return DifficultyDecision(
            next_level=current_level,
            reason_code="maintain_current_level",
            explanation="表现处于合适区间，继续保持当前难度。",
        )
