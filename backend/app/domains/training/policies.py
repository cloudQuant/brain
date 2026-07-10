from __future__ import annotations

from datetime import date

from app.domains.tasks.catalog import TaskMetadata
from app.domains.training.models import DailyPlan, DailyPlanItem, DifficultyDecision, new_id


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
    ) -> DailyPlan:
        stable_tasks = [task for task in task_catalog if task.status == "stable"]
        ordered = sorted(stable_tasks, key=lambda task: (task.domain, task.slug))

        selected: list[TaskMetadata] = []
        seen_domains: set[str] = set()
        for task in ordered:
            if task.domain not in seen_domains:
                selected.append(task)
                seen_domains.add(task.domain)

        for task in ordered:
            if task not in selected and (not light_mode or len(selected) < 4):
                selected.append(task)
            if light_mode and len(selected) >= 4:
                break

        items: list[DailyPlanItem] = []
        for sequence, task in enumerate(selected, start=1):
            score = recent_domain_scores.get(task.domain)
            minutes = min(task.default_minutes, 2) if light_mode else task.default_minutes
            if score is not None and score < 0.6:
                minutes = max(1, minutes - 1)
            # FR-13: feed the persisted per-task difficulty level back into the
            # plan config so the adaptive decision actually changes the stimulus.
            level = (levels.get(task.slug) if levels else None) or 2
            items.append(
                DailyPlanItem(
                    id=new_id("plan_item"),
                    sequence=sequence,
                    task_slug=task.slug,
                    task_version=task.version,
                    domain=task.domain,
                    estimated_minutes=minutes,
                    config=self._default_config(task, light_mode=light_mode, level=level),
                )
            )

        estimated_minutes = sum(item.estimated_minutes for item in items)
        if not light_mode and estimated_minutes < 10:
            items[-1].config["extended"] = True
            estimated_minutes = 10
        if not light_mode and estimated_minutes > 15:
            estimated_minutes = 15

        return DailyPlan(
            id=new_id("plan"),
            user_id=user_id,
            plan_date=plan_date,
            status="ready",
            estimated_minutes=estimated_minutes,
            items=items,
        )

    def _default_config(
        self, task: TaskMetadata, *, light_mode: bool, level: int = 2
    ) -> dict[str, object]:
        level = max(1, min(5, level))
        if task.slug == "visual-n-back":
            return {"n": min(level, 3), "trials": 12 if light_mode else 20}
        if task.slug == "stroop":
            base_trials = 12 if light_mode else 16
            return {"trials": base_trials + (level - 2) * 2, "color_blind_mode": True}
        if task.slug == "schulte-table":
            return {"grid_size": max(3, min(5, 2 + level))}
        if task.slug == "visual-search":
            return {"display_ms": max(400, 900 - (level - 2) * 100), "distractors": 4}
        if task.slug == "delayed-recall":
            return {"items": min(9, 5 + (level - 1)), "delay_minutes": 3}
        return {"level": level}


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
