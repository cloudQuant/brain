from __future__ import annotations

from datetime import timezone, datetime

from app.domains.baseline.models import BaselineProfile, BaselineTaskResult, new_id
from app.domains.tasks.catalog import CORE_TASKS, TaskMetadata


class BaselinePolicy:
    """Compute baseline profile from task results."""

    DOMAIN_MAP: dict[str, str] = {t.slug: t.domain for t in CORE_TASKS}

    def compute_profile(
        self,
        user_id: str,
        results: list[BaselineTaskResult],
        self_report: dict[str, object] | None = None,
    ) -> BaselineProfile:
        # Group by domain, compute avg accuracy per domain
        domain_correct: dict[str, int] = {}
        domain_total: dict[str, int] = {}
        for r in results:
            domain = self.DOMAIN_MAP.get(r.task_slug, "unknown")
            domain_correct[domain] = domain_correct.get(domain, 0) + (1 if r.correct else 0)
            domain_total[domain] = domain_total.get(domain, 0) + 1

        domain_scores: dict[str, float] = {}
        for d in domain_total:
            domain_scores[d] = round(domain_correct[d] / domain_total[d], 4) if domain_total[d] > 0 else 0.0

        # Compute recommended level per task based on accuracy
        recommended_level: dict[str, int] = {}
        for r in results:
            if r.completed:
                if r.accuracy >= 0.85:
                    recommended_level[r.task_slug] = 3
                elif r.accuracy >= 0.7:
                    recommended_level[r.task_slug] = 2
                else:
                    recommended_level[r.task_slug] = 1
            else:
                recommended_level[r.task_slug] = 2

        completed_count = sum(1 for r in results if r.completed)
        total_count = len(results)
        status = "complete" if completed_count >= total_count * 0.8 else "partial"

        return BaselineProfile(
            id=new_id("baseline"),
            user_id=user_id,
            assessed_at=datetime.now(timezone.utc),
            domain_scores=domain_scores,
            baseline_status=status,
            recommended_level=recommended_level,
            self_report=self_report or {},
        )

    def get_baseline_tasks(self) -> list[dict[str, object]]:
        """Return list of tasks to include in baseline assessment."""
        return [
            {"slug": "visual-n-back", "trials": 10, "direction": "forward"},
            {"slug": "stroop", "trials": 10, "direction": "neutral"},
            {"slug": "schulte-table", "trials": 1, "direction": "ascending"},
            {"slug": "visual-search", "trials": 10, "direction": "neutral"},
            {"slug": "delayed-recall", "trials": 5, "direction": "neutral"},
        ]
